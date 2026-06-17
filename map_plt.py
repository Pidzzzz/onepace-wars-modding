from elftools.elf.elffile import ELFFile
import struct

f = open(r'D:\PROJECT-GHE\extracted\lib\arm64-v8a\libcocos2djs.so', 'rb')
elf = ELFFile(f)

plt_sec = elf.get_section_by_name('.plt')
plt_addr = plt_sec['sh_addr']
print(f'.plt at 0x{plt_addr:x}')

rela_plt = elf.get_section_by_name('.rela.plt')
if rela_plt:
    print(f'PLT relocation entries:')
    for idx, rel in enumerate(rela_plt.iter_relocations()):
        sym_entry = rel['r_info'] >> 32
        dynsym = elf.get_section_by_name('.dynsym')
        sym = dynsym.get_symbol(sym_entry)
        sym_name = sym.name
        r_offset = rel['r_offset']
        plt_entry_addr = plt_addr + 32 + idx * 16
        if plt_entry_addr in [0x1a95380, 0x1a95390, 0x1a953a0, 0x1a953b0, 0x1a953c0, 0x1a953d0, 0x1a953e0, 0x1a953f0, 0x1a95400, 0x1a95410, 0x1a95420]:
            print(f'  PLT [{idx:3d}] @ 0x{plt_entry_addr:x}: GOT=0x{r_offset:x} -> {sym_name}')

f.close()
