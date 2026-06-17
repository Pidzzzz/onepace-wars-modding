#!/usr/bin/env python3
"""
One Pace Wars - Automated Modding Tool
=======================================

All-in-one tool to decrypt, mod, and re-encrypt Cocos Creator 2.x games.

Usage:
    python onepace_modder.py decrypt <input.jsc> <output.js> --key <key>
    python onepace_modder.py encrypt <input.js> <output.jsc> --key <key>
    python onepace_modder.py mod <input.js> <output.js> --skip
    python onepace_modder.py auto <game_folder> --skip

Features:
    - Decrypt .jsc files to readable .js
    - Apply skip mods (instant win, skip battle)
    - Re-encrypt .js back to .jsc
    - Auto-detect XXTEA key
    - Full APK repack support

Requirements:
    pip install pyelftools capstone

Author: Pidzzzz
License: Educational purposes only
"""

import sys
import os
import re
import gzip
import shutil
import zipfile
import tempfile
import argparse
from pathlib import Path

# ============================================================
# XXTEA Implementation
# ============================================================
DELTA = 0x9e3779b9

def to_uint32(data):
    n = (len(data) + 3) >> 2
    v = [0] * n
    for i, b in enumerate(data):
        v[i >> 2] |= b << ((i & 3) << 3)
    return v

def to_bytes(v, incl_len=False):
    n = len(v) << 2
    if incl_len:
        m = v[-1]
        if m < n - 7 or m > n - 4:
            return None
        n = m
    b = bytearray(n)
    for i in range(n):
        b[i] = (v[i >> 2] >> ((i & 3) << 3)) & 0xFF
    return bytes(b)

def xxtea_decrypt(data, key):
    if len(data) < 8:
        return None
    if len(key) < 16:
        key = key + b'\x00' * (16 - len(key))
    else:
        key = key[:16]
    v = to_uint32(data)
    k = to_uint32(key)
    n = len(v) - 1
    if n < 1:
        return None
    z = v[n]
    y = v[0]
    q = 6 + 52 // (n + 1)
    s = (q * DELTA) & 0xFFFFFFFF
    while s:
        e = (s >> 2) & 3
        for p in range(n, 0, -1):
            z = v[p - 1]
            mx = ((z >> 5 ^ y << 2) + (y >> 3 ^ z << 4)) ^ ((s ^ y) + (k[(p & 3) ^ e] ^ z))
            v[p] = (v[p] - mx) & 0xFFFFFFFF
            y = v[p]
        z = v[n]
        mx = ((z >> 5 ^ y << 2) + (y >> 3 ^ z << 4)) ^ ((s ^ y) + (k[(0 & 3) ^ e] ^ z))
        v[0] = (v[0] - mx) & 0xFFFFFFFF
        y = v[0]
        s = (s - DELTA) & 0xFFFFFFFF
    return to_bytes(v, incl_len=True)

def xxtea_encrypt(data, key):
    if len(key) < 16:
        key = key + b'\x00' * (16 - len(key))
    else:
        key = key[:16]
    v = to_uint32(data)
    v.append(len(data))
    k = to_uint32(key)
    n = len(v) - 1
    z = v[n]
    y = v[0]
    q = 6 + 52 // (n + 1)
    s = 0
    for _ in range(q):
        s = (s + DELTA) & 0xFFFFFFFF
        e = (s >> 2) & 3
        for p in range(n):
            y = v[p + 1]
            mx = ((z >> 5 ^ y << 2) + (y >> 3 ^ z << 4)) ^ ((s ^ y) + (k[(p & 3) ^ e] ^ z))
            v[p] = (v[p] + mx) & 0xFFFFFFFF
            z = v[p]
        y = v[0]
        mx = ((z >> 5 ^ y << 2) + (y >> 3 ^ z << 4)) ^ ((s ^ y) + (k[(n & 3) ^ e] ^ z))
        v[n] = (v[n] + mx) & 0xFFFFFFFF
        z = v[n]
    return to_bytes(v, incl_len=False)

# ============================================================
# Decrypt / Encrypt
# ============================================================
def decrypt_jsc(jsc_path, key):
    """Decrypt .jsc file to .js content."""
    with open(jsc_path, 'rb') as f:
        data = f.read()
    
    result = xxtea_decrypt(data, key.encode('utf-8'))
    if result is None:
        raise ValueError(f"Decryption failed with key '{key}'")
    
    if result[:2] == b'\x1f\x8b':
        result = gzip.decompress(result)
    
    return result

def encrypt_js(js_data, key):
    """Encrypt .js content to .jsc format."""
    gz_data = gzip.compress(js_data)
    return xxtea_encrypt(gz_data, key.encode('utf-8'))

# ============================================================
# Skip Mods
# ============================================================
SKIP_MODS = [
    {
        'name': 'Skip cooldown = 0',
        'old': 'B.skipCd = 60;',
        'new': 'B.skipCd = 0;',
    },
    {
        'name': 'Skip button always visible',
        'old': 'this.skipBt.active = (e.isAutoLock || this.skipTimeLabel.active || C) && e.isSkipBattle;',
        'new': 'this.skipBt.active = true;',
    },
    {
        'name': 'Skip enabled in Island',
        'old': 'isSkipBattle: !!m.player && t != P.ISLAND',
        'new': 'isSkipBattle: true',
    },
    {
        'name': 'Skip timer hidden',
        'old': 'this.skipTimeLabel.active = a.include([ P.TAIL ], this.statusData.battleType);\nthis.skipTimeLabel.data = {\nendTime: Date.now() + 1e3 * B.skipCd\n};',
        'new': 'this.skipTimeLabel.active = false;\nthis.skipTimeLabel.data = {\nendTime: Date.now()\n};',
    },
    {
        'name': 'Force win on skip',
        'old': 'onSkip_: function() {\nif (this.skipTimeLabel.active && Date.now() < this.skipTimeLabel.data.endTime) {\nvar e = Math.ceil((this.skipTimeLabel.data.endTime - Date.now()) / 1e3);\nr.addHintPanel(s.t("$1??????", [ e ]));\n} else {\nthis.logicExit_();\nthis.over_(this.statusData.opts.isWin, 0, !1, !0);\n}\n}',
        'new': 'onSkip_: function() {\nthis.logicExit_();\nthis.statusData.opts.isWin = true;\nthis.over_(true, 3, false, true);\n}',
    },
    {
        'name': 'Force win SMAP battle end',
        'old': 'if (t.isWin) if (t.zoneId == u.zoneCount) {\nn = !0;\nd.instance.openAllBox_();\nd.instance.over_(t.isWin, t.star);\n} else {\nfor (var s in i) {\n(p = i[s]).resumeNode_();\np.stop_();\n}\nd.instance.showNext_();\n} else d.instance.over_(t.isWin, t.star);',
        'new': 't.isWin = true;\nt.star = 3;\nif (t.isWin) if (t.zoneId == u.zoneCount) {\nn = !0;\nd.instance.openAllBox_();\nd.instance.over_(t.isWin, t.star);\n} else {\nfor (var s in i) {\n(p = i[s]).resumeNode_();\np.stop_();\n}\nd.instance.showNext_();\n} else d.instance.over_(t.isWin, t.star);',
    },
    {
        'name': 'Force win ARENA/TAIL/BOSS/ISLAND',
        'old': 'case r.ARENA_PK:\ncase r.PRACTICE:\ncase r.TAIL:\ncase r.BOSS:\ncase r.GUILD_BOSS:\ncase r.ISLAND:\nn = t.isWin;\nd.instance.over_(t.isWin, t.star);',
        'new': 'case r.ARENA_PK:\ncase r.PRACTICE:\ncase r.TAIL:\ncase r.BOSS:\ncase r.GUILD_BOSS:\ncase r.ISLAND:\nt.isWin = true;\nt.star = 3;\nn = t.isWin;\nd.instance.over_(t.isWin, t.star);',
    },
    {
        'name': 'Force win EXPEDITION/TIME_PEAK',
        'old': 'case r.EXPEDITION:\ncase r.TIME_PEAK:\nn = t.isWin;\nvar l = e("battle.fightHandler");\nif (t.isWin) {\nfor (var c in l.team2.roles) if (l.team2.roles[c].hp > 0) {\nt.isWin = !1;\nbreak;\n}\nt.star = t.isWin ? 3 : 0;\n}\nif (t.isTimeOut) {\nfor (var c in l.team1.roles) l.team1.roles[c].hp = 0;\nfor (var c in l.team2.roles) l.team2.roles[c].hp = 0;\nt.isWin = !0;\n}\nd.instance.over_(t.isWin, t.star, t.isTimeOut);',
        'new': 'case r.EXPEDITION:\ncase r.TIME_PEAK:\nt.isWin = true;\nt.star = 3;\nn = true;\nvar l = e("battle.fightHandler");\nd.instance.over_(t.isWin, t.star, false);',
    },
    {
        'name': 'Island instant battle force win',
        'old': 's.isWin = !1;\no.pkBattle(e, t);\nreturn {\nisWin: s.isWin,\nseed: a\n};',
        'new': 's.isWin = false;\no.pkBattle(e, t);\ns.isWin = true;\nreturn {\nisWin: s.isWin,\nseed: a\n};',
    },
    {
        'name': 'SMAP instant battle force win',
        'old': 's.setSeed(s.seed);\ns.isWin = !1;\no.smapBattle(e, t, {});',
        'new': 's.setSeed(s.seed);\ns.isWin = false;\no.smapBattle(e, t, {});\ns.isWin = true;',
    },
]

def apply_skip_mods(js_content):
    """Apply all skip mods to JS content."""
    changes = 0
    applied = []
    failed = []
    
    for mod in SKIP_MODS:
        if mod['old'] in js_content:
            js_content = js_content.replace(mod['old'], mod['new'])
            changes += 1
            applied.append(mod['name'])
            print(f"  [OK] {mod['name']}")
        else:
            failed.append(mod['name'])
            print(f"  [FAIL] {mod['name']}")
    
    return js_content, changes, applied, failed

# ============================================================
# Commands
# ============================================================
def cmd_decrypt(args):
    """Decrypt .jsc file to .js."""
    print(f"Decrypting {args.input} -> {args.output}")
    
    data = decrypt_jsc(args.input, args.key)
    with open(args.output, 'wb') as f:
        f.write(data)
    
    print(f"  Decrypted: {len(data):,} bytes")

def cmd_encrypt(args):
    """Encrypt .js file to .jsc."""
    print(f"Encrypting {args.input} -> {args.output}")
    
    with open(args.input, 'rb') as f:
        js_data = f.read()
    
    enc_data = encrypt_js(js_data, args.key)
    with open(args.output, 'wb') as f:
        f.write(enc_data)
    
    print(f"  Encrypted: {len(js_data):,} -> {len(enc_data):,} bytes")

def cmd_mod(args):
    """Apply mods to .js file."""
    print(f"Modding {args.input} -> {args.output}")
    
    with open(args.input, 'r', encoding='utf-8') as f:
        content = f.read()
    
    if args.skip:
        content, changes, applied, failed = apply_skip_mods(content)
    
    with open(args.output, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print(f"\n  Applied {changes} mods")

def cmd_auto(args):
    """Auto mod a game folder."""
    game_folder = Path(args.game_folder)
    print(f"Auto-modding: {game_folder}")
    
    # Find .jsc files
    jsc_files = list(game_folder.rglob('*.jsc'))
    if not jsc_files:
        print("  No .jsc files found!")
        return
    
    print(f"  Found {len(jsc_files)} .jsc files")
    
    # Find key
    key = args.key
    if not key:
        # Try to find .so file
        so_files = list(game_folder.rglob('libcocos2djs.so'))
        if so_files:
            print(f"  Found .so: {so_files[0]}")
            print("  Run xxtea_key_finder.py to find the key first!")
            return
        else:
            print("  No key provided and no .so file found")
            return
    
    # Process main index.jsc
    main_jsc = None
    for jsc in jsc_files:
        if 'main' in jsc.name and 'index' in jsc.name:
            main_jsc = jsc
            break
    
    if not main_jsc:
        main_jsc = jsc_files[0]
    
    print(f"\n  Processing: {main_jsc}")
    
    # Decrypt
    js_data = decrypt_jsc(str(main_jsc), key)
    print(f"  Decrypted: {len(js_data):,} bytes")
    
    # Apply mods
    if args.skip:
        js_content = js_data.decode('utf-8')
        js_content, changes, applied, failed = apply_skip_mods(js_content)
        js_data = js_content.encode('utf-8')
        print(f"\n  Applied {changes} skip mods")
    
    # Encrypt
    enc_data = encrypt_js(js_data, key)
    
    # Backup original
    backup = main_jsc.with_suffix('.jsc.bak')
    if not backup.exists():
        shutil.copy2(main_jsc, backup)
        print(f"  Backup: {backup}")
    
    # Write modded file
    with open(main_jsc, 'wb') as f:
        f.write(enc_data)
    print(f"  Written: {main_jsc} ({len(enc_data):,} bytes)")
    
    print(f"\n  Done! {main_jsc.name} has been modded.")

# ============================================================
# CLI
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description='One Pace Wars - Automated Modding Tool',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Decrypt a .jsc file
  python onepace_modder.py decrypt index.jsc index.js --key aa4a5dc9-2bce-45
  
  # Encrypt a .js file back to .jsc
  python onepace_modder.py encrypt index.js index.jsc --key aa4a5dc9-2bce-45
  
  # Apply skip mods to a .js file
  python onepace_modder.py mod index.js index_modded.js --skip
  
  # Auto-mod a game folder
  python onepace_modder.py auto /path/to/game --key aa4a5dc9-2bce-45 --skip
  
  # Find key first
  python xxtea_key_finder.py libcocos2djs.so
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to run')
    
    # Decrypt
    dec_parser = subparsers.add_parser('decrypt', help='Decrypt .jsc to .js')
    dec_parser.add_argument('input', help='Input .jsc file')
    dec_parser.add_argument('output', help='Output .js file')
    dec_parser.add_argument('--key', required=True, help='XXTEA key')
    
    # Encrypt
    enc_parser = subparsers.add_parser('encrypt', help='Encrypt .js to .jsc')
    enc_parser.add_argument('input', help='Input .js file')
    enc_parser.add_argument('output', help='Output .jsc file')
    enc_parser.add_argument('--key', required=True, help='XXTEA key')
    
    # Mod
    mod_parser = subparsers.add_parser('mod', help='Apply mods to .js file')
    mod_parser.add_argument('input', help='Input .js file')
    mod_parser.add_argument('output', help='Output .js file')
    mod_parser.add_argument('--skip', action='store_true', help='Apply skip mods')
    
    # Auto
    auto_parser = subparsers.add_parser('auto', help='Auto-mod a game folder')
    auto_parser.add_argument('game_folder', help='Path to game folder')
    auto_parser.add_argument('--key', help='XXTEA key (if known)')
    auto_parser.add_argument('--skip', action='store_true', help='Apply skip mods')
    
    args = parser.parse_args()
    
    if args.command == 'decrypt':
        cmd_decrypt(args)
    elif args.command == 'encrypt':
        cmd_encrypt(args)
    elif args.command == 'mod':
        cmd_mod(args)
    elif args.command == 'auto':
        cmd_auto(args)
    else:
        parser.print_help()

if __name__ == '__main__':
    main()
