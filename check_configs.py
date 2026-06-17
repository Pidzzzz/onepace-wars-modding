import os, json
for root, dirs, files in os.walk(r'D:\PROJECT-GHE\extracted\assets'):
    for f in files:
        if f == 'config.json':
            fp = os.path.join(root, f)
            with open(fp, 'r') as fh:
                content = fh.read()
            rel = os.path.relpath(fp, r'D:\PROJECT-GHE\extracted')
            print(f'=== {rel} ({len(content)} bytes) ===')
            try:
                data = json.loads(content)
                for key in data:
                    if any(k in key.lower() for k in ['key', 'encrypt', 'xxtea']):
                        print(f'  {key} = {data[key]}')
                print(f'  top-level keys: {list(data.keys())[:20]}')
            except Exception as e:
                print(f'  Parse error: {e}')
                print(f'  first 200: {content[:200]}')
            print()
