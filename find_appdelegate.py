import struct
with open(r'D:\PROJECT-GHE\extracted\lib\arm64-v8a\libcocos2djs.so', 'rb') as f:
    data = f.read()

def find_str(s):
    idx = data.find(s.encode())
    if idx >= 0:
        print(f'Found "{s}" at 0x{idx:x}')
        # Show surrounding bytes
        start = max(0, idx - 50)
        end = min(len(data), idx + len(s) + 50)
        print(f'  Context: {data[start:idx].hex()} [{data[start:idx]}] <<<{s}>>> [{data[idx+len(s):end].hex()}]')
    else:
        print(f'"{s}" not found')

find_str('AppDelegate')
find_str('applicationDidFinishLaunching')
find_str('applicationDidFinishLaunching')

import sys
sys.path.insert(0, r'D:\PROJECT-GHE')
from test_xxtea2 import xxtea_decrypt

with open(r'D:\PROJECT-GHE\extracted\assets\src\cocos2d-jsb.jsc', 'rb') as f:
    jsc_data = f.read()

print(f'\nFile size: {len(jsc_data)}, first 4 bytes: {jsc_data[:4].hex()}')

for key in ['2dxLua', 'd14', 'xxtea', 'default', 'encrypted']:
    result = xxtea_decrypt(jsc_data[4:], key.encode())
    status = 'SUCCESS' if result is not None else 'failed'
    print(f'  skip4+{key}: {status}')

for key in ['2dxLua', 'd14', 'xxtea', 'default', 'encrypted']:
    result = xxtea_decrypt(jsc_data, key.encode())
    status = 'SUCCESS' if result is not None else 'failed'
    print(f'  full+{key}: {status}')
