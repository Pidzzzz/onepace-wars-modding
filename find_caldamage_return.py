with open(r'D:\PROJECT-GHE\decrypted\assets\main\index.js', 'r', encoding='utf-8') as f:
    content = f.read()

# Find calDamage function end
import re
for m in re.finditer(r'calDamage\s*[:=]\s*function', content):
    start_off = m.start()
    # Find final return
    # The function ends with a return of { damage: ..., linkDmg: ..., etc }
    # Followed by \n} (closing brace for function)
    # The function has nested braces, so I need to track
    func_start = content.index('{', m.start())
    depth = 1
    i = func_start + 1
    while depth > 0 and i < len(content):
        if content[i] == '{': depth += 1
        elif content[i] == '}': depth -= 1
        i += 1
    
    func_end = i
    
    # Now find the correct injection point - right before the final return
    # Find last return statement within function
    last_return = content.rfind('return {', m.start(), func_end)
    
    print(f'Function: offset {start_off} to {func_end}')
    print(f'Last return at offset {last_return}')
    print(f'Return content: {content[last_return:func_end]}')
    print()
    print(f'Line numbers:')
    print(f'  Start: {content[:start_off].count(chr(10))+1}')
    print(f'  End: {content[:func_end].count(chr(10))+1}')
    print(f'  Return: {content[:last_return].count(chr(10))+1}')
    break
