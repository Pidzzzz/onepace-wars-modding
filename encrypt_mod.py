import sys, os, gzip
sys.path.insert(0, r'D:\PROJECT-GHE')
from test_xxtea2 import xxtea_encrypt

KEY = 'aa4a5dc9-2bce-45'
SRC = r'D:\PROJECT-GHE\decrypted\assets\main\index.js'
OUT = r'D:\PROJECT-GHE\mod_result\assets\main\index.jsc'

with open(SRC, 'rb') as f:
    js_data = f.read()

gz_data = gzip.compress(js_data)
enc_data = xxtea_encrypt(gz_data, KEY.encode())

with open(OUT, 'wb') as f:
    f.write(enc_data)

print(f'Done! {OUT}')
print(f'  JS source: {len(js_data):,} bytes')
print(f'  Gzipped:   {len(gz_data):,} bytes')
print(f'  Encrypted: {len(enc_data):,} bytes')
print(f'\nReplace -> assets/main/index.jsc in the APK')
