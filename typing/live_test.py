"""Types into real programs with the typing tool running (python typing/live_test.py edit word excel ...).
Keys are sent only while the test's own window is in front. Do not use the keyboard while it runs."""
import ctypes, os, shutil, subprocess, sys, time
from ctypes import wintypes as W
import win32api, win32con, win32gui, win32process
from PIL import ImageGrab
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); EXE = os.environ.get('O360_TYPING_OUT') or os.path.join(HERE, '..', 'dist', 'OFFICE-360-Typing-Setup.exe'); u = ctypes.windll.user32
ctypes.windll.shcore.SetProcessDpiAwareness(2)
O360 = os.environ.get('O360', os.path.join(HERE, '..', 'app', 'editors.exe'))      # only one copy runs at a time: to test while OFFICE 360 is open, use a copy with changed names
front = None
class Lost(Exception): pass
def key(vk, up=False):
    if win32process.GetWindowThreadProcessId(win32gui.GetForegroundWindow())[1] not in front: raise Lost('another window came to the front: ' + repr((win32gui.GetClassName(win32gui.GetForegroundWindow()), win32process.GetWindowThreadProcessId(win32gui.GetForegroundWindow())[1]) if win32gui.GetForegroundWindow() else 'none'))
    ext = 1 if vk in (0x25, 0x26, 0x27, 0x28, 0x23, 0x24, 0x2E) else 0
    u.keybd_event(vk, u.MapVirtualKeyW(vk, 0), ext | (2 if up else 0), 0)
def tap(vk, *mods, wait=.03):
    for m in mods: key(m)
    key(vk); key(vk, True)
    for m in reversed(mods): key(m, True)
    time.sleep(wait)
SPECIAL = {' ': (0x20,), '\n': (0x0D,), '\b': (8,), ',': (0xBC,), '.': (0xBE,), '?': (0xBF, 0x10), '!': (0x31, 0x10), '\x1b': (0x1B,), '\t': (9,), '\v': (0x28,), '\x0c': (0x26,), '-': (0xBD,), '[': (0xDB,), ']': (0xDD,), "'": (0xDE,)}
def text(s, wait=.03):
    for c in s:
        if c in SPECIAL: tap(*SPECIAL[c], wait=wait)
        elif c.isupper(): tap(ord(c), 0x10, wait=wait)
        else: tap(ord(c.upper()), wait=wait)
    time.sleep(.3)
def lang(n):
    u.PostThreadMessageW(hook_thread, 0x8007, n, 0); time.sleep(.2)
def start():
    global hook_thread, proc
    run = os.path.join(HERE, 'build', 'run'); os.makedirs(run, exist_ok=True); exe = os.path.join(run, 'typing.exe'); shutil.copy(EXE, exe)
    if os.path.exists(os.path.join(run, 'my words.txt')): os.remove(os.path.join(run, 'my words.txt'))
    import winreg
    try: winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r'Software\OFFICE 360\Typing Portable')          # the test copy has its own settings
    except OSError: pass
    proc = subprocess.Popen([exe, '/portable']); time.sleep(1.2)
    main = win32gui.FindWindow('O360TypingPortableMain', None); assert main, 'the tool did not start'
    import win32com.client
    tids = threads(proc.pid); ui = win32process.GetWindowThreadProcessId(main)[0]; hook_thread = 0
    for t in tids:
        if t != ui and u.PostThreadMessageW(t, 0x8007, 0, 0): hook_thread = t; break
    assert hook_thread
def threads(pid):
    class T(ctypes.Structure): _fields_ = [('s', W.DWORD), ('u', W.DWORD), ('id', W.DWORD), ('pid', W.DWORD), ('a', W.LONG), ('b', W.LONG), ('f', W.DWORD)]
    k = ctypes.windll.kernel32; k.CreateToolhelp32Snapshot.restype = W.HANDLE; h = W.HANDLE(k.CreateToolhelp32Snapshot(4, 0)); t = T(); t.s = ctypes.sizeof(T); out = []
    ok = k.Thread32First(h, ctypes.byref(t))
    while ok:
        if t.pid == pid: out.append(t.id)
        ok = k.Thread32Next(h, ctypes.byref(t))
    k.CloseHandle(h); return out
def to_front(h, *pids):
    global front
    front = set(pids) | {win32process.GetWindowThreadProcessId(h)[1]}
    for _ in range(20):
        u.keybd_event(0xE8, 0, 0, 0); u.keybd_event(0xE8, 0, 2, 0)
        try: win32gui.ShowWindow(h, 5); win32gui.SetForegroundWindow(h)
        except Exception: pass
        time.sleep(.2)
        if win32gui.GetForegroundWindow() == h: return
    raise Lost('could not bring the test window to the front')
def popup():
    h = win32gui.FindWindow('O360TypingPortablePopup', None); return win32gui.GetWindowRect(h) if h and win32gui.IsWindowVisible(h) else None
def click(h, x, y):
    l, t, _, _ = win32gui.GetWindowRect(h); p = (l + x, t + y)
    if win32process.GetWindowThreadProcessId(win32gui.WindowFromPoint(p))[1] not in front: raise Lost('another window covers the test window')
    win32api.SetCursorPos(p); u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0); time.sleep(.5)
def shot(h, name): ImageGrab.grab(win32gui.GetWindowRect(h), all_screens=True).save(os.path.join(HERE, 'build', name))
def check(what, got, want):
    ok = got == want; print('PASS' if ok else 'FAIL', what, repr(got), '' if ok else 'wanted ' + repr(want)); return ok

def settle(get):
    old = None
    for _ in range(25):
        new = get()
        if new == old: return
        old = new; time.sleep(.2)
def edit():
    """own window with a plain Windows text box"""
    import threading, win32ui
    h = [0]
    def run():
        h[0] = win32gui.CreateWindow('EDIT', 'typing test', win32con.WS_OVERLAPPEDWINDOW | win32con.WS_VISIBLE | win32con.ES_MULTILINE | win32con.ES_WANTRETURN, 200, 200, 700, 400, 0, 0, 0, None); win32gui.PumpMessages()
    threading.Thread(target=run, daemon=True).start(); time.sleep(.5); h = h[0]; to_front(h)
    def get(): n = win32gui.SendMessage(h, 14); b = ctypes.create_unicode_buffer(n + 1); u.SendMessageW(h, 13, n + 1, b); return b.value
    def clear(): u.SendMessageW(h, 12, 0, ''); 
    def t(what, l, keys, want, wait=.03): clear(); lang(l); text(keys, wait); settle(get); check(what, get(), want)
    t('english', 0, 'hello mama ', 'hello mama '); t('sinhala', 1, 'oyata kohomada? mama gedara yanawa.', 'ඔයාට කොහොමද? මම ගෙදර යනවා.')
    t('tamil', 2, 'vanakkam, eppadi ', 'வணக்கம், எப்படி '); t('enter takes the word', 1, 'mama\n', 'මම'); t('enter again is a new line', 1, 'mama\n\n', 'මම\r\n')
    t('escape', 1, 'mama\x1b', ''); t('backspace', 1, 'mamak\b ', 'මම '); t('backspace after the word', 1, 'mama \b\b', 'ම')
    t('pick english', 1, 'mama' + '\v' * 0 + '9', 'මම9'); t('fast', 1, 'mama gedara yanawa oyata kohomada ' * 3, 'මම ගෙදර යනවා ඔයාට කොහොමද ' * 3, 0)
    win32gui.PostMessage(h, 16, 0, 0)
def edit2():
    """the same box: popup, picks, hotkey, mouse"""
    import threading, win32ui
    h = [0]
    def run():
        h[0] = win32gui.CreateWindow('EDIT', 'typing test', win32con.WS_OVERLAPPEDWINDOW | win32con.WS_VISIBLE | win32con.ES_MULTILINE | win32con.ES_WANTRETURN, 200, 200, 700, 400, 0, 0, 0, None); win32gui.PumpMessages()
    threading.Thread(target=run, daemon=True).start(); time.sleep(.5); h = h[0]; to_front(h)
    def get(): n = win32gui.SendMessage(h, 14); b = ctypes.create_unicode_buffer(n + 1); u.SendMessageW(h, 13, n + 1, b); return b.value
    def clear(): u.SendMessageW(h, 12, 0, ''); 
    clear(); lang(1); text('mama'); r = popup(); print('PASS' if r else 'FAIL', 'popup', r, 'window', win32gui.GetWindowRect(h)); ImageGrab.grab((180, 180, 920, 620)).save(os.path.join(HERE, 'build', 'edit.png')); text(' ')
    clear(); text('oyala'); tap(0x32); text(' oyala '); check('remembers a pick', get(), 'ඔයාලා ඔයාලා ')
    clear(); text('mama'); tap(0x41, 0x11); time.sleep(.2); tap(0x2E); time.sleep(.2); check('Ctrl+A after a word', get(), '')
    clear(); lang(0); text('a'); tap(0xC0, 0x12); text(' mama '); tap(0xC0, 0x12); text('b'); check('Alt+` there and back', get(), 'a මම b')
    clear(); lang(1); text('mama'); x, y, _, _ = win32gui.GetWindowRect(h); win32api.SetCursorPos((x + 300, y + 250)); u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0); time.sleep(.3); check('click finishes the word', get(), 'මම')
    clear(); text('mama'); r = popup(); win32api.SetCursorPos(((r[0] + r[2]) // 2, r[3] - 20)); u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0); time.sleep(.3); check('click on the last choice', get(), 'mama')
    win32gui.PostMessage(h, 16, 0, 0)

def langs():
    """every language in a plain text box; Settings and About; what the bar shows (pictures in build/)"""
    import threading, winreg
    KEY = r'Software\OFFICE 360\Typing Portable'; main = win32gui.FindWindow('O360TypingPortableMain', None); bar = win32gui.FindWindow('O360TypingPortableBar', None)
    val = lambda n: winreg.QueryValueEx(winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY), n)[0]
    width = lambda: (lambda r: r[2] - r[0])(win32gui.GetWindowRect(bar))
    def dialog(kind, name):
        win32gui.PostMessage(main, 0x800A, kind, 0); time.sleep(.8); d = win32gui.FindWindow('O360TypingPortableDialog', None); assert d, 'no window'
        shot(d, name); return d
    def on(d): return [bool(win32gui.SendMessage(win32gui.GetDlgItem(d, 100 + i), 0xF0)) for i in range(9)]
    def can(d): return [bool(win32gui.IsWindowEnabled(win32gui.GetDlgItem(d, 100 + i))) for i in range(9)]
    def push(d, i): win32gui.SendMessage(win32gui.GetDlgItem(d, i), 0xF5); time.sleep(.3)
    d = dialog(2, 'about.png'); win32gui.PostMessage(d, 0x111, 2, 0); time.sleep(.3)
    lang(0); three = width(); d = dialog(1, 'settings.png'); check('ticked at first', on(d), [True] * 3 + [False] * 6); check('three ticked: no fourth', can(d), [True] * 3 + [False] * 6)
    push(d, 102); check('one free: all can be ticked', can(d), [True] * 9); push(d, 105); check('again three', (on(d), can(d)), ([True, True, False, False, False, True, False, False, False],) * 2)
    push(d, 1); check('saved', val('Languages'), 0b100011); check('bar still three wide', width(), three); shot(bar, 'bar_ar.png')
    lang(7); shot(bar, 'bar_ru.png'); check('a language from the menu does not make the bar longer', width(), three)
    d = dialog(1, 'settings2.png'); push(d, 101); push(d, 105); check('the last one stays', can(d)[0], False); win32gui.PostMessage(d, 0x111, 2, 0); time.sleep(.3); check('Cancel changes nothing', val('Languages'), 0b100011)
    h = [0]
    def run():
        h[0] = win32gui.CreateWindow('EDIT', 'typing test', win32con.WS_OVERLAPPEDWINDOW | win32con.WS_VISIBLE | win32con.ES_MULTILINE | win32con.ES_WANTRETURN, 200, 200, 700, 400, 0, 0, 0, None); win32gui.PumpMessages()
    threading.Thread(target=run, daemon=True).start(); time.sleep(.5); h = h[0]; to_front(h)
    def get(): n = win32gui.SendMessage(h, 14); b = ctypes.create_unicode_buffer(n + 1); u.SendMessageW(h, 13, n + 1, b); return b.value
    for n, l, keys, want in (('sinhala', 1, 'oyata kohomada? ', 'ඔයාට කොහොමද? '), ('tamil', 2, 'vanakkam, eppadi ', 'வணக்கம், எப்படி '), ('hindi', 3, 'namaste, aap kaise hain? ', 'नमस्ते, आप कैसे हैं? '),
                             ('urdu', 4, 'aap kaise hain? shukriya. ', 'آپ کیسے ہیں؟ شکریہ۔ '), ('arabic', 5, 'marhaba, kayf hal? ', 'مرحبا، كيف هل؟ '),
                             ('korean', 6, 'annyeonghaseyo, saranghae ', '안녕하세요, 사랑해 '), ('russian', 7, 'Privet, kak dela? ', 'Привет, как дела? '), ('japanese', 8, 'nihongo wo benkyou shiteimasu. ', '日本語を勉強しています。')):
        u.SendMessageW(h, 12, 0, ''); lang(l); text(keys); settle(get); check(n, get(), want); text(keys.split()[0].strip(',?')); time.sleep(.2)
        x, y, _, _ = win32gui.GetWindowRect(h); ImageGrab.grab((x, y, x + 620, y + 330)).save(os.path.join(HERE, 'build', 'type_%s.png' % n)); text('\x1b')
    win32gui.PostMessage(h, 16, 0, 0)
def japanese():
    """Japanese in a plain text box: spaces, signs, picks, long sentences"""
    import threading, win32ui
    h = [0]
    def run():
        h[0] = win32gui.CreateWindow('EDIT', 'typing test', win32con.WS_OVERLAPPEDWINDOW | win32con.WS_VISIBLE | win32con.ES_MULTILINE | win32con.ES_WANTRETURN, 200, 200, 700, 400, 0, 0, 0, None); win32gui.PumpMessages()
    threading.Thread(target=run, daemon=True).start(); time.sleep(.5); h = h[0]; to_front(h)
    def get(): n = win32gui.SendMessage(h, 14); b = ctypes.create_unicode_buffer(n + 1); u.SendMessageW(h, 13, n + 1, b); return b.value
    def t(what, keys, want, wait=.03): u.SendMessageW(h, 12, 0, ''); text(keys, wait); settle(get); check(what, get(), want)
    lang(8); t('words with spaces', 'watashi wa gakusei desu. ', '私は学生です。'); t('a sentence at once', 'watashihagakuseidesu.', '私は学生です。'); t('enter', 'toukyou\n', '東京'); t('signs', 'hai, sou desu ka? [hai]', 'はい、そうですか？「はい」')
    t('signs without a word', ',.', '、。'); t('two spaces after a sign give one', 'hai.  ', 'はい。 '); t('numbers keep their signs', '3.5 1,000', '3.5 1,000'); t('long sign', 'ko-hi- ', 'コーヒー'); t("n'", "hon'ya ", '本屋'); t('backspace', 'nihongoo\b ', '日本語'); t('escape', 'nihongo\x1b', '')
    t('verbs alone', 'mimasu ikimasu kimashita ', '見ます行きます来ました'); t('helpers after the te form', 'tabete mimasu yonde mimasu motte kimasu ', '食べてみます読んでみます持ってきます'); t('a sign or a new line ends it', 'tabete, mimasu ', '食べて、見ます'); t('an arrow key ends it', 'tabete \x0c\x0cmimasu ', '食べて見ます'); t('de of a place', 'basude ikimasu ', 'バスで行きます')
    t('english kept', 'nihongo\x0c ', 'nihongo '); long = 'kyouhatenkigaiinodetomodachitokouenniikimashita'; t('more than 72 letters', long * 2 + '\n', '今日は天気がいいので友達と公園に行きました' * 2)
    t('fast', 'watashi wa gakusei desu.' * 4, '私は学生です。' * 4, 0); text('kikai'); shot(h, 'ja_list.png'); r = popup(); ImageGrab.grab((r[0], r[1], r[2], r[3])).save(os.path.join(HERE, 'build', 'ja_popup.png')); tap(0x32); text(' '); u.SendMessageW(h, 12, 0, ''); text('kikai '); settle(get); check('remembers a pick', get(), '機会'); text('mama'); lang(1)
    t('back to Sinhala', 'mama ', 'මම '); win32gui.PostMessage(h, 16, 0, 0)
def hotkey():
    """Alt+Shift+`: run it alone. An installed copy that runs too can catch this key (it takes the keyboard again every minute): then the test says so"""
    main, bar = (win32gui.FindWindow('O360TypingPortable' + x, None) for x in ('Main', 'Bar')); win32gui.PostMessage(main, 0x800A, 1, 0); time.sleep(.8); d = win32gui.FindWindow('O360TypingPortableDialog', None)
    for i in (102, 105, 1): win32gui.SendMessage(win32gui.GetDlgItem(d, i), 0xF5)
    import winreg
    lang(1); now = lambda: winreg.QueryValueEx(winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\OFFICE 360\Typing Portable'), 'Language')[0]
    to_front(bar); seen = []
    for _ in range(3): tap(0xC0, 0x12, 0x10); time.sleep(.3); seen.append(now())
    check('Alt+Shift+` goes through the bar', seen, [5, 1, 5])

def office(prog, new, read, name, close):
    import win32com.client
    app = win32com.client.DispatchEx(prog); app.Visible = True; app.DisplayAlerts = 0
    try:
        d = new(app); h = win32gui.FindWindow(name, None) if name == 'OpusApp' else app.Hwnd
        to_front(h); time.sleep(1); pid = win32process.GetWindowThreadProcessId(h)[1]
        if name == 'OpusApp': r = win32gui.GetWindowRect(h); click(h, (r[2] - r[0]) // 2, (r[3] - r[1]) * 2 // 3)
        lang(1); text('mama gedara yanawa. '); lang(2); text('vanakkam, nandri '); lang(0); text('hello '); lang(8); text('nihongo wo benkyou shimasu.'); lang(1); text('sinhala'); r = popup(); shot(h, name + '.png'); text('\t' if name != 'OpusApp' else ' '); time.sleep(1)
        print('popup', r, 'window', win32gui.GetWindowRect(h)); check(prog, read(app), 'මම ගෙදර යනවා. வணக்கம், நன்றி hello 日本語を勉強します。සිංහල'); shot(h, name + '2.png')
        if name == 'OpusApp':
            for w in ('සිංහල', 'வணக்கம்', '日本語'): f = d.Range(); f.Find.Execute(w); print('Word font for', w, ':', f.Font.NameBi, '/', f.Font.Name, '/', f.Font.NameFarEast)
    finally:
        try: close(app)
        except Exception: subprocess.call(['taskkill', '/F', '/PID', str(pid)])          # our own copy, stopped in the middle of a cell
def word(): office('Word.Application', lambda a: a.Documents.Add(), lambda a: a.ActiveDocument.Range().Text.strip(), 'OpusApp', lambda a: a.Quit(0))
def excel():
    def close(a):
        for b in a.Workbooks: b.Saved = True
        a.Quit()
    office('Excel.Application', lambda a: a.Workbooks.Add(), lambda a: a.ActiveSheet.Range('A1').Value, 'XLMAIN', close)
def window_with(title, wait=40):
    for _ in range(wait * 5):
        found = []; win32gui.EnumWindows(lambda h, _: found.append(h) if title in win32gui.GetWindowText(h) and win32gui.IsWindowVisible(h) else None, None)
        if found: return found[0]
        time.sleep(.2)
    raise Lost('no window ' + title)
def edge():
    import tempfile
    d = tempfile.mkdtemp(prefix='typing_edge'); page = os.path.join(d, 'p.html')
    open(page, 'w', encoding='utf-8').write('<title>o360typing</title><meta charset=utf-8><textarea id=t autofocus style="width:500px;height:200px;font-size:24px;margin:60px" oninput="document.title=\'o360typing|\'+this.value+\'|\'"></textarea>')
    subprocess.Popen([r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', '--user-data-dir=' + d, '--no-first-run', '--inprivate', '--app=file:///' + page.replace('\\', '/')])
    h = window_with('o360typing'); time.sleep(2); to_front(h)
    try:
        lang(1); text('mama gedara yanawa. '); lang(2); text('vanakkam '); lang(8); text('nihongo wo benkyou shimasu.'); lang(1); text('oyata'); print('popup', popup(), 'window', win32gui.GetWindowRect(h)); shot(h, 'edge.png'); text(' '); time.sleep(.5)
        check('Edge', win32gui.GetWindowText(h).split('|')[1].strip(), 'මම ගෙදර යනවා. வணக்கம் 日本語を勉強します。ඔයාට')
    finally: win32gui.PostMessage(h, 16, 0, 0); time.sleep(2); shutil.rmtree(d, True)
def office360():
    import docx
    d = os.path.join(HERE, 'build', 'typing_test.docx'); docx.Document().save(d)
    subprocess.Popen([os.path.join(os.path.dirname(O360), 'DesktopEditors.exe'), os.path.abspath(d)]); h = window_with('typing_test.docx', 25); time.sleep(10)
    import win32com.client
    pid = win32process.GetWindowThreadProcessId(h)[1]; path = [p.ExecutablePath for p in win32com.client.GetObject('winmgmts:').ExecQuery('select * from Win32_Process where ProcessId=%d' % pid)][0]
    if os.path.normcase(os.path.realpath(path)) != os.path.normcase(os.path.realpath(O360)): raise SystemExit('the document opened in another copy: ' + path)      # never type into a window that is in use
    to_front(h); click(h, 900, 600)
    lang(1); text('mama gedara yanawa. '); lang(2); text('vanakkam '); lang(8); text('nihongo wo benkyou shimasu.'); lang(1); text('oyata'); print('popup', popup(), 'window', win32gui.GetWindowRect(h)); shot(h, 'office360.png'); text(' '); time.sleep(1)
    lang(0); tap(0x53, 0x11); time.sleep(4); shot(h, 'office360_2.png')
    check('OFFICE 360 saved file', ' '.join(p.text for p in docx.Document(d).paragraphs).strip(), 'මම ගෙදර යනවා. வணக்கம் 日本語を勉強します。ඔයාට'); win32gui.PostMessage(h, 16, 0, 0)

def autostart_entry():
    import winreg
    try: return winreg.QueryValueEx(winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run'), 'OFFICE 360 Typing')[0]
    except OSError: return None
if __name__ == '__main__':
    before = autostart_entry(); start()
    try:
        for n in sys.argv[1:] or ['edit']: 
            for turn in range(1 if n == 'office360' else 3):                                      # another program can take the focus: try that part again
                print('--', n)
                try: globals()[n](); break
                except Lost as e:
                    print('STOPPED:', e)
                    for m in (0x10, 0x11, 0x12): u.keybd_event(m, 0, 2, 0)
                    time.sleep(3)
    finally:
        for m in (0x10, 0x11, 0x12): u.keybd_event(m, 0, 2, 0)
        win32gui.PostMessage(win32gui.FindWindow('O360TypingPortableMain', None), 16, 0, 0); time.sleep(.5); print('tool closed:', proc.poll()); check('the installed copy still starts with Windows as before', autostart_entry(), before)
        import winreg; winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r'Software\OFFICE 360\Typing Portable')
