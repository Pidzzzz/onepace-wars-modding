import sys
sys.path.insert(0, r'D:\PROJECT-GHE')
from test_xxtea2 import xxtea_decrypt

uuids = [
    '000c44a1-7deb-42b6-9291-038317cc2301',
    '00509927-27a7-4ae0-866d-bdc6ea03bda0',
    '0068270b-eb2c-4e9d-8522-263818e4639b',
    '57820e8a-79c2-41b7-b34b-895229722fbf',
    '10208',
    '10208_key',
    '526121dea5',
    '6ca888b7-1886-41aa-980b-1bc3490ceb13',
]

with open(r'D:\PROJECT-GHE\extracted\assets\src\cocos2d-jsb.jsc', 'rb') as f:
    data = f.read()

for key in uuids:
    result = xxtea_decrypt(data, key.encode())
    if result is not None:
        print(f'KEY FOUND: {key!r} ({len(result)} bytes)')
        break
    else:
        print(f'  {key!r}: failed')
else:
    print('All keys failed')
