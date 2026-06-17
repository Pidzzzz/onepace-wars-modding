# One Pace Wars - Modding Tools

Tools and methodology for decrypting and modding Cocos Creator 2.x games, specifically for **One Pace Wars**.

## XXTEA Key

```
aa4a5dc9-2bce-45
```

## Decryption Method

See [cocos2djs-decrypt-skill.md](cocos2djs-decrypt-skill.md) for the full methodology.

## Files

| File | Description |
|------|-------------|
| `test_xxtea2.py` | Pure Python XXTEA encrypt/decrypt implementation |
| `encrypt_mod.py` | Re-encrypt modded JS back to `.jsc` format |
| `mod_and_repack.py` | Full mod + repack automation |
| `cocos2djs-decrypt-skill.md` | Step-by-step decryption guide |

## Damage Mod

Applied in `calDamage` function:
```js
e.teamId == 1 && t.teamId != 1 && (g *= 1000);
```

- Player attacks enemies → **1000x damage**
- Enemies attack player → **normal damage**
- Works for all PvE content

## How to Use

1. Decrypt `.jsc` files using the method in the skill doc
2. Edit the game logic in `assets/main/index.js`
3. Run `python encrypt_mod.py` to re-encrypt
4. Replace `assets/main/index.jsc` in the APK

## Other Moddable Features

See [cocos2djs-decrypt-skill.md](cocos2djs-decrypt-skill.md) for full list of configurable values including:
- Starting currency (coin/gem)
- Gacha costs and cooldowns
- Feature unlock levels
- Battle time limits
- Shop refresh costs
- Arena cooldowns
- Character upgrade costs
- VIP max level

## Disclaimer

For educational purposes only. Use at your own risk.
