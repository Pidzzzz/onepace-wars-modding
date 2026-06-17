import re
with open(r'D:\PROJECT-GHE\decrypted\assets\main\index.js', 'r', encoding='utf-8') as f:
    content = f.read()

# Find calDamage function definition
for m in re.finditer(r'calDamage\s*[:=]\s*function\s*\([^)]*\)\s*\{', content):
    start = m.start()
    line = content[:start].count(chr(10)) + 1
    # Find matching brace
    brace = content.index('{', m.start())
    depth = 1
    i = brace + 1
    while depth > 0 and i < len(content):
        if content[i] == '{': depth += 1
        elif content[i] == '}': depth -= 1
        i += 1
    func = content[m.start():i]
    if len(func) < 3000:
        print(f'=== calDamage at line ~{line} ({len(func)} chars) ===')
        print(func)
        print()

# Also find the function through prototype or object pattern
for m in re.finditer(r"(calDamage|calDamage\s*[:=]\s*\()", content):
    line = content[:m.start()].count(chr(10)) + 1
    if m.group() == 'calDamage':
        continue  # skip references, look for definition
    start = max(0, m.start()-200)
    end = min(len(content), m.start()+200)
    print(f'calDamage at line ~{line}: ...{content[start:end]}...')
    break
