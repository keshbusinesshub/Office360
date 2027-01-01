"""Close to the tray and open again: the portable test copy, only window messages, no keyboard or mouse. python typing/bar_test.py [exe]"""
import ctypes, os, shutil, subprocess, sys, time, winreg
from ctypes import wintypes as W
import win32gui as g, win32process
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ctypes.windll.shcore.SetProcessDpiAwareness(2); u = ctypes.windll.user32
EXE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'build', 'new.exe'); run = os.path.join(HERE, 'build', 'run'); os.makedirs(run, exist_ok=True); exe = os.path.join(run, 'typing.exe'); shutil.copy(EXE, exe)
KEY = r'Software\OFFICE 360\Typing Portable'; bad = 0
def reset():
    try: winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY)
    except OSError: pass
def reg(n):
    try: return winreg.QueryValueEx(winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY), n)[0]
    except OSError: return None
def ok(t, c):
    global bad; bad += not c; print('ok  ' if c else 'FAIL', t)
main = lambda: g.FindWindow('O360TypingPortableMain', None); bar = lambda: g.FindWindow('O360TypingPortableBar', None); shown = lambda: bool(g.IsWindowVisible(bar()))
def start(*a): p = subprocess.Popen([exe, '/portable', *a]); time.sleep(1.5); return p
def post(h, m, w, l, t=.5): g.PostMessage(h, m, w, l); time.sleep(t)
class GTI(ctypes.Structure): _fields_ = [('s', W.DWORD), ('f', W.DWORD), ('act', W.HWND), ('foc', W.HWND), ('cap', W.HWND), ('menu', W.HWND), ('mv', W.HWND), ('car', W.HWND), ('r', W.RECT)]
def captured(): t = GTI(ctypes.sizeof(GTI)); u.GetGUIThreadInfo(win32process.GetWindowThreadProcessId(bar())[0], ctypes.byref(t)); return t.cap
TRAY = 0x8004
class NID(ctypes.Structure): _fields_ = [('s', W.DWORD), ('h', W.HWND), ('id', W.UINT), ('guid', ctypes.c_byte * 16)]
def icon(): n = NID(ctypes.sizeof(NID), main(), 1); r = W.RECT(); return ctypes.windll.shell32.Shell_NotifyIconGetRect(ctypes.byref(n), ctypes.byref(r)) == 0
def pic(n):                                                                # from the window itself: the note from Windows can lie over it
    import win32ui; l, t, x, y = g.GetWindowRect(bar()); w, h = x - l, y - t; s = g.GetDC(0); a = win32ui.CreateDCFromHandle(s); d = a.CreateCompatibleDC(); b = win32ui.CreateBitmap(); b.CreateCompatibleBitmap(a, w, h); d.SelectObject(b)
    u.PrintWindow(bar(), d.GetSafeHdc(), 0); i = Image.frombuffer('RGB', (w, h), b.GetBitmapBits(True), 'raw', 'BGRX', 0, 1); d.DeleteDC(); g.DeleteObject(b.GetHandle()); g.ReleaseDC(0, s); i.resize((i.width * 3, i.height * 3)).save(os.path.join(run, n)); return i
def on(i): w, h = i.size; return [all(c > 200 if k == 2 else c < 120 for k, c in enumerate(i.getpixel((w * (2 * b + 1) // 6 - w // 8, h * 3 // 4)))) for b in range(3)]      # which of the three buttons is blue
def at(dx, dy): r = g.GetClientRect(bar()); return (r[2] - dx if dx < 100 else 1000 - dx) | dy << 16
def click(dx, dy=8): post(bar(), 0x201, 1, at(dx, dy), .1); post(bar(), 0x202, 0, at(dx, dy))
def menu(m, h, w=0, l=0):
    g.PostMessage(h, m, w, l); k = hm = 0; out = []; pid = win32process.GetWindowThreadProcessId(main())[1]
    for _ in range(30):
        time.sleep(.1); k = g.FindWindow('#32768', None)
        if k and win32process.GetWindowThreadProcessId(k)[1] == pid: hm = u.SendMessageW(k, 0x1E1, 0, 0)
        if hm: break
    for i in range(u.GetMenuItemCount(hm) if hm else 0): b = ctypes.create_unicode_buffer(99); u.GetMenuStringW(hm, i, b, 99, 0x400); out.append(b.value)
    g.SendMessage(main(), 0x1F, 0, 0); time.sleep(.4); return [x for x in out if x]
reset(); p = start()
try:
    ok('bar open, icon in the tray', shown() and icon()); 
    ok('English at first', on(pic('1.png')) == [True, False, False]); w = g.GetClientRect(bar())[2]; post(bar(), 0x201, 1, w // 2 | 50 << 16); ok('Sinhala is on', on(pic('2.png')) == [False, True, False])
    post(bar(), 0x200, 0, at(8, 8), .15); pic('3.png')
    post(bar(), 0x201, 1, at(8, 8), .1); post(bar(), 0x202, 0, 30 | 50 << 16); ok('pressed on the X, let go elsewhere: stays open', shown())
    click(8); ok('X closes the bar', not shown()); ok('program still runs, icon still there', p.poll() is None and icon()); ok('closed is remembered', reg('Bar') == 0)
    post(main(), TRAY, 1, 0x202); ok('click on the icon opens it', shown()); ok('keyboard is back to English', on(pic('4.png')) == [True, False, False])
    click(8); ok('closed again', not shown()); q = start('/start'); ok('second start with Windows: stays closed', not shown() and q.poll() is not None)
    q = start(); ok('second start from the desktop icon: opens', shown() and q.poll() is not None)
    a = menu(0x205, bar()); ok('menu on the bar: Close the bar, no Exit ' + repr(a[-1:]), a[-1:] == ['Close the bar'] and 'Exit' not in a)
    click(8); b = menu(TRAY, main(), 1, 0x205); ok('menu on the icon: ' + repr(b[-2:]), b[-2:] == ['Open the bar', 'Exit'])
    post(main(), 0x10, 0, 0, 1); ok('Exit ends it', p.poll() is not None)
    p = start('/start'); ok('start with Windows: bar stays closed, icon is there', not shown() and icon()); post(main(), 0x10, 0, 0, 1)
    p = start(); ok('start by hand: bar open', shown()); post(bar(), 0x201, 1, at(60, 8), .1); ok('strip still drags', captured() == bar()); post(bar(), 0x202, 0, at(60, 8)); ok('still open after a click on the strip', shown())
finally:
    if p.poll() is None: p.kill()
    reset(); print(bad, 'failed')
sys.exit(bad)
