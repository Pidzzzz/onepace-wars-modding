from capstone import *
import struct

with open(r'D:\PROJECT-GHE\extracted\lib\arm64-v8a\libcocos2djs.so', 'rb') as f:
    data = f.read()

# AppDelegate::applicationDidFinishLaunching at 0xac41d4, size 672
addr = 0xac41d4
size = 672
code = data[addr:addr+size]

md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True

print(f'Disassembling AppDelegate::applicationDidFinishLaunching() @ 0x{addr:x} (size={size}):')
for insn in md.disasm(code, addr):
    # Check for interesting instructions
    mn = insn.mnemonic
    extra = ''
    
    # Show all instructions
    op_str = insn.op_str
    if mn == 'adrp':
        extra = f'  ; page=0x{insn.address:x}' 
    elif mn == 'add':
        extra = f'  ; rd={insn.operands[0].reg}' if insn.operands else ''
    elif mn in ('bl', 'b', 'blr'):
        extra = f'  ; target=0x{insn.operands[0].imm}' if insn.operands else ''
        if hasattr(insn.operands[0], 'imm'):
            tgt = insn.operands[0].imm
            # Check if target is a known function
            if tgt == 0xb6b394:
                extra += '  <-- jsb_set_xxtea_key!'
            elif tgt == 0xba1f18:
                extra += '  <-- xxtea_decrypt!'
            elif tgt == 0xba1bf4:
                extra += '  <-- xxtea_encrypt!'
    
    print(f'  0x{insn.address:x}: {insn.mnemonic:10s} {insn.op_str}{extra}')
