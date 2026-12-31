"""Makes what the updater reads: dist/update/ with "latest" (signed) and, when possible, a small update with only the changed files.
python updater/release.py "What is new, in one line"      after python installer/make_setup.py. Raise $Version in installer/setup.ps1 and VERSION in typing/typing.c first.
Then upload dist/update/* to /update/ on the website; "latest" always LAST (see "Publishing an update" in README.md)."""
import gzip, hashlib, json, os, re, shutil, sys
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import padding
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); DIST = os.path.join(ROOT, 'dist'); OUT = os.path.join(DIST, 'update'); LISTS = os.path.join(HERE, 'releases')
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
def sign(text, key):
    t = text.encode('utf-8'); s = ser.load_pem_private_key(open(key, 'rb').read(), None).sign(t, padding.PKCS1v15(), hashes.SHA256()); assert len(s) == 384; return s + t
def small(old, now, frm, to, out):                                          # a setup with only the new and changed files
    sys.path.insert(0, os.path.join(ROOT, 'installer')); import make_setup as M; import tempfile
    new = [f for f in now if old.get(f) != now[f]]; gone = [f for f in old if f not in now]
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'patch.txt'); open(p, 'w', encoding='utf-8-sig').write('\n'.join([frm, *gone]) + '\n')
        M.build([(os.path.join(M.HERE, 'setup.ps1'), 'setup.ps1'), (p, 'patch.txt')] + [(os.path.join(M.APP, f), 'app\\' + f) for f in new], out, False)
    return len(new), len(gone)
if __name__ == '__main__':
    import build as B
    news = ' '.join(sys.argv[1:]).strip(); assert 0 < len(news) <= 300 and '\n' not in news, 'say what is new, at most 300 letters'
    office = re.search(r"^\$Version = '([\d.]+)'", open(os.path.join(ROOT, 'installer', 'setup.ps1'), encoding='utf-8').read(), re.M)[1]; typing = re.search(r'#define VERSION L"([\d.]+)"', open(os.path.join(ROOT, 'typing', 'typing.c'), encoding='utf-8').read())[1]
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT); os.makedirs(LISTS, exist_ok=True); APP = os.path.join(ROOT, 'app'); lines = ['O360UPDATE 1']
    now = {os.path.relpath(os.path.join(d, f), APP): sha(os.path.join(d, f)) for d, _, fs in os.walk(APP) for f in fs}; mine = os.path.join(LISTS, office + '.json.gz')
    if os.path.exists(mine) and json.loads(gzip.open(mine).read()) != now: raise SystemExit('Version %s was released with other files. Raise $Version in installer/setup.ps1 and run make_setup.py again.' % office)
    def add(kind, src, name):
        shutil.copyfile(src, os.path.join(OUT, name)); lines.append('%s %d %s %s' % (kind, os.path.getsize(src), sha(src), name)); print(lines[-1])
    add('office ' + office, os.path.join(DIST, 'OFFICE-360-Setup.exe'), 'OFFICE-360-Setup-%s.exe' % office)
    olds = sorted((f[:-8] for f in os.listdir(LISTS) if f.endswith('.json.gz') and f[:-8] != office), key=lambda v: [int(x) for x in v.split('.')])[-3:]
    for v in olds:
        t = os.path.join(OUT, 'OFFICE-360-Patch-%s-%s.exe' % (v, office)); n = small(json.loads(gzip.open(os.path.join(LISTS, v + '.json.gz')).read()), now, v, office, t)
        if os.path.getsize(t) > 0.7 * os.path.getsize(os.path.join(DIST, 'OFFICE-360-Setup.exe')): os.remove(t); continue
        lines.append('patch %s %s %d %s %s' % (v, office, os.path.getsize(t), sha(t), os.path.basename(t))); print(lines[-1], n)
    add('typing ' + typing, os.path.join(DIST, 'OFFICE-360-Typing-Setup.exe'), 'OFFICE-360-Typing-%s.exe' % typing); lines.append('news ' + news)
    open(os.path.join(OUT, 'latest'), 'wb').write(sign('\n'.join(lines) + '\n', B.SECRET))
    if not os.path.exists(mine): gzip.open(mine, 'wb').write(json.dumps(now, sort_keys=True).encode())
    print('RELEASE OK', office, typing)
