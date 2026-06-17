#!/usr/bin/env python3
"""
XXTEA Key Finder for Cocos Creator 2.x Games
=============================================

Automatically finds the XXTEA encryption key used to encrypt .jsc files
in Cocos Creator 2.x games (Android/iOS).

Usage:
    python xxtea_key_finder.py <path_to_so_or_apk>

Methods:
    A. Quick string search near "jsb-adapter" (fastest)
    B. Disassemble AppDelegate::applicationDidFinishLaunching (most reliable)
    C. Brute force all .rodata strings (fallback)

Requirements:
    pip install pyelftools capstone

Author: Pidzzzz
License: Educational purposes only
"""

import sys
import os
import re
import struct
import gzip
import zipfile
import tempfile
import argparse
from pathlib import Path

# ============================================================
# XXTEA Implementation
# ============================================================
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
    if n < 1:
        return None
    z = v[n]
    y = v[0]
    q = 6 + 52 // (n + 1)
    s = (q * DELTA) & 0xFFFFFFFF
    while s:
        e = (s >> 2) & 3
        for p in range(n, 0, -1):
            z = v[p - 1]
            mx = ((z >> 5 ^ y << 2) + (y >> 3 ^ z << 4)) ^ ((s ^ y) + (k[(p & 3) ^ e] ^ z))
            v[p] = (v[p] - mx) & 0xFFFFFFFF
            y = v[p]
        z = v[n]
        mx = ((z >> 5 ^ y << 2) + (y >> 3 ^ z << 4)) ^ ((s ^ y) + (k[(0 & 3) ^ e] ^ z))
        v[0] = (v[0] - mx) & 0xFFFFFFFF
        y = v[0]
        s = (s - DELTA) & 0xFFFFFFFF
    return to_bytes(v, incl_len=True)

def try_decrypt_jsc(jsc_data, key_str):
    """Try to decrypt a .jsc file with given key. Returns decompressed data or None."""
    key = key_str.encode('utf-8')
    
    # Try full data
    result = xxtea_decrypt(jsc_data, key)
    if result is not None:
        if result[:2] == b'\x1f\x8b':
            try:
                return gzip.decompress(result)
            except Exception:
                pass
        return result
    
    # Try skipping first 4 bytes (some games add a header)
    if len(jsc_data) > 4:
        result = xxtea_decrypt(jsc_data[4:], key)
        if result is not None:
            if result[:2] == b'\x1f\x8b':
                try:
                    return gzip.decompress(result)
                except Exception:
                    pass
            return result
    
    return None

def is_valid_js(data):
    """Check if data looks like valid JavaScript."""
    if data is None or len(data) < 10:
        return False
    # Check for common JS patterns
    text = data[:500].decode('utf-8', errors='ignore')
    indicators = ['function', 'var ', 'const ', 'let ', 'class ', 'require', 
                  'module', 'exports', 'cc.', 'cc,', '{', '}', '(', ')']
    score = sum(1 for ind in indicators if ind in text)
    return score >= 2

# ============================================================
# Method A: Quick String Search
# ============================================================
def method_a_quick_search(so_data):
    """Search near 'jsb-adapter' string for potential keys."""
    print("\n[Method A] Quick string search near 'jsb-adapter'...")
    
    idx = so_data.find(b'jsb-adapter')
    if idx < 0:
        print("  'jsb-adapter' not found, skipping Method A")
        return []
    
    print(f"  Found 'jsb-adapter' at offset 0x{idx:x}")
    
    candidates = []
    # Search 2000 bytes before jsb-adapter
    start = max(0, idx - 2000)
    context = so_data[start:idx]
    
    for m in re.finditer(rb'[\x20-\x7e]{6,}', context):
        s = m.group().decode('ascii', errors='ignore')
        offset = start + m.start()
        # Filter: likely keys are UUID-like or short alphanumeric strings
        if 6 <= len(s) <= 32 and re.match(r'^[a-zA-Z0-9_\-]+$', s):
            candidates.append((s, offset, 'jsb-adapter proximity'))
    
    # Also search after jsb-adapter
    end = min(len(so_data), idx + 2000)
    context_after = so_data[idx + len(b'jsb-adapter'):end]
    for m in re.finditer(rb'[\x20-\x7e]{6,}', context_after):
        s = m.group().decode('ascii', errors='ignore')
        offset = idx + len(b'jsb-adapter') + m.start()
        if 6 <= len(s) <= 32 and re.match(r'^[a-zA-Z0-9_\-]+$', s):
            candidates.append((s, offset, 'jsb-adapter proximity'))
    
    # Also search for UUID patterns specifically
    for m in re.finditer(rb'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}', context):
        s = m.group().decode('ascii', errors='ignore')
        offset = start + m.start()
        candidates.append((s, offset, 'UUID pattern'))
    
    print(f"  Found {len(candidates)} candidate keys")
    return candidates

# ============================================================
# Method B: Disassemble AppDelegate
# ============================================================
def method_b_disassemble(so_data):
    """Find key via AppDelegate::applicationDidFinishLaunching disassembly."""
    print("\n[Method B] Disassemble AppDelegate...")
    
    try:
        from elftools.elf.elffile import ELFFile
        from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
    except ImportError as e:
        print(f"  Skipped: {e}")
        print("  Install with: pip install pyelftools capstone")
        return []
    
    candidates = []
    
    try:
        elf = ELFFile(so_data if isinstance(so_data, bytes) else open(so_data, 'rb'))
    except Exception as e:
        # If ELFFile needs a file-like object, write to temp
        import io
        if isinstance(so_data, bytes):
            elf = ELFFile(io.BytesIO(so_data))
        else:
            print(f"  Error reading ELF: {e}")
            return []
    
    # Find AppDelegate::applicationDidFinishLaunching
    dynsym = elf.get_section_by_name('.dynsym')
    if not dynsym:
        print("  .dynsym not found")
        return []
    
    appdelegate_addr = None
    xxtea_key_addr = None
    
    for sym in dynsym.iter_symbols():
        if 'applicationDidFinishLaunching' in sym.name:
            appdelegate_addr = sym.entry.st_value
            print(f"  Found: {sym.name} @ 0x{appdelegate_addr:x}")
        if 'jsb_set_xxtea_key' in sym.name:
            xxtea_key_addr = sym.entry.st_value
            print(f"  Found: {sym.name} @ 0x{xxtea_key_addr:x}")
    
    if not appdelegate_addr:
        print("  AppDelegate::applicationDidFinishLaunching not found")
        return []
    
    # Read code section
    code_section = None
    for section in elf.iter_sections():
        addr = section['sh_addr']
        size = section['sh_size']
        if addr <= appdelegate_addr < addr + size:
            offset = appdelegate_addr - addr + section['sh_offset']
            code_data = so_data if isinstance(so_data, bytes) else open(so_data, 'rb').read()
            code = code_data[offset:offset + min(size, 2048)]
            code_section = (offset, code)
            break
    
    if not code_section:
        print("  Could not find code section for AppDelegate")
        return []
    
    offset, code = code_section
    print(f"  Code at file offset 0x{offset:x}, length {len(code)} bytes")
    
    # Disassemble
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    
    # Track ADRP+ADD pairs to find string loads
    adrp_regs = {}
    
    for insn in md.disasm(code, appdelegate_addr):
        if insn.mnemonic == 'adrp':
            # ADRP loads page address
            if len(insn.operands) >= 2:
                reg = insn.operands[0].reg
                imm = insn.operands[1].imm
                page = (insn.address & ~0xFFF) + imm
                adrp_regs[reg] = page
        
        elif insn.mnemonic == 'add':
            # ADD adds offset to page
            if len(insn.operands) >= 3:
                rd = insn.operands[0].reg
                rn = insn.operands[1].reg
                if rn in adrp_regs and len(insn.operands) > 2:
                    imm = insn.operands[2].imm
                    full_addr = adrp_regs[rn] + imm
                    # Store as potential string address
                    adrp_regs[rd] = full_addr
        
        elif insn.mnemonic in ('bl', 'blr'):
            if len(insn.operands) >= 1:
                target = insn.operands[0].imm if insn.operands[0].type == 2 else None
                if target and xxtea_key_addr and abs(target - xxtea_key_addr) < 0x100:
                    # This is a call to jsb_set_xxtea_key
                    # The string address should be in x0 or another register
                    print(f"  Found jsb_set_xxtea_key call @ 0x{insn.address:x}")
                    
                    # Try to find the string from register state
                    for reg, addr in adrp_regs.items():
                        if isinstance(addr, int) and 0x1000 < addr < len(so_data if isinstance(so_data, bytes) else b'') - 16:
                            # Try to read string at this address
                            data = so_data if isinstance(so_data, bytes) else open(so_data, 'rb').read()
                            # Find the .rodata section base
                            for section in elf.iter_sections():
                                sec_addr = section['sh_addr']
                                sec_size = section['sh_size']
                                sec_offset = section['sh_offset']
                                if sec_addr <= addr < sec_addr + sec_size:
                                    file_offset = addr - sec_addr + sec_offset
                                    if file_offset + 32 <= len(data):
                                        raw = data[file_offset:file_offset + 32]
                                        # Extract null-terminated string
                                        end = raw.find(b'\x00')
                                        if end > 0:
                                            key_str = raw[:end].decode('ascii', errors='ignore')
                                            if 4 <= len(key_str) <= 32:
                                                candidates.append((key_str, addr, 'AppDelegate disasm'))
                                    break
    
    print(f"  Found {len(candidates)} candidate keys")
    return candidates

# ============================================================
# Method C: Brute Force .rodata Strings
# ============================================================
def method_c_bruteforce(so_data, jsc_sample):
    """Try all strings from .rodata as potential keys."""
    print("\n[Method C] Brute force .rodata strings...")
    
    if jsc_sample is None:
        print("  No .jsc sample provided, skipping")
        return []
    
    try:
        from elftools.elf.elffile import ELFFile
        import io
        elf = ELFFile(io.BytesIO(so_data) if isinstance(so_data, bytes) else so_data)
    except Exception as e:
        print(f"  ELF parse error: {e}")
        # Fallback: search entire binary for strings
        print("  Falling back to full binary string search...")
        return _bruteforce_fallback(so_data, jsc_sample)
    
    candidates = []
    tested = set()
    
    rodata = None
    for section in elf.iter_sections():
        if section.name == '.rodata':
            rodata = section
            break
    
    if not rodata:
        print("  .rodata not found, using fallback")
        return _bruteforce_fallback(so_data, jsc_sample)
    
    data = so_data if isinstance(so_data, bytes) else open(so_data, 'rb').read()
    start = rodata['sh_offset']
    end = start + rodata['sh_size']
    rodata_data = data[start:end]
    
    print(f"  Scanning .rodata ({len(rodata_data):,} bytes)...")
    
    # Extract all printable strings of length 4-32
    count = 0
    for m in re.finditer(rb'[\x20-\x7e]{4,32}', rodata_data):
        s = m.group().decode('ascii', errors='ignore')
        # Filter: likely keys are alphanumeric with special chars
        if re.match(r'^[a-zA-Z0-9_\-\.]+$', s) and s not in tested:
            tested.add(s)
            count += 1
            # Try as key
            result = try_decrypt_jsc(jsc_sample, s)
            if result is not None and is_valid_js(result):
                offset = start + m.start()
                candidates.append((s, offset, '.rodata brute force'))
                print(f"  [FOUND] Key: {s!r} at 0x{offset:x}")
    
    print(f"  Tested {count} unique strings")
    print(f"  Found {len(candidates)} candidate keys")
    return candidates

def _bruteforce_fallback(data, jsc_sample):
    """Fallback brute force on entire binary."""
    candidates = []
    tested = set()
    
    print(f"  Scanning entire binary ({len(data):,} bytes)...")
    
    count = 0
    for m in re.finditer(rb'[\x20-\x7e]{4,32}', data):
        s = m.group().decode('ascii', errors='ignore')
        if re.match(r'^[a-zA-Z0-9_\-\.]+$', s) and s not in tested:
            tested.add(s)
            count += 1
            result = try_decrypt_jsc(jsc_sample, s)
            if result is not None and is_valid_js(result):
                candidates.append((s, m.start(), 'binary brute force'))
                print(f"  [FOUND] Key: {s!r} at 0x{m.start():x}")
    
    print(f"  Tested {count} unique strings")
    return candidates

# ============================================================
# Main Key Finder
# ============================================================
def find_xxtea_key(so_path, jsc_path=None):
    """
    Find XXTEA key for a Cocos Creator 2.x game.
    
    Args:
        so_path: Path to libcocos2djs.so or APK file
        jsc_path: Path to a .jsc file for verification (optional)
    
    Returns:
        List of (key, offset, method) tuples
    """
    print(f"=" * 60)
    print(f"XXTEA Key Finder for Cocos Creator 2.x")
    print(f"=" * 60)
    print(f"\nInput: {so_path}")
    
    # Handle APK file
    if so_path.lower().endswith('.apk'):
        print("\n[APK] Extracting .so from APK...")
        so_path = extract_so_from_apk(so_path)
        if so_path is None:
            print("  No .so file found in APK!")
            return []
    
    # Read .so data
    with open(so_path, 'rb') as f:
        so_data = f.read()
    print(f"  .so size: {len(so_data):,} bytes")
    
    # Find .jsc sample for verification
    if jsc_path is None:
        jsc_path = find_jsc_sample(os.path.dirname(so_path))
    
    jsc_sample = None
    if jsc_path:
        with open(jsc_path, 'rb') as f:
            jsc_sample = f.read()
        print(f"  .jsc sample: {jsc_path} ({len(jsc_sample):,} bytes)")
    
    # Run all methods
    all_candidates = []
    
    # Method A: Quick search
    candidates = method_a_quick_search(so_data)
    all_candidates.extend(candidates)
    
    # Method B: Disassemble
    candidates = method_b_disassemble(so_data)
    all_candidates.extend(candidates)
    
    # Method C: Brute force (only if we have a .jsc sample)
    if jsc_sample:
        candidates = method_c_bruteforce(so_data, jsc_sample)
        all_candidates.extend(candidates)
    
    # Verify all candidates
    if jsc_sample:
        print(f"\n{'=' * 60}")
        print(f"Verification: testing {len(all_candidates)} candidates against .jsc file")
        print(f"{'=' * 60}")
        
        verified = []
        for key_str, offset, method in all_candidates:
            result = try_decrypt_jsc(jsc_sample, key_str)
            if result is not None and is_valid_js(result):
                verified.append((key_str, offset, method))
                print(f"  [VERIFIED] Key: {key_str!r} (method: {method})")
                print(f"             Decrypted {len(result):,} bytes of valid JavaScript")
            else:
                print(f"  [REJECTED] Key: {key_str!r} (method: {method})")
        
        all_candidates = verified
    
    # Print results
    print(f"\n{'=' * 60}")
    print(f"RESULTS")
    print(f"{'=' * 60}")
    
    if all_candidates:
        for i, (key, offset, method) in enumerate(all_candidates):
            print(f"\n  Key {i+1}: {key!r}")
            print(f"  Offset: 0x{offset:x}")
            print(f"  Method: {method}")
        
        print(f"\n  Best key: {all_candidates[0][0]!r}")
        return all_candidates
    else:
        print("\n  No valid key found!")
        print("  Try manually inspecting the .so file or using a different .jsc sample.")
        return []

def extract_so_from_apk(apk_path):
    """Extract libcocos2djs.so from APK file."""
    try:
        with zipfile.ZipFile(apk_path, 'r') as z:
            # Look for libcocos2djs.so in common locations
            for name in z.namelist():
                if 'libcocos2djs.so' in name:
                    # Extract to temp
                    tmp = tempfile.mktemp(suffix='.so')
                    with z.open(name) as src, open(tmp, 'wb') as dst:
                        dst.write(src.read())
                    print(f"  Extracted: {name} -> {tmp}")
                    return tmp
            
            print("  libcocos2djs.so not found in APK")
            return None
    except Exception as e:
        print(f"  Error extracting APK: {e}")
        return None

def find_jsc_sample(directory):
    """Find a .jsc file to use as verification sample."""
    for root, dirs, files in os.walk(directory):
        for f in files:
            if f.endswith('.jsc'):
                return os.path.join(root, f)
    return None

# ============================================================
# CLI Entry Point
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description='Find XXTEA key for Cocos Creator 2.x games',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python xxtea_key_finder.py libcocos2djs.so
  python xxtea_key_finder.py game.apk
  python xxtea_key_finder.py libcocos2djs.so --jsc sample.jsc
  python xxtea_key_finder.py extracted/lib/arm64-v8a/libcocos2djs.so

Methods:
  A. Quick string search near 'jsb-adapter' (fastest)
  B. Disassemble AppDelegate (most reliable, requires capstone)
  C. Brute force .rodata strings (fallback, requires pyelftools)

Requirements:
  pip install pyelftools capstone
        """
    )
    parser.add_argument('so_path', help='Path to libcocos2djs.so or APK file')
    parser.add_argument('--jsc', help='Path to .jsc file for verification')
    parser.add_argument('--method', choices=['a', 'b', 'c', 'all'], default='all',
                        help='Method to use (default: all)')
    
    args = parser.parse_args()
    
    if not os.path.exists(args.so_path):
        print(f"Error: File not found: {args.so_path}")
        sys.exit(1)
    
    results = find_xxtea_key(args.so_path, args.jsc)
    
    if results:
        print(f"\n{'=' * 60}")
        print(f"Usage:")
        print(f"  KEY = '{results[0][0]}'")
        print(f"{'=' * 60}")
        sys.exit(0)
    else:
        sys.exit(1)

if __name__ == '__main__':
    main()
