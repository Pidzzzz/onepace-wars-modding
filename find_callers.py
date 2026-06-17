import struct

with open(r'D:\PROJECT-GHE\extracted\lib\arm64-v8a\libcocos2djs.so', 'rb') as f:
    data = f.read()

targets = [0xb6b394, 0xb6b398, 0xb6b39c, 0xb6b3a0]

for target in targets:
    print(f"Calls targeting 0x{target:x}:")
    for offset in range(0, len(data), 4):
        insn = struct.unpack('<I', data[offset:offset+4])[0]
        if (insn >> 26) == 0x25:
            imm = ((insn & 0x3FFFFFF) << 38 >> 38)
            real_target = offset + imm
            if real_target == target:
                print(f"  BL at 0x{offset:x}")
        if (insn >> 26) == 0x05:
            imm = ((insn & 0x3FFFFFF) << 38 >> 38)
            real_target = offset + imm
            if real_target == target:
                print(f"  B at 0x{offset:x}")

print("\nAll BL callers grouped by target...")
bl_targets = {}
for offset in range(0, len(data), 4):
    insn = struct.unpack('<I', data[offset:offset+4])[0]
    if (insn >> 26) == 0x25:
        imm = ((insn & 0x3FFFFFF) << 38 >> 38)
        real_target = offset + imm
        if real_target not in bl_targets:
            bl_targets[real_target] = []
        bl_targets[real_target].append(offset)

if 0xb6b394 in bl_targets:
    print(f"\nCallers of 0xb6b394 (jsb_set_xxtea_key):")
    for caller in sorted(bl_targets[0xb6b394]):
        print(f"  0x{caller:x}")
else:
    print("\nNo BL calls directly to 0xb6b394 found")
    for addr in range(0xb6b380, 0xb6b3b0):
        if addr in bl_targets:
            print(f"  Callers of 0x{addr:x}: {bl_targets[addr]}")

print("\nSearching for ADRP to page 0x1bcc000 (bss struct)...")
for offset in range(0, len(data) - 4, 4):
    insn = struct.unpack('<I', data[offset:offset+4])[0]
    if (insn >> 24) == 0x90:
        immlo = (insn >> 29) & 3
        immhi = (insn >> 5) & 0x7FFFF
        imm = (immhi << 2) | immlo
        page_addr = (offset & ~0xFFF) + (imm << 12)
        if page_addr == 0x1bcc000:
            if offset + 4 < len(data):
                next_insn = struct.unpack('<I', data[offset+4:offset+8])[0]
                if (next_insn >> 24) == 0x91:
                    imm12 = (next_insn >> 10) & 0xFFF
                    target_addr = page_addr + imm12
                    if target_addr == 0x1bcc1e8:
                        print(f"  Ref at 0x{offset:x}: ADRP+ADD -> 0x1bcc1e8")
                        for i in range(max(0,offset-16), min(len(data),offset+24)):
                            if i % 4 == 0:
                                iv = struct.unpack('<I', data[i:i+4])[0]
                                lbl = ""
                                if (iv >> 26) == 0x25: lbl = "; BL"
                                elif (iv >> 26) == 0x05: lbl = "; B"
                                elif (iv >> 24) == 0x90: lbl = "; ADRP"
                                elif (iv >> 24) == 0x91: lbl = "; ADD"
                                elif (iv >> 24) == 0x8B: lbl = "; ADDS/SUBS?"
                                elif (iv >> 24) == 0xAA: lbl = "; MOV?"
                                print(f"    0x{i:x}: {iv:08x}{lbl}")
