"""Builds updater/build/OFFICE360Update.exe (needs downloads/w64devkit). Raise the version in update.rc when update.c changes.
python updater/build.py key   makes the secret key ONCE, outside this project: %USERPROFILE%\\OFFICE360-update-key\\private.pem.
Whoever has that file can send updates to every PC, and without it nobody can. Keep a copy on a USB stick; never put it on GitHub or the website."""
import os, subprocess, sys
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import rsa
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); BIN = os.path.join(ROOT, 'downloads', 'w64devkit', 'w64devkit', 'bin')
SECRET = os.path.join(os.path.expanduser('~'), 'OFFICE360-update-key', 'private.pem'); PUBLIC = os.path.join(HERE, 'public.pem')
def new_key(secret, public):
    if os.path.exists(secret) or os.path.exists(public): raise SystemExit('There is a key already: ' + secret)
    d = os.path.dirname(secret); os.makedirs(d, exist_ok=True); k = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    sid = subprocess.check_output([r'C:\Windows\System32\whoami.exe', '/user', '/fo', 'csv', '/nh'], text=True).strip().split(',')[-1].strip('"')
    subprocess.check_call(['icacls', d, '/inheritance:r', '/grant:r', '*' + sid + ':(OI)(CI)F'], stdout=subprocess.DEVNULL)          # only this Windows user
    with open(secret, 'xb') as f: f.write(k.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()))
    with open(public, 'xb') as f: f.write(k.public_key().public_bytes(ser.Encoding.PEM, ser.PublicFormat.SubjectPublicKeyInfo))
def build(out, public=PUBLIC, *options):
    n = ser.load_pem_public_key(open(public, 'rb').read()).public_numbers(); b = os.path.dirname(out); os.makedirs(b, exist_ok=True)
    blob = b'RSA1' + b''.join(x.to_bytes(4, 'little') for x in (3072, 3, 384, 0, 0)) + n.e.to_bytes(3, 'big') + n.n.to_bytes(384, 'big')
    open(os.path.join(b, 'key.h'), 'w').write('static const BYTE KEY[] = {%s};\n' % ','.join(map(str, blob))); env = dict(os.environ, PATH=BIN + os.pathsep + os.environ['PATH'])
    subprocess.check_call([os.path.join(BIN, 'windres.exe'), '-O', 'coff', 'update.rc', os.path.join(b, 'u.res')], cwd=HERE, env=env)
    subprocess.check_call([os.path.join(BIN, 'gcc.exe'), '-O2', '-s', '-static', '-mwindows', '-w', '-DUNICODE', '-D_UNICODE', *options, '-I', b, '-o', out, 'update.c', os.path.join(b, 'u.res'), '-lwinhttp', '-lbcrypt', '-lversion', '-lcomctl32', '-lole32', '-lshlwapi', '-lshell32', '-lgdi32', '-ladvapi32'], cwd=HERE, env=env)
    return out
if __name__ == '__main__':
    if sys.argv[1:] == ['key']: new_key(SECRET, PUBLIC); print('Key made:', SECRET)
    print(build(os.path.join(HERE, 'build', 'OFFICE360Update.exe')))
