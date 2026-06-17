import re
with open(r'D:\PROJECT-GHE\decrypted\assets\main\index.js', 'r', encoding='utf-8') as f:
    content = f.read()

# Find teamId initialization during battle setup
for m in re.finditer(r'teamId\s*[:=]\s*\d', content):
    line = content[:m.start()].count(chr(10)) + 1
    start = max(0, m.start()-100)
    end = min(len(content), m.end()+100)
    print(f'Line ~{line}: {content[start:end]}')
    print()
