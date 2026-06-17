# Mod + Repack script for One Pace Wars (Cocos Creator 2.x)
# Usage: python mod_and_repack.py

import os, gzip, shutil, subzipfile, tempfile, json

# === CONFIG ===
KEY = 'aa4a5dc9-2bce-45'
DECRYPTED_DIR = r'D:\PROJECT-GHE\decrypted'
ORIGINAL_APK = r'D:\PROJECT-GHE\base.apk'
MODDED_APK = r'D:\PROJECT-GHE\OnePaceWars_MODDED.apk'
WORK_DIR = r'D:\PROJECT-GHE\mod_work'
DAMAGE_MULTIPLIER = 1000  # Change this value as needed

# === STEP 1: Apply damage mod ===
def apply_damage_mod():
    main_js = os.path.join(DECRYPTED_DIR, 'assets', 'main', 'index.js')
    with open(main_js, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Find and replace the calDamage return area
    old = 'e.initSkillId == s.kindId && t.immuneInitDmg && (g = 0);\nreturn {'
    new = f'e.initSkillId == s.kindId && t.immuneInitDmg && (g = 0);\ne.teamId == 1 && t.teamId != 1 && (g *= {DAMAGE_MULTIPLIER});\nreturn {{'
    
    if old in content:
        content = content.replace(old, new)
        with open(main_js, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f'[OK] Damage mod applied (x{DAMAGE_MULTIPLIER} vs enemies)')
    else:
        print('[!] Pattern not found - was the mod already applied?')
        return False
    return True

# === STEP 2: Re-encrypt all .js files back to .jsc ===
def xxtea_encrypt(data, key):
    from test_xxtea2 import xxtea_encrypt
    return xxtea_encrypt(data, key.encode())

def reencrypt_all():
    import sys
    sys.path.insert(0, r'D:\PROJECT-GHE')
    
    count = 0
    for root, dirs, files in os.walk(DECRYPTED_DIR):
        for fname in files:
            if fname.endswith('.js'):
                src = os.path.join(root, fname)
                rel = os.path.relpath(src, DECRYPTED_DIR)
                
                # Read JS source
                with open(src, 'rb') as f:
                    js_data = f.read()
                
                # Gzip compress
                gz_data = gzip.compress(js_data)
                
                # XXTEA encrypt
                enc_data = xxtea_encrypt(gz_data, KEY)
                
                # Write .jsc in work dir mirroring original structure
                # .jsc replaces .js extension
                jsc_rel = rel.replace('.js', '.jsc')
                # Map from decrypted structure back to APK structure
                # decrypted/assets/main/index.js -> assets/main/index.jsc
                out_path = os.path.join(WORK_DIR, 'assets', jsc_rel)
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                
                with open(out_path, 'wb') as f:
                    f.write(enc_data)
                count += 1
                print(f'  Encrypted: {jsc_rel} ({len(js_data)} -> {len(enc_data)} bytes)')
    
    print(f'[OK] Re-encrypted {count} files')
    return count > 0

# === STEP 3: Build modded APK ===
def build_apk():
    if not os.path.exists(ORIGINAL_APK):
        print(f'[!] Original APK not found at {ORIGINAL_APK}')
        print(f'    Please copy your original APK to that path')
        return False
    
    # We need to:
    # 1. Extract original APK
    # 2. Replace .jsc files with our modded versions
    # 3. Re-zip and sign
    
    extract_dir = os.path.join(WORK_DIR, 'apk_extracted')
    if os.path.exists(extract_dir):
        shutil.rmtree(extract_dir)
    
    print('[.] Extracting original APK...')
    with zipfile.ZipFile(ORIGINAL_APK, 'r') as z:
        z.extractall(extract_dir)
    
    # Replace all .jsc files in the extracted APK with our modded versions
    print('[.] Replacing .jsc files...')
    replaced = 0
    for root, dirs, files in os.walk(os.path.join(WORK_DIR, 'assets')):
        for fname in files:
            if fname.endswith('.jsc'):
                src = os.path.join(root, fname)
                # Get relative path from WORK_DIR/assets
                rel = os.path.relpath(src, os.path.join(WORK_DIR, 'assets'))
                dst = os.path.join(extract_dir, 'assets', rel)
                if os.path.exists(dst):
                    shutil.copy2(src, dst)
                    replaced += 1
                else:
                    print(f'  [!] Warning: {rel} not found in APK')
    
    print(f'  Replaced {replaced} files')
    
    # Create modded APK
    print('[.] Creating modded APK...')
    if os.path.exists(MODDED_APK):
        os.remove(MODDED_APK)
    
    with zipfile.ZipFile(MODDED_APK, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(extract_dir):
            for fname in files:
                file_path = os.path.join(root, fname)
                arcname = os.path.relpath(file_path, extract_dir)
                z.write(file_path, arcname)
    
    # Note: APK needs to be signed before install
    print(f'[OK] Modded APK created: {MODDED_APK}')
    print('[!] IMPORTANT: You need to sign the APK before installing!')
    print('    Use:  jarsigner -keystore your.keystore ' + MODDED_APK + ' alias')
    print('    Or use:  uber-apk-signer --apks ' + MODDED_APK)
    
    return True

# === MAIN ===
if __name__ == '__main__':
    os.makedirs(WORK_DIR, exist_ok=True)
    
    print('=== One Pace Wars - Damage Mod ===')
    print(f'Using key: {KEY}')
    print(f'Damage multiplier: x{DAMAGE_MULTIPLIER}')
    print()
    
    if not apply_damage_mod():
        print()
        choice = input('Mod already applied. Re-encrypt anyway? (y/n): ')
        if choice.lower() != 'y':
            print('Aborted')
            exit()
    
    print()
    print('Re-encrypting...')
    reencrypt_all()
    
    print()
    choice = input('Build modded APK? (y/n): ')
    if choice.lower() == 'y':
        build_apk()
    
    print()
    print('Done!')
