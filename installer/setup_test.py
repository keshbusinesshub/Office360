"""Tests dist/OFFICE-360-Setup.exe without touching the OFFICE 360 on this PC: python installer/setup_test.py <empty folder> [good|bad]
Unpacks with /files, compares every file with app/, looks for leftovers, and tries a damaged and a cut-off setup file.
The typing tool is installed, compared and removed again; if this PC already has it, that part is skipped."""
import concurrent.futures as cf, ctypes, glob, hashlib, os, shutil, subprocess, sys, tempfile, time
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); EXE = os.path.abspath(os.environ.get('O360_OUT', os.path.join(ROOT, 'dist', 'OFFICE-360-Setup.exe'))); APP = os.path.abspath(os.environ.get('O360_APP', os.path.join(ROOT, 'app'))); work = os.path.abspath(sys.argv[1]); os.makedirs(work, exist_ok=True)
def say(what, ok, more=''): print('PASS' if ok else 'FAIL', what, more, flush=True)
def tree(d): return sorted(os.path.relpath(os.path.join(a, n), d) for a, _, f in os.walk(d) for n in f)
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.digest()
def change(p):                                                               # a virus scanner can hold the file for a moment after a run
    for i in range(40):
        try: return open(p, 'r+b')
        except PermissionError: time.sleep(.5)
    return open(p, 'r+b')
def left(): return glob.glob(os.path.join(tempfile.gettempdir(), 'OFFICE360-Setup-*'))
TYPING = os.path.join(ROOT, 'dist', 'OFFICE-360-Typing-Setup.exe'); TOOL = os.path.expandvars(r'%LOCALAPPDATA%\Programs\OFFICE 360 Typing\OFFICE360Typing.exe'); had = os.path.exists(TOOL)
def running(): return ctypes.windll.user32.FindWindowW('O360TypingMain', None) != 0
def run(exe, to, *more): t = time.time(); r = subprocess.run([exe, '/S', '/files', to, *more], timeout=100).returncode; return r, time.time() - t
old = set(left()); part = sys.argv[2] if len(sys.argv) > 2 else 'all'                       # good | bad | all
if part != 'bad':
    old = set(left()); to = os.path.join(work, 'installed'); r, s = run(EXE, to, *([] if had else ['/typing'])); say('unpacks and installs', r == 0, '%.0f s' % s)
    a, b = tree(APP), [f for f in tree(to) if f not in ('office360.installed', 'setup.ps1')]; say('the same files', a == b, '%d and %d' % (len(a), len(b)))
    with cf.ThreadPoolExecutor(8) as ex: diff = [f for f, x, y in zip(a, ex.map(lambda f: sha(os.path.join(APP, f)), a), ex.map(lambda f: sha(os.path.join(to, f)) if os.path.exists(os.path.join(to, f)) else 0, a)) if x != y]
    say('every file is the same inside', not diff, diff[:5]); say('no temporary files left', set(left()) == old, set(left()) - old)
    if had: print('SKIP typing tool: already on this PC, not touched')
    else:
        say('typing tool installed, the same file', os.path.exists(TOOL) and sha(TOOL) == sha(TYPING)); time.sleep(1); say('typing tool runs', running())
        if os.path.exists(TOOL): subprocess.run([TOOL, '/uninstall', '/S'], timeout=30); time.sleep(5); say('typing tool removed again', not os.path.exists(TOOL) and not running())
if part == 'good': sys.exit()
bad = os.path.join(work, 'bad.exe'); size = os.path.getsize(EXE)
with open(EXE, 'rb') as f, open(bad, 'wb') as o: shutil.copyfileobj(f, o, 1 << 20)
size32 = 8 + 8 + 32 * 4 + 32 * 32 + 64                                                      # the list of sums at the end of the file
for what, at in (('program', 40000), ('first part', 700000), ('at one quarter', size // 4), ('in the middle', size // 2), ('at three quarters', size * 3 // 4), ('last part', size - size32 - 5000), ('list of sums', size - size32 + 200)):
    with change(bad) as f: f.seek(at); x = f.read(1); f.seek(at); f.write(bytes([x[0] ^ 1]))           # a single wrong bit
    to = os.path.join(work, 'x1'); r, s = run(bad, to, *([] if had else ['/typing'])); say('one wrong bit is refused:', r == 1 and not os.path.exists(to) and os.path.exists(TOOL) == had, '%s, code %d, %.0f s' % (what, r, s))
    with change(bad) as f: f.seek(at); f.write(x)
with change(bad) as f: f.truncate(size * 2 // 3)
r, s = run(bad, os.path.join(work, 'x2')); say('a half download is refused', r == 1 and not os.path.exists(os.path.join(work, 'x2')), 'code %d' % r)
say('still no temporary files left', set(left()) == old); os.remove(bad)
