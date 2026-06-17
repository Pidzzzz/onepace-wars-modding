# Cocos Creator 2.x JSC Decryption Skill

## Description
Decrypt XXTEA-encrypted `.jsc` files from Cocos Creator 2.x games (Android/iOS).

## Engine Detection
- Check `assets/project.manifest` for Cocos Creator 2.x format
- Check `config.json` (in any bundle) for `"encrypted": true`
- Check `lib/arm64-v8a/libcocos2djs.so` or `lib/armeabi-v7a/libcocos2djs.so`

## Method A: Quick Key Search (XentaxWiki method)
Search near "jsb-adapter" string in the `.so`:
```bash
python -c "
import re
with open('lib/arm64-v8a/libcocos2djs.so', 'rb') as f:
    data = f.read()
idx = data.find(b'jsb-adapter')
# Show 2000 bytes before jsb-adapter
context = data[max(0,idx-2000):idx]
for m in re.finditer(rb'[\x20-\x7e]{6,}', context):
    s = m.group().decode()
    print(f'  0x{max(0,idx-2000)+m.start():x}: {s}')
"
```
Keys often look like UUID prefixes: `xxxxxxxx-xxxx-xx` (16 chars).

## Method B: Disassemble AppDelegate (Recommended)
1. Find `AppDelegate::applicationDidFinishLaunching` symbol in `.dynsym`:
```python
from elftools.elf.elffile import ELFFile
with open('libcocos2djs.so', 'rb') as f:
    elf = ELFFile(f)
    for sym in elf.get_section_by_name('.dynsym').iter_symbols():
        if 'applicationDidFinishLaunching' in sym.name:
            print(f'  {sym.name} @ 0x{sym.entry.st_value:x}')
```

2. Disassemble with Capstone to find the `jsb_set_xxtea_key` call:
```python
from capstone import *
addr = 0xAC41D4  # AppDelegate::applicationDidFinishLaunching
size = 672       # function size
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
for insn in md.disasm(code, addr):
    if insn.mnemonic == 'bl':
        # Check if target is jsb_set_xxtea_key PLT entry (usually around 0x1a95390)
        print(f'  0x{insn.address:x}: bl 0x{insn.operands[0].imm:x}')
```

3. Find the string data loaded before the `jsb_set_xxtea_key` call. Look for ADRP+ADD instructions loading data (e.g., `adrp x9, #0x7bc000` + `add x9, x9, #0xd85`). The data at that address is the key.

## Method C: Extract All .rodata Strings (Brute Force)
```python
import re
with open('libcocos2djs.so', 'rb') as f:
    data = f.read()
rodata_start = find_section_offset('.rodata')
rodata_end = rodata_start + section_size
for m in re.finditer(rb'[\x20-\x7e]{8,}', data[rodata_start:rodata_end]):
    key = m.group().decode()
    if try_decrypt(jsc_data, key):
        print(f'KEY FOUND: {key}')
        break
```
Note: Some keys are UUID prefixes (16 chars, e.g. `xxxxxxxx-xxxx-xx`), some are plain words. Try 4-32 char strings.

## XXTEA Decryption (Pure Python)
```python
DELTA = 0x9e3779b9

def to_uint32(data):
    n = (len(data) + 3) >> 2
    v = [0] * n
    for i, b in enumerate(data):
        v[i >> 2] |= b << ((i & 3) << 3)
    return v

def to_bytes(v, incl_len=False):
    n = len(v) << 2
    if incl_len:
        m = v[-1]
        if m < n - 7 or m > n - 4:
            return None
        n = m
    b = bytearray(n)
    for i in range(n):
        b[i] = (v[i >> 2] >> ((i & 3) << 3)) & 0xFF
    return bytes(b)

def xxtea_decrypt(data, key):
    if len(data) < 8:
        return None
    if len(key) < 16:
        key = key + b'\x00' * (16 - len(key))
    else:
        key = key[:16]
    v = to_uint32(data)
    k = to_uint32(key)
    n = len(v) - 1
    if n < 1: return None
    z = v[n]
    y = v[0]
    q = 6 + 52 // (n + 1)
    s = (q * DELTA) & 0xFFFFFFFF
    while s:
        e = (s >> 2) & 3
        for p in range(n, 0, -1):
            z = v[p - 1]
            mx = ((z>>5 ^ y<<2) + (y>>3 ^ z<<4)) ^ ((s ^ y) + (k[(p&3)^e] ^ z))
            v[p] = (v[p] - mx) & 0xFFFFFFFF
            y = v[p]
        z = v[n]
        mx = ((z>>5 ^ y<<2) + (y>>3 ^ z<<4)) ^ ((s ^ y) + (k[(0&3)^e] ^ z))
        v[0] = (v[0] - mx) & 0xFFFFFFFF
        y = v[0]
        s = (s - DELTA) & 0xFFFFFFFF
    return to_bytes(v, incl_len=True)

def xxtea_encrypt(data, key):
    if len(key) < 16:
        key = key + b'\x00' * (16 - len(key))
    else:
        key = key[:16]
    v = to_uint32(data)
    v.append(len(data))
    k = to_uint32(key)
    n = len(v) - 1
    z = v[n]
    y = v[0]
    q = 6 + 52 // (n + 1)
    s = 0
    for _ in range(q):
        s = (s + DELTA) & 0xFFFFFFFF
        e = (s >> 2) & 3
        for p in range(n):
            y = v[p + 1]
            mx = ((z>>5 ^ y<<2) + (y>>3 ^ z<<4)) ^ ((s ^ y) + (k[(p&3)^e] ^ z))
            v[p] = (v[p] + mx) & 0xFFFFFFFF
            z = v[p]
        y = v[0]
        mx = ((z>>5 ^ y<<2) + (y>>3 ^ z<<4)) ^ ((s ^ y) + (k[(n&3)^e] ^ z))
        v[n] = (v[n] + mx) & 0xFFFFFFFF
        z = v[n]
    return to_bytes(v, incl_len=False)
```

## Decrypt All Files
```python
import os, gzip
KEY = 'your_key_here'
for root, dirs, files in os.walk('assets'):
    for fname in files:
        if fname.endswith('.jsc'):
            src = os.path.join(root, fname)
            with open(src, 'rb') as f:
                data = f.read()
            result = xxtea_decrypt(data, KEY.encode())
            if result and result[:2] == b'\x1f\x8b':
                result = gzip.decompress(result)
            out = src.replace('.jsc', '.js')
            with open(out, 'wb') as f:
                f.write(result)
```

## File Format Notes
- `.jsc` extension is used for BOTH encrypted JS source AND SpiderMonkey bytecode
- Cocos Creator 2.x encrypted format: XXTEA → Gzip → plain JavaScript source
- First 4 bytes are XXTEA ciphertext (NOT a magic/signature header)
- Decrypted output starting with `\x1f\x8b` = gzip compressed
- Settings file (`settings.jsc`) is also encrypted but very small (~200 bytes encrypted)

## Tools
- `pyelftools` - ELF analysis
- `Capstone` - ARM64 disassembly  
- `xxtea-py` - alternative XXTEA library (requires MSVC on Windows)

## Known Issues
- `.init_array` entries may be all-zero (no static constructors)
- `jsb_set_xxtea_key` is often a 16-byte thunk tail-calling a PLT stub
- The key is stored in `.rodata` NOT as a standalone string but embedded between other data (e.g., near DWARF strings and C++ exception data)
