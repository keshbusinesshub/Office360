"""Makes dist/OFFICE-360-Setup.exe from app/, setup.ps1 and dist/OFFICE-360-Typing-Setup.exe
(python typing/build.py makes that one). Run it after every brand/build.py.
Needs downloads/w64devkit (see typing/ in README.md) and makecab.exe of Windows. The first time takes about 6 minutes; packed
parts are kept in downloads/setup-cache, so after that only the parts that changed are packed again."""
import concurrent.futures as cf, hashlib, os, shutil, struct, subprocess, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); APP = os.environ.get('O360_APP', os.path.join(ROOT, 'app')); BIN = os.path.join(ROOT, 'downloads', 'w64devkit', 'w64devkit', 'bin'); OUT = os.environ.get('O360_OUT', os.path.join(ROOT, 'dist', 'OFFICE-360-Setup.exe')); TYPING = os.path.join(ROOT, 'dist', 'OFFICE-360-Typing-Setup.exe'); CACHE = os.path.join(ROOT, 'downloads', 'setup-cache')

def files():
    out = [(os.path.join(HERE, 'setup.ps1'), 'setup.ps1'), (TYPING, 'typing-setup.exe')]
    for d, _, names in os.walk(APP):
        for n in names: p = os.path.join(d, n); out.append((p, 'app\\' + os.path.relpath(p, APP)))
    return out

def groups(items, limit=50 << 20):
    """packs of about 50 MB: they are made and unpacked at the same time. Files of one kind together pack smaller."""
    alone = [[i] for i in items if i[1] == 'typing-setup.exe' or os.path.getsize(i[0]) > limit * 6 // 10]; items = [i for i in items if [i] not in alone]      # one large file: packed again only when it changed itself
    items = sorted(items, key=lambda i: (os.path.splitext(i[1])[1].lower(), i[1])); packs = [[]]; size = 0
    for i in items:
        s = os.path.getsize(i[0])
        if packs[-1] and size + s > limit: packs.append([]); size = 0
        packs[-1].append(i); size += s
    return alone + packs

def cab(n, pack, tmp):
    h = hashlib.sha256(b'lzx21')
    for p, name in pack: h.update(name.encode() + b'\0' + hashlib.sha256(open(p, 'rb').read()).digest())
    kept = os.path.join(CACHE, h.hexdigest()[:32] + '.cab')
    if os.path.exists(kept): return kept
    ddf = os.path.join(tmp, '%d.ddf' % n); q = lambda s: '"%s"' % s
    with open(ddf, 'w', encoding='mbcs') as f:
        f.write('.OPTION EXPLICIT\n.Set CabinetNameTemplate=%d.cab\n.Set DiskDirectoryTemplate=%s\n.Set MaxDiskSize=0\n.Set MaxDiskFileCount=0\n.Set FolderFileCountThreshold=0\n.Set FolderSizeThreshold=0\n.Set CabinetFileCountThreshold=0\n.Set Cabinet=on\n.Set Compress=on\n.Set CompressionType=LZX\n.Set CompressionMemory=21\n.Set RptFileName=nul\n.Set InfFileName=nul\n' % (n, q(tmp)))
        for p, name in pack: f.write(q(p) + ' ' + q(name) + '\n')
    r = subprocess.run(['makecab', '/V0', '/F', ddf], cwd=tmp, capture_output=True)
    if r.returncode: raise RuntimeError((r.stdout + r.stderr).decode('mbcs')[-800:])
    shutil.move(os.path.join(tmp, '%d.cab' % n), kept + '.part'); os.replace(kept + '.part', kept); return kept

def build(items, out, tidy):
    have = {n for _, n in items}
    for must in ('setup.ps1',) if 'patch.txt' in have else ('app\\NOTICE.txt', 'app\\LICENSE.txt', 'app\\DesktopEditors.exe', 'app\\editors.exe', 'app\\updater\\OFFICE360Update.exe', 'typing-setup.exe'): assert must in have, must
    raw = sum(os.path.getsize(p) for p, _ in items); packs = groups(items); assert len(packs) <= 32
    with tempfile.TemporaryDirectory(prefix='o360setup') as tmp:
        env = dict(os.environ, PATH=BIN + os.pathsep + os.environ['PATH']); stub = os.path.join(tmp, 'stub.exe')
        subprocess.check_call([os.path.join(BIN, 'windres.exe'), '-O', 'coff', 'setup.rc', os.path.join(tmp, 's.res')], cwd=HERE, env=env)
        subprocess.check_call([os.path.join(BIN, 'gcc.exe'), '-O2', '-s', '-static', '-mwindows', '-w', '-DUNICODE', '-D_UNICODE', '-o', stub, 'setup.c', os.path.join(tmp, 's.res'), '-lsetupapi', '-lcomctl32', '-lole32', '-lshlwapi', '-lshell32', '-lgdi32'], cwd=HERE, env=env)
        with cf.ThreadPoolExecutor(max(2, (os.cpu_count() or 4) * 2 // 3)) as ex:
            os.makedirs(CACHE, exist_ok=True); order = sorted(range(len(packs)), key=lambda i: -sum(os.path.getsize(p) for p, _ in packs[i])); jobs = {i: ex.submit(cab, i, packs[i], tmp) for i in order}      # the largest first
            cabs = [jobs[i].result() for i in range(len(packs))]
        with open(out + '.part', 'wb') as o:
            b = open(stub, 'rb').read(); o.write(b); sizes = []; prog = hashlib.sha256(b).digest(); sums = b''
            for c in cabs: b = open(c, 'rb').read(); o.write(b); sizes.append(len(b)); sums += hashlib.sha256(b).digest()
            foot = struct.pack('<8sII32I', b'O360PAK2', len(cabs), raw // 1024, *(sizes + [0] * (32 - len(sizes)))) + sums.ljust(1024, b'\0') + prog; o.write(foot + hashlib.sha256(foot).digest())      # setup.c checks all of these
        os.replace(out + '.part', out)
        for f in os.listdir(CACHE):                                        # parts of older versions
            if tidy and f.endswith(('.cab', '.part')) and os.path.join(CACHE, f) not in cabs: os.remove(os.path.join(CACHE, f))
    return packs, raw

if __name__ == '__main__':
    t = time.time(); items = files(); packs, raw = build(items, OUT, True)
    h = hashlib.sha256(open(OUT, 'rb').read()).hexdigest()
    print('%s\n%d files, %d packs, %.0f MB -> %d bytes, %.0f s\nSHA-256 %s' % (OUT, len(items), len(packs), raw / 1e6, os.path.getsize(OUT), time.time() - t, h))
