"""Tests the updater with a pretend website on this PC (own key, folder and registry names; the real programs are not touched): python updater/test.py"""
import ctypes, hashlib, http.server, json, os, shutil, subprocess, sys, threading, time, winreg
import win32api, win32con, win32gui
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import build as B, release as R
W = os.path.join(B.ROOT, 'tests', 'work', 'updtest'); shutil.rmtree(W, ignore_errors=True); os.makedirs(W); PORT = 8199; APP = 'OFFICE 360 Update Test'; UN = 'Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\'; NAMES = ('OFFICE 360 UpTest', 'OFFICE 360 Typing UpTest'); REG = 'Software\\' + APP
HOME = os.path.expandvars('%LOCALAPPDATA%\\Programs\\' + APP); LOG = os.path.join(W, 'log.txt'); bad = 0
def check(what, got, want=True):
    global bad; ok = got == want; bad += not ok; print('PASS' if ok else 'FAIL', what, '' if ok else '| got %r, want %r' % (got, want), flush=True)
B.new_key(os.path.join(W, 'k', 'private.pem'), os.path.join(W, 'public.pem')); B.new_key(os.path.join(W, 'k2', 'private.pem'), os.path.join(W, 'public2.pem'))
EXE = B.build(os.path.join(W, 'b', 'OFFICE360Update.exe'), os.path.join(W, 'public.pem'), '-DO360_TEST=%d' % PORT)
open(os.path.join(W, 'fake.c'), 'w').write(r'''#define _WIN32_WINNT 0x0601
#include <windows.h>
#include <stdio.h>
int WINAPI WinMain(HINSTANCE a, HINSTANCE b, LPSTR c, int d) { FILE *f = _wfopen(LOGF, L"a"); fprintf(f, "%s %s\n", NAME, c); fclose(f);
  if (CODE == 3 && GetFileAttributesW(LOGF L".closed") == -1) return 3; if (CODE == 1) return 1; RegSetKeyValueW(HKEY_CURRENT_USER, KEY, L"DisplayVersion", REG_SZ, VER, 2 * sizeof VER / 2); return 0; }''')
def fake(name, prod, ver, code=0, pad=0):
    o = os.path.join(W, name); q = lambda s: 'L"' + s.replace('\\', '\\\\') + '"'
    subprocess.check_call([os.path.join(B.BIN, 'gcc.exe'), '-s', '-mwindows', '-w', '-DUNICODE', '-D_UNICODE', '-DLOGF=' + q(LOG), '-DNAME="%s"' % name, '-DCODE=%d' % code, '-DKEY=' + q(UN + NAMES[prod]), '-DVER=' + q(ver), '-o', o, os.path.join(W, 'fake.c'), os.path.join(W, 'b', 'u.res'), '-ladvapi32'], env=dict(os.environ, PATH=B.BIN + os.pathsep + os.environ['PATH']))
    with open(o, 'ab') as f: f.write(os.urandom(pad))
    return o
web = {}; asked = []; cut = {}; move = set(); told = []; answer = [200]
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        told.append((self.path, json.loads(self.rfile.read(int(self.headers['Content-Length']))))); self.send_response(answer[0]); self.end_headers()
    def do_GET(self):
        n = self.path.rsplit('/', 1)[1]; rng = self.headers.get('Range'); asked.append((n, rng)); b = web.get(n)
        if n in move: self.send_response(302); self.send_header('Location', '/update/other'); self.end_headers(); return
        if b is None: self.send_response(404); self.end_headers(); return
        at = int(rng[6:-1]) if rng else 0; self.send_response(206 if rng else 200); self.send_header('Content-Length', str(len(b) - at)); self.end_headers(); out = b[at:]
        if cut.get(n): cut[n] -= 1; self.wfile.write(out[:len(out) // 2]); self.wfile.flush(); self.connection.close(); return
        self.wfile.write(out)
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
def setv(p, v):
    if v is None:
        try: winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UN + NAMES[p])
        except OSError: pass
    else:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UN + NAMES[p]) as k: winreg.SetValueEx(k, 'DisplayVersion', 0, 1, v)
def getv(p):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UN + NAMES[p]) as k: return winreg.QueryValueEx(k, 'DisplayVersion')[0]
    except OSError: return None
def opt(n, v):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG) as k: winreg.SetValueEx(k, n, 0, 4, v)
def publish(*lines, key='k', spoil=False):
    web.clear(); cut.clear(); move.clear(); asked.clear(); open(LOG, 'w').close(); shutil.rmtree(os.path.join(HOME, 'files'), ignore_errors=True)
    if os.path.exists(LOG + '.closed'): os.remove(LOG + '.closed')
    t = ['O360UPDATE 1']
    for l in lines:
        if isinstance(l, str): t.append(l); continue
        head, f = l; b = open(f, 'rb').read(); n = os.path.basename(f); web[n] = b; t.append('%s %d %s %s' % (head, len(b), hashlib.sha256(b).hexdigest(), n))
    web['latest'] = R.sign('\n'.join(t) + '\n', os.path.join(W, key, 'private.pem')); 
    if spoil: b = bytearray(web['latest']); b[-3] ^= 1; web['latest'] = bytes(b)
def start(o='/now'): return subprocess.Popen([EXE, o])
def win(): return win32gui.FindWindow(APP, None)
def texts():
    h = win(); r = []
    if h:
        try: win32gui.EnumChildWindows(h, lambda c, _: r.append((c, win32gui.GetWindowText(c), win32gui.GetWindowLong(c, win32con.GWL_STYLE) & win32con.WS_VISIBLE)), None)
        except win32gui.error: pass
    return r
def title(): t = texts(); return t[1][1] if len(t) > 2 else ''
def body(): t = texts(); return t[2][1] if len(t) > 2 else ''
def until(want, s=25):
    e = time.time() + s
    while time.time() < e:
        if title() == want: return want
        time.sleep(.05)
    return title()
def click(name): [win32gui.PostMessage(c, win32con.BM_CLICK, 0, 0) for c, t, v in texts() if t == name and v]
def close(p):
    h = win(); h and win32gui.PostMessage(h, win32con.WM_CLOSE, 0, 0)
    try: p.wait(8)
    except subprocess.TimeoutExpired: p.kill(); return False
    return True
log = lambda: [l.split() for l in open(LOG).read().splitlines()]
READY, BAD, NONE, DONE = 'An update is ready', 'The update did not work', 'You have the newest version', 'The update is installed'
o2 = fake('OFFICE-360-Setup-10.0.10.exe', 0, '10.0.10', pad=3000000); pat = fake('OFFICE-360-Patch-a.exe', 0, '10.0.10', pad=20000); pbad = fake('OFFICE-360-Patch-b.exe', 0, '10.0.10', code=1); op = fake('OFFICE-360-Setup-open.exe', 0, '10.0.10', code=3); ty = fake('OFFICE-360-Typing-1.4.0.exe', 1, '1.4.0', pad=50000)
try:
    setv(0, '10.0.9'); setv(1, '1.4.0'); publish(('office 10.0.10', o2), ('typing 1.4.0', ty), 'news Faster.'); p = start(); check('full update is offered', until(READY), READY); check('names both versions and the news', all(x in body() for x in ('10.0.10', '10.0.9', 'Kesh Ultimate Suite', 'Faster.')) and 'Typing' not in body())
    check('nothing runs before the click', log(), []); click('Update now'); check('it is installed', until(DONE), DONE); check('with the right options', log(), [['OFFICE-360-Setup-10.0.10.exe', '/S', '/update', '/notyping']]); check('version afterwards', getv(0), '10.0.10'); check('closes', close(p)); check('download is removed', os.listdir(os.path.join(HOME, 'files')), [])
    p = start(); check('then nothing is left to do', until(NONE), NONE); close(p)
    setv(0, '10.0.9'); setv(1, '1.3.0'); publish(('office 10.0.10', o2), ('patch 10.0.9 10.0.10', pat), ('typing 1.4.0', ty)); p = start(); until(READY); click('Update now'); check('small update and typing tool', until(DONE), DONE); check('only the small file ran', [x[0] for x in log()], [os.path.basename(pat), os.path.basename(ty)]); check('the big file was never loaded', os.path.basename(o2) in [a for a, _ in asked], False); check('both versions', (getv(0), getv(1)), ('10.0.10', '1.4.0')); close(p)
    setv(0, '10.0.8'); publish(('office 10.0.10', o2), ('patch 10.0.9 10.0.10', pat)); p = start(); until(READY); click('Update now'); until(DONE); check('a small update for another version is not used', [x[0] for x in log()], [os.path.basename(o2)]); close(p)
    setv(0, '10.0.9'); publish(('office 10.0.10', o2), ('patch 10.0.9 10.0.10', pbad)); p = start(); until(READY); click('Update now'); check('small update fails: full setup', until(DONE), DONE); check('both ran', [x[0] for x in log()], [os.path.basename(pbad), os.path.basename(o2)]); close(p)
    setv(0, '10.0.9'); publish(('office 10.0.10', op)); p = start(); until(READY); click('Update now'); check('OFFICE 360 is open', until('OFFICE 360 is open'), 'OFFICE 360 is open'); open(LOG + '.closed', 'w').close(); click('Update now'); check('works after closing it', until(DONE), DONE); close(p)
    setv(0, '10.0.9'); publish(('office 10.0.10', o2), key='k2'); p = start(); check('signed with a wrong key: refused', until(BAD), BAD); check('nothing loaded', [a for a, _ in asked], ['latest']); close(p)
    publish(('office 10.0.10', o2), spoil=True); p = start(); check('one changed letter in the list: refused', until(BAD), BAD); close(p)
    publish(('office 10.0.10', o2)); n = os.path.basename(o2); web[n] = web[n][:-9] + b'x' * 9; p = start(); check('changed setup file: refused', until(BAD, 40), BAD); check('and never run', log(), []); close(p)
    publish(('office 10.0.10', o2)); web[n] += b'more'; p = start(); check('longer file: refused', until(BAD, 60), BAD); check('and never run ', log(), []); close(p)
    publish(('office 10.0.10', o2)); cut[n] = 2; p = start(); check('broken download goes on', until(READY, 40), READY); check('from where it stopped', [r for a, r in asked if a == n][1:] == ['bytes=%d-' % x for x in (len(web[n]) // 2, len(web[n]) // 2 + (len(web[n]) - len(web[n]) // 2) // 2)]); close(p)
    publish('office 10.0.10 5 ' + '0' * 64 + ' ..\\evil.exe'); p = start(); check('a path in the file name: refused', until(BAD), BAD); close(p)
    publish(('office 10.0.10', o2)); move.add('latest'); web['other'] = web['latest']; p = start(); check('does not follow to another address', until(BAD), BAD); close(p)
    setv(0, '10.0.11'); publish(('office 10.0.10', o2)); p = start(); check('never goes back to an older version', until(NONE), NONE); close(p)
    # quiet check
    opt('Last', 0); opt('Auto', 1); publish(('office 10.0.10', o2)); p = start('/check'); check('quiet: ends without a window', p.wait(15), 0); check('quiet: it asked', [a for a, _ in asked], ['latest'])
    asked.clear(); p = start('/check'); p.wait(15); check('quiet: not twice in 20 hours', asked, [])
    opt('Last', 0); opt('Auto', 0); p = start('/check'); p.wait(15); check('quiet: turned off', asked, [])
    opt('Auto', 1); setv(0, '10.0.9'); fg = win32gui.GetForegroundWindow(); p = start('/check'); check('quiet: update is shown', until(READY), READY); time.sleep(.3); check('quiet: does not take the keyboard', win32gui.GetForegroundWindow() == fg); check('quiet: shown', win32gui.IsWindowVisible(win()), 1); check('Later is there', 'Later' in [t for _, t, v in texts() if v]); check('nothing was installed', log(), [])
    r = win32gui.GetWindowRect(win()); win32gui.SetWindowPos(win(), win32con.HWND_TOPMOST, 0, 0, 0, 0, 19)
    try:
        from PIL import ImageGrab; time.sleep(.3); ImageGrab.grab(r, all_screens=True).save(os.path.join(W, 'ready.png'))
    except Exception as e: print('no picture', e)
    click('Look for updates automatically'); time.sleep(.3)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG) as k: check('the tick turns it off', winreg.QueryValueEx(k, 'Auto')[0], 0)
    close(p); opt('Last', 0); opt('Auto', 1); web.clear(); p = start('/check'); check('quiet: no internet, no window', p.wait(15), 0)
    # counting and the welcome window
    HELLO = APP + ' Welcome'; reg = lambda n: next((v for k, v in regs() if k == n), None)
    def regs():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG) as k: return [winreg.EnumValue(k, i)[:2] for i in range(winreg.QueryInfoKey(k)[1])]
        except OSError: return []
    def hw(s=8):
        e = time.time() + s
        while time.time() < e:
            h = win32gui.FindWindow(HELLO, None)
            if h and win32gui.IsWindowVisible(h): time.sleep(.2); return h
            time.sleep(.05)
        return 0
    item = lambda h, i: win32gui.GetDlgItem(h, i); setting = lambda h, i, t: win32gui.SendMessage(item(h, i), win32con.WM_SETTEXT, 0, t); note = lambda h: [t for t in (win32gui.GetWindowText(c) for c in kids(h)) if t.startswith(('Please', 'It could'))]
    def kids(h): r = []; win32gui.EnumChildWindows(h, lambda c, _: r.append(c), None); return r
    def wait(f, s=6):
        e = time.time() + s
        while time.time() < e and not f(): time.sleep(.05)
        return bool(f())
    check('nothing was counted before the welcome window', told, []); check('and no number was made', reg('Id'), None)
    setv(0, '10.0.10'); setv(1, '1.4.0'); fg = win32gui.GetForegroundWindow(); p = subprocess.Popen([EXE, '/hello']); h = hw(); check('welcome window opens', h != 0); check('does not take the keyboard', win32gui.GetForegroundWindow() == fg); check('still nothing sent', told, [])
    check('email about versions is not ticked', win32gui.SendMessage(item(h, 7), 0xF0, 0, 0), 0); win32gui.SetWindowPos(h, win32con.HWND_TOPMOST, 0, 0, 0, 0, 19)
    try: from PIL import ImageGrab; time.sleep(.4); ctypes.windll.shcore.SetProcessDpiAwareness(2); ImageGrab.grab(win32gui.GetWindowRect(h), all_screens=True).save(os.path.join(W, 'hello.png'))
    except Exception as e: print('no picture', e)
    push = lambda h, i: win32gui.PostMessage(item(h, i), win32con.BM_CLICK, 0, 0)
    push(h, 1); check('empty form: asks for the name', wait(lambda: note(h) and 'name' in note(h)[0])); setting(h, 5, 'Nimal "N" \u0dc3\u0dd2'); setting(h, 6, 'nimal(at)example'); push(h, 1); check('wrong email', wait(lambda: note(h) and 'email' in note(h)[0])); check('nothing sent yet', told, [])
    setting(h, 6, ' nimal@example.com '); answer[0] = 500; push(h, 1); check('website is down: says so', wait(lambda: note(h) and 'could not' in note(h)[0])); told.clear(); answer[0] = 200; push(h, 7); push(h, 1); check('closes after sending', p.wait(8), 0)
    d = told[0][1]; check('sent once, to the right place', [x[0] for x in told], ['/api/install.php']); check('what was sent', {k: v for k, v in d.items() if k not in ('id', 'windows')}, {'updater': '1.1.0', 'office': '10.0.10', 'typing': '1.4.0', 'name': 'Nimal "N" \u0dc3\u0dd2', 'email': 'nimal@example.com', 'news': 1}); check('a random number', len(d['id']) == 32 and int(d['id'], 16) > 0); check('Windows', d['windows'].startswith('10.0.')); n1 = d['id']
    told.clear(); p = subprocess.Popen([EXE, '/hello']); check('the welcome window comes only once', p.wait(5), 0); publish(('office 10.0.10', o2)); opt('Last', 0); p = start('/check'); p.wait(15); check('not counted twice in 20 hours', told, [])
    opt('Last', 0); opt('Counted', 0); p = start('/check'); p.wait(15); check('counted on the next day, same number, no name', [(x['id'] == n1, 'name' in x) for _, x in told], [(True, False)])
    told.clear(); opt('Counted', 0); answer[0] = 500; p = start(); check('counting fails: updates still work', until(NONE), NONE); answer[0] = 200; told.clear(); click('Count this PC (no personal details)'); check('tick away: the website is told to forget', wait(lambda: told) and told[0][1], {'id': n1, 'forget': 1}); check('number is gone', wait(lambda: reg('Id') is None)); check('stays off', reg('Count'), 0); close(p)
    told.clear(); opt('Last', 0); opt('Counted', 0); p = start('/check'); p.wait(15); check('off: nothing is sent', told, [])
    winreg.DeleteValue(winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG, 0, winreg.KEY_WRITE), 'Told'); opt('Count', 1); p = subprocess.Popen([EXE, '/hello']); h = hw(); push(h, 2); check('Skip closes', p.wait(8), 0); check('Skip: counted, without a name', [('name' in x, x['id'] != n1) for _, x in told], [(False, True)])
    told.clear(); winreg.DeleteValue(winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG, 0, winreg.KEY_WRITE), 'Told'); p = subprocess.Popen([EXE, '/hello']); h = hw(); push(h, 4); time.sleep(.2); push(h, 2); p.wait(8); check('Skip without the count: nothing is sent', told, []); setv(0, None); setv(1, None)
    # installing itself
    setv(0, '10.0.9'); check('install', subprocess.call([EXE, '/install']), 0); t = os.path.join(HOME, 'OFFICE360Update.exe'); check('copied', os.path.exists(t) and open(t, 'rb').read() == open(EXE, 'rb').read())
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Software\\Microsoft\\Windows\\CurrentVersion\\Run') as k: check('starts with Windows', winreg.QueryValueEx(k, APP)[0], '"%s" /check' % t)
    publish(('office 10.0.10', o2)); p = subprocess.Popen([t, '/now']); until(READY); check('can be renewed while it runs', subprocess.call([EXE, '/install']), 0); close(p)
    subprocess.call([t, '/tidy']); check('stays while a product is there', os.path.exists(t)); setv(0, None); setv(1, None); subprocess.call([t, '/tidy']); time.sleep(4); check('goes with the last product', os.path.exists(HOME), False)
finally:
    setv(0, None); setv(1, None); srv.shutdown()
print('ALL PASS' if not bad else '%d FAILED' % bad); sys.exit(bad > 0)
