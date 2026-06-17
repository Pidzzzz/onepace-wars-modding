"""Verify XXTEA encrypt/decrypt round-trip - fixed implementation"""
import struct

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

# Test round-trips
tests = [
    (b"testkey123", b"Hello, XXTEA World! This is a test."),
    (b"testkey123", b"Test123"),
    (b"real_key_12345", b"Secret message here"),
    (b"2dxLua", b"The quick brown fox jumps over the lazy dog"),
    (b"d14", b"Hello World"),
    (b"this is a very long key that exceeds 16 bytes", b"Short msg"),
]

for key, plain in tests:
    enc = xxtea_encrypt(plain, key)
    dec = xxtea_decrypt(enc, key)
    ok = "OK" if plain == dec else "FAIL"
    print(f"[{ok}] key={key!r} plain={plain!r}")
    print(f"  encrypted={enc.hex()}")
    if dec:
        print(f"  decrypted={dec!r}")
    else:
        print(f"  decrypted=None")
    print()

# Test with wrong key should produce garbage
enc3 = xxtea_encrypt(b"Secret message here", b"real_key_12345")
dec3_wrong = xxtea_decrypt(enc3, b"wrong_key!!!!!")
print(f"[INFO] Wrong key result: {dec3_wrong!r} (expected garbage or None)")

# Try common keys on small jsc
print()
jsc_head = bytes.fromhex("bf3b4c4b0100000000f2e5bd3fb54800008cf4000002000000")
for k in [b"2dxLua", b"d14", b"xxtea", b"default"]:
    d = xxtea_decrypt(jsc_head, k)
    if d:
        print(f"key={k!r}: decrypted to {d[:40]!r}")
    else:
        print(f"key={k!r}: decrypt failed")
