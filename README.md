# One Pace Wars - Modding Tools

Tools and methodology for decrypting and modding Cocos Creator 2.x games, specifically for **One Pace Wars**.

## Quick Start

```bash
# 1. Find the XXTEA key from the game's .so file
python xxtea_key_finder.py libcocos2djs.so

# 2. Auto-mod the game (decrypt + apply skip mods + re-encrypt)
python onepace_modder.py auto /path/to/game --key YOUR_KEY --skip

# 3. Or do it step by step
python onepace_modder.py decrypt index.jsc index.js --key YOUR_KEY
python onepace_modder.py mod index.js index_modded.js --skip
python onepace_modder.py encrypt index_modded.js index.jsc --key YOUR_KEY
```

## XXTEA Key

```
aa4a5dc9-2bce-45
```

## Tools

| Tool | Description |
|------|-------------|
| `xxtea_key_finder.py` | Auto-find XXTEA key from .so or APK |
| `onepace_modder.py` | Decrypt, mod, encrypt .jsc files |
| `test_xxtea2.py` | Pure Python XXTEA encrypt/decrypt |
| `encrypt_mod.py` | Re-encrypt modded JS to .jsc |
| `mod_and_repack.py` | Full mod + repack APK automation |

## Features (Skip Mod)

| Feature | Description |
|---------|-------------|
| Skip Battle | Skip button on ALL battle types |
| 0 Cooldown | No wait time to skip |
| Force Win | Skip = win + 3 stars |
| Island Support | Skip works in Island mode |
| Auto Skip | Skip tutorial/cutscenes |

## Supported Battle Types

- SMAP (Story Map)
- ARENA_PK
- PRACTICE
- TAIL
- BOSS
- GUILD_BOSS
- ISLAND
- EXPEDITION
- TIME_PEAK

## Key Finder Methods

| Method | Description | Reliability |
|--------|-------------|-------------|
| A. String Search | Search near 'jsb-adapter' | Fast |
| B. Disassemble | Analyze AppDelegate | Most Reliable |
| C. Brute Force | Try all .rodata strings | Fallback |

## Requirements

```bash
pip install pyelftools capstone
```

## File Structure

```
??? xxtea_key_finder.py     # Find XXTEA key
??? onepace_modder.py       # Main modding tool
??? test_xxtea2.py          # XXTEA implementation
??? encrypt_mod.py          # Re-encrypt tool
??? mod_and_repack.py       # APK repack tool
??? cocos2djs-decrypt-skill.md  # Detailed guide
??? find_*.py               # Various analysis tools
```

## How It Works

1. Cocos Creator 2.x encrypts `.js` files with XXTEA + Gzip
2. The key is stored in `libcocos2djs.so`
3. We decrypt ? mod ? re-encrypt ? replace in APK

## Disclaimer

For educational purposes only. Use at your own risk.
