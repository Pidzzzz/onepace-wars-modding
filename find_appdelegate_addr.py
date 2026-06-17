from elftools.elf.elffile import ELFFile

with open(r'D:\PROJECT-GHE\extracted\lib\arm64-v8a\libcocos2djs.so', 'rb') as f:
    elf = ELFFile(f)
    
    # Search .dynsym for AppDelegate::applicationDidFinishLaunching
    dynsym = elf.get_section_by_name('.dynsym')
    dynstr = elf.get_section_by_name('.dynstr')
    
    print('Searching for key functions in .dynsym...')
    for sym in dynsym.iter_symbols():
        name = sym.name
        if 'AppDelegate' in name and 'applicationDidFinish' in name:
            print(f'\nFound: {name}')
            print(f'  st_value: 0x{sym.entry.st_value:x}')
            print(f'  st_size: {sym.entry.st_size}')
            print(f'  st_info: bind={sym.entry.st_info.bind}, type={sym.entry.st_info.type}')
            print(f'  st_shndx: {sym.entry.st_shndx}')
        if 'jsb_set_xxtea' in name:
            print(f'\nFound: {name}')
            print(f'  st_value: 0x{sym.entry.st_value:x}')
            print(f'  st_size: {sym.entry.st_size}')
    
    # Also find all dynamic relocations for jsb_set_xxtea_key
    rela_dyn = elf.get_section_by_name('.rela.dyn')
    if rela_dyn:
        print('\n\nDynamic relocations for jsb_set_xxtea_key...')
        for rel in rela_dyn.iter_relocations():
            sym = rel.symbol
            if sym and 'jsb_set_xxtea' in sym.name:
                print(f'  offset: 0x{rel.entry.r_offset:x}, addend: 0x{rel.entry.r_addend:x}, type: {rel.entry.r_info_type}')
    
    # Also check .rela.plt
    rela_plt = elf.get_section_by_name('.rela.plt')
    if rela_plt:
        print('\n\nPLT relocations for jsb_set_xxtea_key...')
        for rel in rela_plt.iter_relocations():
            sym = rel.symbol
            if sym and 'jsb_set_xxtea' in sym.name:
                print(f'  offset: 0x{rel.entry.r_offset:x}, addend: 0x{rel.entry.r_addend:x}, type: {rel.entry.r_info_type}')
                print(f'  -> This is at GOT address 0x{rel.entry.r_offset:x}')
