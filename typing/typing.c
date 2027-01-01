/* OFFICE 360 Typing: type Sinhala, Tamil, Hindi, Urdu, Arabic, Korean, Russian and Japanese with English letters, in every Windows program. Offline.
   One file is the setup, the program and the uninstaller. Works from Windows 7 on, without administrator rights.
   How: a keyboard hook collects the letters of a word, a small window beside the cursor shows the
   suggestions, and the chosen word is sent to the program as Unicode letters.
   Two threads: the hook thread (must answer quickly) and the window thread. */
#define COBJMACROS
#define _WIN32_WINNT 0x0601
#include "engine.h"
#include <windowsx.h>
#include <shellapi.h>
#include <shlobj.h>
#include <oleacc.h>
#include <shlwapi.h>
#include <stdio.h>
#include <commctrl.h>
#include "uia.h"

#define APP L"OFFICE 360 Typing"
#define EXE L"OFFICE360Typing.exe"
#define VERSION L"1.3.2"
#define MAKER L"Kesh Business Hub LLC"
#ifdef MANAGED                                                          /* for installer/msi: in Program Files for all users of the PC; the administrator installs, updates and removes it */
#define MANAGED_PC 1
#else
#define MANAGED_PC 0
#endif
#define REG (portable ? L"Software\\OFFICE 360\\Typing Portable" : L"Software\\OFFICE 360\\Typing")
#define CLS(x) (portable ? L"O360TypingPortable" x : L"O360Typing" x)             /* /portable never meets the installed copy */
#define RUN L"Software\\Microsoft\\Windows\\CurrentVersion\\Run"
#define UNINST L"Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\OFFICE 360 Typing"
#define TAG 0x36030360
#define M_SHOW (WM_APP + 1)
#define M_HIDE (WM_APP + 2)
#define M_MODE (WM_APP + 3)
#define M_TRAY (WM_APP + 4)
#define M_LEARN (WM_APP + 5)
#define T_PICK (WM_APP + 6)
#define T_MODE (WM_APP + 7)
#define T_CANCEL (WM_APP + 8)
#define T_FORGET (WM_APP + 9)
#define M_OPEN (WM_APP + 10)
#define M_BAR (WM_APP + 11)                                              /* open the bar: sent by a second start from the desktop or the Start menu */

static HINSTANCE inst; static DWORD hookThread; static HWND mainWnd, popWnd, barWnd; static UINT taskbarMsg;
static CRITICAL_SECTION cs;
static int portable;                                                    /* /portable: run without installing, picked words are kept beside the program */

/* ---- the languages, in the order of the enum in engine.h ---- */
static struct { const wchar_t *name, *menu, *bar, *tray, *font, *font2; int size, barSize; COLORREF color; } LANG[NLANG] = {      /* font2: when the PC does not have font */
    {L"English", L"English", L"EN", L"EN", L"Segoe UI", 0, 15, 14, RGB(75, 85, 99)},
    {L"Sinhala", L"සිංහල  (Sinhala)", L"සිං", L"සි", L"Iskoola Pota", L"Nirmala UI", 21, 17, RGB(37, 99, 235)},
    {L"Tamil", L"தமிழ்  (Tamil)", L"தமி", L"த", L"Latha", L"Nirmala UI", 18, 14, RGB(200, 60, 40)},
    {L"Hindi", L"हिन्दी  (Hindi)", L"हिं", L"हि", L"Nirmala UI", L"Mangal", 19, 16, RGB(194, 88, 10)},
    {L"Urdu", L"اردو  (Urdu)", L"اردو", L"ار", L"Segoe UI", 0, 19, 15, RGB(4, 120, 87)},
    {L"Arabic", L"العربية  (Arabic)", L"عربي", L"ع", L"Segoe UI", 0, 19, 15, RGB(15, 118, 140)},
    {L"Korean", L"한국어  (Korean)", L"한국", L"한", L"Malgun Gothic", 0, 17, 14, RGB(109, 60, 200)},
    {L"Russian", L"Русский  (Russian)", L"РУ", L"РУ", L"Segoe UI", 0, 17, 14, RGB(190, 24, 93)},
    {L"Japanese", L"日本語  (Japanese)", L"日本", L"日", L"Yu Gothic UI", L"Meiryo", 17, 14, RGB(180, 35, 50)}};
#define MAXBAR 3
static volatile int barMask = 1 << EN | 1 << SI | 1 << TA;              /* the languages on the bar, one bit each: chosen in Settings */

/* ---- settings ---- */
static int reg_get(const wchar_t *n, int d) { DWORD v, s = 4; return RegGetValueW(HKEY_CURRENT_USER, REG, n, RRF_RT_REG_DWORD, 0, &v, &s) ? d : (int)v; }
static void reg_set(const wchar_t *n, int v) { RegSetKeyValueW(HKEY_CURRENT_USER, REG, n, REG_DWORD, &v, 4); }
static void reg_str(const wchar_t *key, const wchar_t *n, const wchar_t *v) { RegSetKeyValueW(HKEY_CURRENT_USER, key, n, REG_SZ, v, 2 * lstrlenW(v) + 2); }

/* ---- words the user picked ---- */
typedef struct { char lang, in[MAXIN]; wchar_t w[96]; } Learned;
static Learned *learned; static int nlearned; enum { MAXLEARN = 4000 };
static void learn_path(wchar_t *p) { if (portable) { GetModuleFileNameW(0, p, MAX_PATH); lstrcpyW(wcsrchr(p, '\\') + 1, L"my words.txt"); return; } SHGetFolderPathW(0, CSIDL_APPDATA, 0, 0, p); lstrcatW(p, L"\\" APP); CreateDirectoryW(p, 0); lstrcatW(p, L"\\my words.txt"); }
static Learned *learn_find(int lang, const char *in) { int i; for (i = 0; i < nlearned; i++) if (learned[i].lang == lang && !lstrcmpA(learned[i].in, in)) return learned + i; return 0; }
static int learn_put(int lang, const char *in, const wchar_t *w) {
    Learned *l = learn_find(lang, in);
    if (l && !lstrcmpW(l->w, w)) return 0;
    if (!l) { if (nlearned >= MAXLEARN) { memmove(learned, learned + 1, --nlearned * sizeof *learned); } l = learned + nlearned++; }
    l->lang = lang; lstrcpynA(l->in, in, MAXIN); lstrcpynW(l->w, w, 96); return 1;
}
static void learn_load(void) {
    wchar_t p[MAX_PATH]; HANDLE h; DWORD n = 0; char *b, *s, *e; learn_path(p);
    h = CreateFileW(p, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, 0, 0); if (h == INVALID_HANDLE_VALUE) return;
    b = calloc(1, 2 << 20); ReadFile(h, b, (2 << 20) - 1, &n, 0); CloseHandle(h);
    for (s = b; *s; s = e) {
        char *t1, *t2; int g; wchar_t w[96]; e = strchr(s, '\n'); if (e) *e++ = 0; else e = s + strlen(s);
        t1 = strchr(s, '\t'); t2 = t1 ? strchr(t1 + 1, '\t') : 0; if (!t2) continue;
        *t1++ = 0; *t2++ = 0; { char *r = strchr(t2, '\r'); if (r) *r = 0; }
        for (g = NLANG - 1; g > 0 && strcmp(CODE[g], s); g--);
        if (g && strlen(t1) < MAXIN && MultiByteToWideChar(CP_UTF8, 0, t2, -1, w, 96)) learn_put(g, t1, w);
    }
    free(b);
}
static void learn_save(Learned *l) {                                   /* one more line; the last line for a word counts */
    wchar_t p[MAX_PATH]; char line[500], u[300]; HANDLE h; DWORD n; learn_path(p);
    WideCharToMultiByte(CP_UTF8, 0, l->w, -1, u, 300, 0, 0); n = wsprintfA(line, "%s\t%s\t%s\r\n", CODE[l->lang], l->in, u);
    h = CreateFileW(p, FILE_APPEND_DATA, FILE_SHARE_READ, 0, OPEN_ALWAYS, 0, 0); if (h != INVALID_HANDLE_VALUE) { WriteFile(h, line, n, &n, 0); CloseHandle(h); }
}

/* ---- the word being typed: belongs to the hook thread, copied for the window under cs ---- */
static volatile int mode = EN; static int lastMode = SI;
static char buf[MAXIN]; static int nbuf; static Cand cand[MAXC]; static int ncand, sel;
static HHOOK keyHook, mouseHook; static HWND startWnd; static BYTE eaten[256];
static struct { char in[MAXIN]; Cand c[MAXC]; int n, sel, lang; HWND fg; } shown;

static void show(void) {
    EnterCriticalSection(&cs); lstrcpyA(shown.in, buf); memcpy(shown.c, cand, sizeof cand); shown.n = ncand; shown.sel = sel; shown.lang = mode; shown.fg = startWnd; LeaveCriticalSection(&cs);
    PostMessageW(mainWnd, M_SHOW, 0, 0);
}
static LRESULT CALLBACK mouse_proc(int, WPARAM, LPARAM);
static void stop(void) { nbuf = 0; buf[0] = 0; if (mouseHook) UnhookWindowsHookEx(mouseHook), mouseHook = 0; PostMessageW(mainWnd, M_HIDE, 0, 0); }
static void think(void) {
    Learned *l = learn_find(mode, buf); int i;
    int most = mode != JA ? 5 : l ? MAXC - 2 : MAXC - 1; ncand = suggest(mode, buf, cand, most); sel = 0;
    if (l) ncand = add(cand, ncand, mode == JA ? MAXC - 1 : most, l->w, 30000);
    for (i = 0; buf[i]; i++) cand[ncand].w[i] = buf[i];                /* the last choice is the English word itself */
    cand[ncand++].w[i] = 0;
    show();
}
static INPUT in_key(WORD vk, WORD scan, DWORD flags) { INPUT i; memset(&i, 0, sizeof i); i.type = INPUT_KEYBOARD; i.ki.wVk = vk; i.ki.wScan = scan; i.ki.dwFlags = flags; i.ki.dwExtraInfo = TAG; return i; }
static int in_word(void) {                                              /* the text of Microsoft Word (and of Outlook mails) */
    GUITHREADINFO g = {sizeof g}; wchar_t c[32];
    return GetGUIThreadInfo(0, &g) && g.hwndFocus && GetClassNameW(g.hwndFocus, c, 32) && !lstrcmpW(c, L"_WwG");
}
static DWORD jaWhen;                                                    /* when the last Japanese word went in */
static void commit(int pick, const INPUT *then) {
    INPUT in[200]; int n = 0; const wchar_t *w;
    if (nbuf) {
        if ((mode == AR || mode == UR) && pick < ncand - 1 && in_word()) {       /* Word puts the letter that changes the font into a piece of its own, and it shows at the wrong end of the line: that letter goes in and out once, then the word */
            in[n++] = in_key(0, *cand[pick].w, KEYEVENTF_UNICODE); in[n++] = in_key(0, *cand[pick].w, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP);
            in[n++] = in_key(VK_BACK, 0x0E, 0); in[n++] = in_key(VK_BACK, 0x0E, KEYEVENTF_KEYUP);
        }
        for (w = cand[pick].w; *w; w++) { in[n++] = in_key(0, *w, KEYEVENTF_UNICODE); in[n++] = in_key(0, *w, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP); }
        if (pick && pick < ncand - 1 && learn_put(mode, buf, cand[pick].w)) { Learned *c = malloc(sizeof *c); *c = *learn_find(mode, buf); PostMessageW(mainWnd, M_LEARN, 0, (LPARAM)c); }
        if (mode == JA) jaBefore = then || pick >= ncand - 1 ? 0 : ja_te(cand[pick].w), jaWhen = GetTickCount();
        stop();
    }
    if (then) in[n++] = *then;
    if (n) SendInput(n, in, sizeof *in);
}
/* a very long Japanese sentence: the beginning goes in, cut between two words, and the last letters stay open */
static void cut_long(void) {
    static Cand a[3], b[3]; char rest[MAXIN]; int k, tries = 0, n = lstrlenW(cand[0].w);
    if (!sel) for (k = nbuf - 8; k > nbuf / 2 && tries < 12; k--) {
        char c; int i; if (!strchr("aiueoAIUEO", buf[k - 1])) continue;
        tries++; c = buf[k]; lstrcpyA(rest, buf + k); buf[k] = 0; i = ja_suggest(buf, a, 3) && ja_suggest(rest, b, 3) ? lstrlenW(a[0].w) : 0;
        if (i && i + lstrlenW(b[0].w) == n && !memcmp(a[0].w, cand[0].w, 2 * i) && !lstrcmpW(b[0].w, cand[0].w + i)) {
            nbuf = k; cand[0] = a[0]; commit(0, 0); lstrcpyA(buf, rest); nbuf = lstrlenA(buf); startWnd = GetForegroundWindow(); mouseHook = SetWindowsHookExW(WH_MOUSE_LL, mouse_proc, inst, 0); return;
        }
        buf[k] = c;
    }
    commit(sel, 0);
}
static void load_japanese(void) {                                      /* unpacked when it is chosen for the first time */
    typedef LONG(WINAPI * F)(USHORT, void *, ULONG, const void *, ULONG, ULONG *); F f = (F)(void *)GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "RtlDecompressBuffer"); int n; const unsigned char *p; unsigned char *b; ULONG size, got = 0; HRSRC h;
    if (DATA[JA] || !f || !(h = FindResourceW(0, MAKEINTRESOURCEW(10 + JA), RT_RCDATA))) return;
    n = SizeofResource(0, h); p = LockResource(LoadResource(0, h)); size = *(const ULONG *)p; b = malloc(size + 4); if (!b) return;
    if (f(2, b, size, p + 4, n - 4, &got) || got != size) { free(b); return; }
    DSIZE[JA] = size; DATA[JA] = b;
}
static void set_mode(int m) { if (m == JA) load_japanese(); if (nbuf) commit(sel, 0); if (m != EN) lastMode = m; mode = m; PostMessageW(mainWnd, M_MODE, m, 0); }
static int other_lang(void) { int i, l = lastMode; for (i = 1; i < NLANG; i++) { l = l % (NLANG - 1) + 1; if (barMask >> l & 1) return l; } return lastMode; }      /* the next one on the bar that is not English */
static int down(int vk) { return GetAsyncKeyState(vk) < 0; }
static int password(void) {
    GUITHREADINFO g = {sizeof g}; wchar_t c[32];
    if (!GetGUIThreadInfo(0, &g) || !g.hwndFocus || !GetClassNameW(g.hwndFocus, c, 32)) return 0;
    return (!lstrcmpiW(c, L"Edit") || StrStrIW(c, L".EDIT.")) && (GetWindowLongW(g.hwndFocus, GWL_STYLE) & ES_PASSWORD);
}
/* , . ? ! [ ] while Japanese is on: the Japanese signs */
static WORD ja_sign(int vk) {
    int c = MapVirtualKeyW(vk, MAPVK_VK_TO_CHAR) & 0xFFFF;
    if (down(VK_SHIFT)) return c == '/' ? 0xFF1F : c == '1' ? 0xFF01 : c == '`' ? 0x301C : 0;
    return vk == VK_DECIMAL ? 0 : c == ',' ? 0x3001 : c == '.' ? 0x3002 : c == '[' ? 0x300C : c == ']' ? 0x300D : 0;
}
static LRESULT CALLBACK key_proc(int code, WPARAM wp, LPARAM lp) {
    KBDLLHOOKSTRUCT *k = (KBDLLHOOKSTRUCT *)lp; int vk = k->vkCode & 255, up = k->flags & LLKHF_UP; INPUT again;
    static int digit; static DWORD sign;                                /* digit: the key before was a number, 3.5 and 1,000 keep their signs; sign: when the last Japanese sign was typed */
    if (code != HC_ACTION || k->dwExtraInfo == TAG) return CallNextHookEx(0, code, wp, lp);
    if (up) { if (eaten[vk]) { eaten[vk] = 0; return 1; } return CallNextHookEx(0, code, wp, lp); }
    if (k->scanCode == 0x29 && down(VK_MENU) && !down(VK_CONTROL)) {   /* Alt + ` : English <-> last language; with Shift: the next language of the bar */
        INPUT d[2] = {in_key(0xE8, 0, 0), in_key(0xE8, 0, KEYEVENTF_KEYUP)};        /* an empty key, so that Alt does not open the menu */
        if (!eaten[vk]) { SendInput(2, d, sizeof *d); set_mode(down(VK_SHIFT) ? other_lang() : mode == EN ? lastMode : EN); }
        eaten[vk] = 1; return 1;
    }
    eaten[vk] = 0;
    if (mode == EN || vk == VK_PACKET || vk == VK_SHIFT || vk == VK_LSHIFT || vk == VK_RSHIFT || vk == VK_CAPITAL || (vk >= 0xA6 && vk <= 0xB7)) return CallNextHookEx(0, code, wp, lp);
    if (nbuf && GetForegroundWindow() != startWnd) stop();             /* another window came to the front: never type into the wrong one */
    if (!down(VK_CONTROL) && !down(VK_MENU) && !down(VK_LWIN) && !down(VK_RWIN)) {
        if (mode == JA && nbuf >= 70 && vk >= 'A' && vk <= 'Z') cut_long();
        if (vk >= 'A' && vk <= 'Z') {
            digit = 0; sign = 0;
            if (!nbuf && (GetForegroundWindow() != startWnd || GetTickCount() - jaWhen > 10000)) jaBefore = 0;
            if (!nbuf) { if (password()) return CallNextHookEx(0, code, wp, lp); startWnd = GetForegroundWindow(); mouseHook = SetWindowsHookExW(WH_MOUSE_LL, mouse_proc, inst, 0); }
            if (nbuf < (mode == JA ? 72 : 30)) { buf[nbuf++] = down(VK_SHIFT) ? vk : vk + 32; buf[nbuf] = 0; think(); }
            eaten[vk] = 1; return 1;
        }
        if (nbuf) {
            int d = 1;
            if (vk == VK_BACK) { buf[--nbuf] = 0; if (nbuf) think(); else stop(); }
            else if (vk == VK_ESCAPE) stop();
            else if (vk == VK_RETURN || (vk == VK_SPACE && mode == JA && sel < ncand - 1)) commit(sel, 0);      /* Japanese has no spaces between words */
            else if (mode == JA && !down(VK_SHIFT) && nbuf < 72 && (vk == VK_OEM_MINUS || (MapVirtualKeyW(vk, MAPVK_VK_TO_CHAR) & 0xFFFF) == '\'')) buf[nbuf++] = vk == VK_OEM_MINUS ? '-' : '\'', buf[nbuf] = 0, think();
            else if (vk == VK_DOWN) sel = (sel + 1) % ncand, show();
            else if (vk == VK_UP) sel = (sel + ncand - 1) % ncand, show();
            else if (vk >= '1' && vk < '1' + ncand && !down(VK_SHIFT)) commit(vk - '1', 0);
            else d = 0;
            if (d) { eaten[vk] = 1; return 1; }
        }
        if (mode == JA) {
            if (vk == VK_SPACE && !nbuf && sign && GetTickCount() - sign < 2000) { sign = 0; eaten[vk] = 1; return 1; }      /* the signs bring their own room: the space after them is a habit from English */
            sign = 0; WORD a = (nbuf ? sel < ncand - 1 : !digit && !password()) ? ja_sign(vk) : 0;
            digit = !nbuf && !down(VK_SHIFT) && ((vk >= '0' && vk <= '9') || (vk >= VK_NUMPAD0 && vk <= VK_NUMPAD9));
            if (a) { INPUT two[2] = {in_key(0, a, KEYEVENTF_UNICODE), in_key(0, a, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)}; if (nbuf) commit(sel, 0); jaBefore = 0; SendInput(2, two, sizeof *two); sign = GetTickCount() | 1; eaten[vk] = 1; return 1; }
        }
    }
    if (!nbuf) { jaBefore = 0; return CallNextHookEx(0, code, wp, lp); }
    if ((mode == AR || mode == UR) && sel < ncand - 1 && !down(VK_CONTROL) && !down(VK_MENU)) {      /* , ; ? after an Arabic or Urdu word: the Arabic signs */
        int c = MapVirtualKeyW(vk, MAPVK_VK_TO_CHAR) & 0xFFFF, s = down(VK_SHIFT); WORD a = c == ',' && !s ? 0x60C : c == ';' && !s ? 0x61B : c == '/' && s ? 0x61F : c == '.' && !s && mode == UR ? 0x6D4 : 0;
        if (a) { again = in_key(0, a, KEYEVENTF_UNICODE); commit(sel, &again); again.ki.dwFlags |= KEYEVENTF_KEYUP; SendInput(1, &again, sizeof again); eaten[vk] = 1; return 1; }
    }
    again = in_key(vk, k->scanCode, k->flags & LLKHF_EXTENDED ? KEYEVENTF_EXTENDEDKEY : 0);         /* space, comma, Tab, Ctrl...: first the word, then this key */
    commit(sel, &again); return 1;
}
static LRESULT CALLBACK mouse_proc(int code, WPARAM wp, LPARAM lp) {
    MSLLHOOKSTRUCT *m = (MSLLHOOKSTRUCT *)lp; HWND h;
    if (code == HC_ACTION && nbuf && m->dwExtraInfo != TAG && (wp == WM_LBUTTONDOWN || wp == WM_RBUTTONDOWN || wp == WM_MBUTTONDOWN)) {
        h = WindowFromPoint(m->pt);
        if (h != popWnd && h != barWnd) {                              /* a click elsewhere: finish the word where it was typed, then click */
            INPUT i; memset(&i, 0, sizeof i); i.type = INPUT_MOUSE; i.mi.dwExtraInfo = TAG;
            i.mi.dwFlags = wp == WM_LBUTTONDOWN ? (GetSystemMetrics(SM_SWAPBUTTON) ? MOUSEEVENTF_RIGHTDOWN : MOUSEEVENTF_LEFTDOWN) : wp == WM_RBUTTONDOWN ? (GetSystemMetrics(SM_SWAPBUTTON) ? MOUSEEVENTF_LEFTDOWN : MOUSEEVENTF_RIGHTDOWN) : MOUSEEVENTF_MIDDLEDOWN;
            commit(sel, &i); return 1;
        }
    }
    return CallNextHookEx(0, code, wp, lp);
}
static DWORD WINAPI hook_main(void *ready) {
    MSG m; DWORD last = GetTickCount();
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_HIGHEST);
    keyHook = SetWindowsHookExW(WH_KEYBOARD_LL, key_proc, inst, 0); SetTimer(0, 0, 60000, 0);
    PeekMessageW(&m, 0, 0, 0, PM_NOREMOVE); SetEvent(ready);
    while (GetMessageW(&m, 0, 0, 0) > 0) {
        if (m.message == WM_TIMER && !nbuf) {                          /* Windows can drop a hook silently after a hang: put it in again */
            HHOOK n = SetWindowsHookExW(WH_KEYBOARD_LL, key_proc, inst, 0); if (n) { UnhookWindowsHookEx(keyHook); keyHook = n; }
        }
        else if (m.message == T_PICK && nbuf && (int)m.wParam < ncand) commit(m.wParam, 0);
        else if (m.message == T_MODE && m.wParam < NLANG) set_mode(m.wParam);
        else if (m.message == T_CANCEL && nbuf && GetForegroundWindow() != startWnd) stop();
        else if (m.message == T_FORGET) nlearned = 0;
    }
    (void)last; UnhookWindowsHookEx(keyHook); return 0;
}

/* ---- windows ---- */
static HFONT fLatin, fSmall, fText[NLANG]; static int dpi = 96, rowH, headH; static POINT caret; static int caretH; static int wasShown;
#define PX(x) MulDiv(x, dpi, 96)
#define C_BLUE RGB(37, 99, 235)
static int CALLBACK found(const LOGFONTW *l, const TEXTMETRICW *t, DWORD k, LPARAM p) { *(int *)p = 1; return 0; }
static int has_font(const wchar_t *n) { HDC d = GetDC(0); LOGFONTW l = {0}; int f = 0; l.lfCharSet = DEFAULT_CHARSET; lstrcpyW(l.lfFaceName, n); EnumFontFamiliesExW(d, &l, found, (LPARAM)&f, 0); ReleaseDC(0, d); return f; }
static HFONT font(const wchar_t *n, int h, int bold) { return CreateFontW(-h, 0, 0, 0, bold ? 600 : 400, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, n); }
static void fonts(int d) {
    static int have; int i; if (have == d) return; if (have) { DeleteObject(fLatin); DeleteObject(fSmall); for (i = 1; i < NLANG; i++) DeleteObject(fText[i]); }
    have = dpi = d; fLatin = font(L"Segoe UI", PX(15), 1); fSmall = font(L"Segoe UI", PX(12), 0);
    for (i = 1; i < NLANG; i++) fText[i] = font(LANG[i].font, PX(LANG[i].size), 0);
    rowH = PX(31); headH = PX(27);
}
static int monitor_dpi(POINT p) {
    typedef HRESULT(WINAPI * F)(HMONITOR, int, UINT *, UINT *); static F f; static int looked; UINT x = 0, y; HDC d;
    if (!looked) { HMODULE m = LoadLibraryW(L"shcore.dll"); if (m) f = (F)(void *)GetProcAddress(m, "GetDpiForMonitor"); looked = 1; }
    if (f && !f(MonitorFromPoint(p, MONITOR_DEFAULTTONEAREST), 0, &x, &y) && x) return x;
    d = GetDC(0); x = GetDeviceCaps(d, LOGPIXELSX); ReleaseDC(0, d); return x;
}
static int find_caret(HWND fg) {
    GUITHREADINFO g = {sizeof g}; IAccessible *a = 0; VARIANT v; LONG x, y, w, h; int ok = 0; RECT r;
    GetGUIThreadInfo(GetWindowThreadProcessId(fg, 0), &g);
    if (g.hwndCaret && g.rcCaret.bottom > g.rcCaret.top) {
        POINT p = {g.rcCaret.left, g.rcCaret.top}, q = {g.rcCaret.left, g.rcCaret.bottom}; ClientToScreen(g.hwndCaret, &p); ClientToScreen(g.hwndCaret, &q);
        GetWindowRect(g.hwndCaret, &r); InflateRect(&r, 4, 4); if (PtInRect(&r, p)) { caret = p; caretH = q.y - p.y; return 1; }
    }
    if (!g.hwndFocus) g.hwndFocus = fg;
    if (SUCCEEDED(AccessibleObjectFromWindow(g.hwndFocus, OBJID_CARET, &IID_IAccessible, (void **)&a)) && a) {
        v.vt = VT_I4; v.lVal = CHILDID_SELF;
        if (SUCCEEDED(IAccessible_accLocation(a, &x, &y, &w, &h, v)) && h > 0 && (x || y)) caret.x = x, caret.y = y, caretH = h, ok = 2;
        IAccessible_Release(a);
    }
    if (!ok && uia_caret(&x, &y, &h)) caret.x = x, caret.y = y, caretH = h, ok = 3;
    if (ok) return ok;
    GetWindowRect(fg, &r); caret.x = (r.left + r.right) / 2 - 100; caret.y = r.bottom - (r.bottom - r.top) / 4; caretH = 0; return 0;
}
static void place(void) {
    HDC d = GetDC(popWnd); RECT r; int i, w = PX(150), h, x, y; HGDIOBJ o; MONITORINFO mi = {sizeof mi}; SIZE s; wchar_t in[MAXIN]; int n;
    for (i = 0; i < shown.n; i++) {
        r.left = r.top = r.right = r.bottom = 0; o = SelectObject(d, i == shown.n - 1 ? fLatin : fText[shown.lang]);
        DrawTextW(d, shown.c[i].w, -1, &r, DT_CALCRECT | DT_SINGLELINE | DT_NOPREFIX); SelectObject(d, o); if (r.right + PX(48) > w) w = r.right + PX(48);
    }
    n = MultiByteToWideChar(CP_ACP, 0, shown.in, -1, in, MAXIN) - 1; o = SelectObject(d, fLatin); GetTextExtentPoint32W(d, in, n, &s); SelectObject(d, o); if (s.cx + PX(24) > w) w = s.cx + PX(24);
    ReleaseDC(popWnd, d); h = headH + shown.n * rowH + PX(6);
    GetMonitorInfoW(MonitorFromPoint(caret, MONITOR_DEFAULTTONEAREST), &mi);
    x = caret.x; y = caret.y + caretH + PX(4);
    if (y + h > mi.rcWork.bottom) y = caret.y - h - PX(4);
    if (y < mi.rcWork.top) y = mi.rcWork.top;
    if (x + w > mi.rcWork.right) x = mi.rcWork.right - w;
    if (x < mi.rcWork.left) x = mi.rcWork.left;
    SetWindowPos(popWnd, HWND_TOPMOST, x, y, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW); InvalidateRect(popWnd, 0, 0); UpdateWindow(popWnd);
}
static void fill(HDC d, int l, int t, int r, int b, COLORREF c) { RECT x = {l, t, r, b}; SetBkColor(d, c); ExtTextOutW(d, 0, 0, ETO_OPAQUE, &x, 0, 0, 0); }
static void put(HDC d, HFONT f, COLORREF c, const wchar_t *s, int l, int t, int r, int b, UINT how) { RECT x = {l, t, r, b}; SelectObject(d, f); SetTextColor(d, c); SetBkMode(d, TRANSPARENT); DrawTextW(d, s, -1, &x, how | DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX); }
static LRESULT CALLBACK pop_proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    if (m == WM_MOUSEACTIVATE) return MA_NOACTIVATE;
    if (m == WM_ERASEBKGND) return 1;
    if (m == WM_LBUTTONDOWN) { int i = (GET_Y_LPARAM(lp) - headH) / rowH; if (GET_Y_LPARAM(lp) >= headH && i < shown.n) PostThreadMessageW(hookThread, T_PICK, i, 0); return 0; }
    if (m == WM_PAINT) {
        PAINTSTRUCT p; RECT r; HDC s = BeginPaint(h, &p), d; HBITMAP b, ob; int i; wchar_t t[MAXIN];
        GetClientRect(h, &r); d = CreateCompatibleDC(s); b = CreateCompatibleBitmap(s, r.right, r.bottom); ob = SelectObject(d, b);
        fill(d, 0, 0, r.right, r.bottom, RGB(170, 178, 192)); fill(d, 1, 1, r.right - 1, r.bottom - 1, RGB(255, 255, 255)); fill(d, 1, 1, r.right - 1, headH, RGB(241, 244, 249));
        MultiByteToWideChar(CP_ACP, 0, shown.in, -1, t, MAXIN); put(d, fLatin, RGB(60, 70, 90), t, PX(10), 0, r.right, headH, DT_LEFT);
        for (i = 0; i < shown.n; i++) {
            int y = headH + PX(3) + i * rowH, on = i == shown.sel; wchar_t num[2] = {L'1' + i, 0};
            if (on) fill(d, 1 + PX(3), y, r.right - 1 - PX(3), y + rowH, C_BLUE);
            put(d, fSmall, on ? RGB(215, 226, 255) : RGB(130, 138, 152), num, PX(10), y, PX(26), y + rowH, DT_LEFT);
            put(d, i == shown.n - 1 ? fLatin : fText[shown.lang], on ? RGB(255, 255, 255) : i == shown.n - 1 ? RGB(110, 118, 132) : RGB(20, 24, 32), shown.c[i].w, PX(28), y, r.right, y + rowH, DT_LEFT);
        }
        BitBlt(s, 0, 0, r.right, r.bottom, d, 0, 0, SRCCOPY); SelectObject(d, ob); DeleteObject(b); DeleteDC(d); EndPaint(h, &p); return 0;
    }
    return DefWindowProcW(h, m, wp, lp);
}

/* the small language bar */
static int barDpi = 96;
static int bar_items(int *at) {                                         /* at most three; a language chosen in the menu that is not on the bar takes the last place while it is on */
    int l, n = 0, here = 0; for (l = 0; l < NLANG && n < MAXBAR; l++) if (barMask >> l & 1) { at[n++] = l; here |= l == mode; }
    if (!here) at[n < MAXBAR ? n++ : n - 1] = mode;
    return n;
}
#define BX(x) MulDiv(x, barDpi, 96)
#define BAR_W 156                                                       /* always the same width, so that the name fits: fewer languages get wider buttons */
#define BAR_HEAD 21                                                     /* the strip with the name; it is also the place to drag the bar */
#define BAR_H (BAR_HEAD + 29)
static int bar_x(int i, int n) { return BX(3) + (BX(BAR_W) - 2 * BX(3)) * i / n; }      /* left side of button i of n */
static void bar_place(int reset) {
    RECT w; int x, y, cx, cy, at[MAXBAR]; POINT p; MONITORINFO mi = {sizeof mi}; SystemParametersInfoW(SPI_GETWORKAREA, 0, &w, 0); p.x = w.right - 1; p.y = w.bottom - 1; barDpi = monitor_dpi(p);
    cx = BX(BAR_W); cy = BX(BAR_H); x = w.right - cx - BX(16); y = w.bottom - cy - BX(10);
    if (!reset) {                                                       /* BarB: the lower edge. Up to 1.2.1 it was BarY, the upper edge of a bar 30 high: the lower edge stays where it was, and on the right half of the screen the right edge */
        POINT q; q.x = reg_get(L"BarX", x); q.y = reg_get(L"BarB", reg_get(L"BarY", y + cy - BX(30)) + BX(30)) - 1;
        if (GetMonitorInfoW(MonitorFromPoint(q, MONITOR_DEFAULTTONULL), &mi)) { x = q.x; if (reg_get(L"BarB", -99999) == -99999 && x > (mi.rcMonitor.left + mi.rcMonitor.right) / 2) x -= cx - BX(16 + 42 * bar_items(at)); y = q.y + 1 - cy; if (x + cx > mi.rcMonitor.right) x = mi.rcMonitor.right - cx; if (y < mi.rcMonitor.top) y = mi.rcMonitor.top; }
    }
    SetWindowPos(barWnd, HWND_TOPMOST, x, y, cx, cy, SWP_NOACTIVATE | (reg_get(L"Bar", 1) ? SWP_SHOWWINDOW : SWP_HIDEWINDOW));
}
static void menu(int fromTray);
static void tray(DWORD what);
static int balloon;                                                     /* the next tray() call shows the note where the icon is */
#define BAR_X 20                                                        /* width of the close button at the right end of the strip */
static void show_bar(int on) {                                          /* closing only hides the bar: the program stays next to the clock, and the keyboard goes back to English */
    reg_set(L"Bar", on); bar_place(0); if (on) return;
    PostThreadMessageW(hookThread, T_MODE, EN, 0);
    if (!reg_get(L"TrayNote", 0)) { reg_set(L"TrayNote", 1); balloon = 1; tray(NIM_MODIFY); }
}
static LRESULT CALLBACK bar_proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    static POINT grab; static int drag, hot, down; RECT r; int at[MAXBAR], n = bar_items(at), onX; GetClientRect(h, &r); onX = GET_Y_LPARAM(lp) >= 0 && GET_Y_LPARAM(lp) < BX(BAR_HEAD) && GET_X_LPARAM(lp) >= r.right - BX(BAR_X) && GET_X_LPARAM(lp) < r.right;
    switch (m) {
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_ERASEBKGND: return 1;
    case WM_LBUTTONDOWN:
        if (onX) { down = 1; SetCapture(h); }
        else if (GET_Y_LPARAM(lp) < BX(BAR_HEAD)) { GetCursorPos(&grab); GetWindowRect(h, &r); grab.x -= r.left; grab.y -= r.top; drag = 1; SetCapture(h); }
        else { int i = 0; while (i < n - 1 && GET_X_LPARAM(lp) >= bar_x(i + 1, n)) i++; PostThreadMessageW(hookThread, T_MODE, at[i] == mode ? EN : at[i], 0); }
        return 0;
    case WM_MOUSEMOVE: if (drag) { POINT p; GetCursorPos(&p); SetWindowPos(h, 0, p.x - grab.x, p.y - grab.y, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE); }
        else if (hot != onX) { TRACKMOUSEEVENT t = {sizeof t, TME_LEAVE, h, 0}; hot = onX; InvalidateRect(h, 0, 0); TrackMouseEvent(&t); } return 0;
    case WM_MOUSELEAVE: hot = 0; InvalidateRect(h, 0, 0); return 0;
    case WM_CAPTURECHANGED: down = 0; return 0;
    case WM_LBUTTONUP: if (down) { down = 0; ReleaseCapture(); if (onX) { hot = 0; show_bar(0); } return 0; } if (drag) { drag = 0; ReleaseCapture(); GetWindowRect(h, &r); reg_set(L"BarX", r.left); reg_set(L"BarB", r.bottom); } return 0;
    case WM_RBUTTONUP: menu(0); return 0;
    case WM_SETCURSOR: { POINT p; GetCursorPos(&p); ScreenToClient(h, &p); SetCursor(LoadCursorW(0, p.y >= BX(BAR_HEAD) ? IDC_HAND : p.x >= r.right - BX(BAR_X) ? IDC_ARROW : IDC_SIZEALL)); return 1; }
    case WM_PAINT: {
        PAINTSTRUCT p; HDC s = BeginPaint(h, &p), d; HBITMAP b, ob; int i; HFONT f;
        GetClientRect(h, &r); d = CreateCompatibleDC(s); b = CreateCompatibleBitmap(s, r.right, r.bottom); ob = SelectObject(d, b);
        fill(d, 0, 0, r.right, r.bottom, RGB(170, 178, 192)); fill(d, 1, 1, r.right - 1, r.bottom - 1, RGB(255, 255, 255));
        fill(d, 1, 1, r.right - 1, BX(BAR_HEAD), RGB(238, 242, 250)); fill(d, 1, BX(BAR_HEAD) - 1, r.right - 1, BX(BAR_HEAD), RGB(214, 221, 234));
        { HICON ic = LoadImageW(inst, MAKEINTRESOURCEW(1), IMAGE_ICON, BX(14), BX(14), 0); DrawIconEx(d, BX(5), BX(3), ic, BX(14), BX(14), 0, 0, DI_NORMAL); DestroyIcon(ic); }
        f = font(L"Segoe UI", BX(12), 1); put(d, f, RGB(30, 50, 95), APP, BX(23), 0, r.right - BX(BAR_X), BX(BAR_HEAD) - 1, 0); SelectObject(d, GetStockObject(SYSTEM_FONT)); DeleteObject(f);
        {   /* the close button */
            int cx = r.right - BX(BAR_X) / 2 - 1, cy = BX(BAR_HEAD) / 2, a = BX(4); HPEN pen = CreatePen(PS_SOLID, BX(3) / 2 > 1 ? BX(3) / 2 : 1, hot ? RGB(255, 255, 255) : RGB(80, 92, 116)); HGDIOBJ op;
            if (hot) fill(d, r.right - BX(BAR_X), 1, r.right - 1, BX(BAR_HEAD) - 1, RGB(200, 48, 44));
            op = SelectObject(d, pen); MoveToEx(d, cx - a, cy - a, 0); LineTo(d, cx + a + 1, cy + a + 1); MoveToEx(d, cx + a, cy - a, 0); LineTo(d, cx - a - 1, cy + a + 1); SelectObject(d, op); DeleteObject(pen);
        }
        for (i = 0; i < n; i++) {
            int x = bar_x(i, n), x2 = bar_x(i + 1, n), t = BX(BAR_HEAD), l = at[i]; f = font(LANG[l].font, BX(LANG[l].barSize), !l);
            if (l == mode) fill(d, x + BX(1), t + BX(3), x2 - BX(1), r.bottom - BX(3), C_BLUE);
            put(d, f, l == mode ? RGB(255, 255, 255) : RGB(60, 70, 90), LANG[l].bar, x, t, x2, r.bottom, DT_CENTER); SelectObject(d, GetStockObject(SYSTEM_FONT)); DeleteObject(f);
        }
        BitBlt(s, 0, 0, r.right, r.bottom, d, 0, 0, SRCCOPY); SelectObject(d, ob); DeleteObject(b); DeleteDC(d); EndPaint(h, &p); return 0; }
    }
    return DefWindowProcW(h, m, wp, lp);
}
static HICON tray_icon(int m) {
    int z = GetSystemMetrics(SM_CXSMICON), x, y; HDC s = GetDC(0), d = CreateCompatibleDC(s); BITMAPINFO bi = {{sizeof bi.bmiHeader, z, -z, 1, 32}}; DWORD *px; HBITMAP c = CreateDIBSection(s, &bi, 0, (void **)&px, 0, 0), k = CreateBitmap(z, z, 1, 1, 0); ICONINFO ii = {1, 0, 0, k, c}; HICON r;
    HFONT f = font(LANG[m].font, m == SI ? z * 15 / 16 : z * 5 / 8, 1); HGDIOBJ o = SelectObject(d, c), of = SelectObject(d, f);
    fill(d, 0, 0, z, z, LANG[m].color); put(d, f, RGB(255, 255, 255), LANG[m].tray, 0, 0, z, z, DT_CENTER | DT_NOCLIP); GdiFlush();
    for (y = 0; y < z; y++) for (x = 0; x < z; x++) px[y * z + x] |= 0xFF000000;
    SelectObject(d, of); SelectObject(d, o); DeleteObject(f); r = CreateIconIndirect(&ii); DeleteObject(c); DeleteObject(k); DeleteDC(d); ReleaseDC(0, s); return r;
}
static void tray(DWORD what) {
    NOTIFYICONDATAW n = {sizeof n}; static HICON old; HICON i = what == NIM_DELETE ? 0 : tray_icon(mode);
    n.hWnd = mainWnd; n.uID = 1; n.uFlags = NIF_ICON | NIF_MESSAGE | NIF_TIP; n.uCallbackMessage = M_TRAY; n.hIcon = i;
    wsprintfW(n.szTip, mode == EN ? APP L": %s\nAlt + ` to change" : APP L": %s\nAlt + ` for English", LANG[mode].name);
    if (balloon && what == NIM_MODIFY) { balloon = 0; n.uFlags |= NIF_INFO; n.dwInfoFlags = NIIF_INFO; lstrcpyW(n.szInfoTitle, APP L" is still here"); lstrcpyW(n.szInfo, L"Click its icon next to the clock to open the bar again. You may have to click the small arrow first."); }
    if (!Shell_NotifyIconW(what, &n) && what == NIM_MODIFY) Shell_NotifyIconW(NIM_ADD, &n);
    if (old) DestroyIcon(old); old = i;
}
static int win_build(void) { typedef LONG(WINAPI * F)(OSVERSIONINFOW *); OSVERSIONINFOW v = {sizeof v}; F f = (F)(void *)GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "RtlGetVersion"); if (f) f(&v); return v.dwMajorVersion >= 10 ? v.dwBuildNumber : 0; }
/* the fonts of each language that Windows 10 and 11 keep as a free add-on (cap), and one font to know it by. Russian has all it needs */
static const struct { const wchar_t *font, *all, *cap; } ADDON[NLANG] = {{0}, {L"Iskoola Pota", L"Iskoola Pota", L"Sinh"}, {L"Latha", L"Latha, Vijaya", L"Taml"}, {L"Mangal", L"Mangal, Aparajita, Kokila", L"Deva"}, {L"Urdu Typesetting", L"Urdu Typesetting", L"Arab"},
    {L"Sakkal Majalla", L"Sakkal Majalla, Traditional Arabic", L"Arab"}, {L"Batang", L"Batang, Gulim, Dotum", L"Kore"}, {0}, {L"Meiryo", L"Meiryo, MS Mincho, Yu Mincho", L"Jpan"}};
static int font_missing(int l) { return ADDON[l].font && !has_font(ADDON[l].font); }
static int missing_fonts(void) { return (barMask >> SI & 1 && font_missing(SI)) || (barMask >> TA & 1 && font_missing(TA)); }      /* the other languages look right with the fonts Windows always has */
static void folder(wchar_t *p, const wchar_t *f) { GetModuleFileNameW(0, p, MAX_PATH); *(wcsrchr(p, '\\') + 1) = 0; lstrcatW(p, f); }
static void get_fonts(int mask) {                                      /* Windows downloads them from Microsoft; needs internet once and an administrator */
    wchar_t c[900], q[300] = L"", one[40]; int l; for (l = 1; l < NLANG; l++) if (mask >> l & 1 && ADDON[l].cap && !StrStrW(q, ADDON[l].cap)) { wsprintfW(one, L"%s'Language.Fonts.%s*'", q[0] ? L"," : L"", ADDON[l].cap); lstrcatW(q, one); }
    if (!q[0]) return;
    wsprintfW(c, L"-NoProfile -Command \"Write-Host 'Getting the fonts from Microsoft. This can take a few minutes. Please wait...'; foreach ($n in %s) { Get-WindowsCapability -Online -Name $n | Where-Object State -ne 'Installed' | Add-WindowsCapability -Online }; Read-Host 'Finished. Press Enter'\"", q);
    ShellExecuteW(0, L"runas", L"powershell.exe", c, 0, SW_SHOW);
}
/* ---- updates: a separate small program does them (updater/); this program itself never goes online ---- */
#define UPD L"Software\\OFFICE 360 Update"
static void updater(wchar_t *p) { SHGetFolderPathW(0, CSIDL_LOCAL_APPDATA, 0, 0, p); lstrcatW(p, L"\\Programs\\OFFICE 360 Update\\OFFICE360Update.exe"); }
static void run_updater(const wchar_t *how) { wchar_t p[MAX_PATH]; if (MANAGED_PC) return; updater(p); if (PathFileExistsW(p)) ShellExecuteW(0, L"open", p, how, 0, SW_SHOW); else if (!lstrcmpW(how, L"/now")) ShellExecuteW(0, L"open", L"https://office.keshbusinesshub.com/#updates", 0, 0, SW_SHOW); }
static int auto_update(void) { DWORD v, n = 4; return RegGetValueW(HKEY_CURRENT_USER, UPD, L"Auto", RRF_RT_REG_DWORD, 0, &v, &n) || v; }
static int autostart(void) { if (MANAGED_PC) return !reg_get(L"NoStart", 0);      /* all users have it in HKLM: one user can only say no */
    return !RegGetValueW(HKEY_CURRENT_USER, RUN, APP, RRF_RT_REG_SZ, 0, 0, 0); }
static void set_autostart(int on) { wchar_t p[MAX_PATH], q[MAX_PATH + 20]; if (MANAGED_PC) { reg_set(L"NoStart", !on); return; } GetModuleFileNameW(0, p, MAX_PATH); wsprintfW(q, L"\"%s\" /start", p); if (on) reg_str(RUN, APP, q); else RegDeleteKeyValueW(HKEY_CURRENT_USER, RUN, APP); }

/* ---- Settings and About: one small window, one at a time ---- */
enum { D_SETTINGS = 1, D_ABOUT, D_FONTS, ID_LANG = 100, ID_BAR = 200, ID_START, ID_SITE, ID_HELP, ID_AUTO, ID_UPD, ID_GET, ID_WEB, ID_FONT = 300 };
static HWND dlg; static HFONT dText, dBold, dBig, dSmall; static int dDpi;
#define DX(x) MulDiv(x, dDpi, 96)
static HWND ctl(const wchar_t *cls, const wchar_t *t, DWORD style, int id, int x, int y, int w, int h, HFONT f) {
    HWND c = CreateWindowExW(0, cls, t, WS_CHILD | WS_VISIBLE | style, x, y, w, h, dlg, (HMENU)(INT_PTR)id, inst, 0); SendMessageW(c, WM_SETFONT, (WPARAM)f, 0); return c;
}
static int label(const wchar_t *t, HFONT f, int x, int y, int w) {     /* returns where the next line begins */
    HDC d = GetDC(dlg); HGDIOBJ o = SelectObject(d, f); RECT r = {0, 0, w, 0}; DrawTextW(d, t, -1, &r, DT_CALCRECT | DT_WORDBREAK | DT_NOPREFIX); SelectObject(d, o); ReleaseDC(dlg, d);
    ctl(L"STATIC", t, SS_NOPREFIX, 0, x, y, w, r.bottom + 2, f); return y + r.bottom;
}
static void three(void) {                                               /* three are ticked: the others wait; the last one cannot be taken away */
    int l, n = 0; for (l = 0; l < NLANG; l++) n += IsDlgButtonChecked(dlg, ID_LANG + l);
    for (l = 0; l < NLANG; l++) { int on = IsDlgButtonChecked(dlg, ID_LANG + l); EnableWindow(GetDlgItem(dlg, ID_LANG + l), on ? n > 1 : n < MAXBAR); }
}
static LRESULT CALLBACK dlg_proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    if (m == WM_CTLCOLORSTATIC || m == WM_CTLCOLORBTN) { SetBkColor((HDC)wp, RGB(255, 255, 255)); if ((HFONT)SendMessageW((HWND)lp, WM_GETFONT, 0, 0) == dSmall) SetTextColor((HDC)wp, RGB(90, 101, 119)); return (LRESULT)GetStockObject(WHITE_BRUSH); }
    if (m == WM_COMMAND) {
        int id = LOWORD(wp), l, v = 0;
        if (id >= ID_LANG && id < ID_LANG + NLANG) three();
        if (id == IDOK && GetDlgItem(h, ID_BAR)) {
            for (l = 0; l < NLANG; l++) if (IsDlgButtonChecked(h, ID_LANG + l)) v |= 1 << l;
            barMask = v; reg_set(L"Languages", v); reg_set(L"Bar", IsDlgButtonChecked(h, ID_BAR)); if (!portable) { DWORD a = IsDlgButtonChecked(h, ID_AUTO); set_autostart(IsDlgButtonChecked(h, ID_START)); if (!MANAGED_PC) RegSetKeyValueW(HKEY_CURRENT_USER, UPD, L"Auto", REG_DWORD, &a, 4); } bar_place(0); InvalidateRect(barWnd, 0, 0);
        }
        if (id == ID_GET) { for (l = 1; l < NLANG; l++) if (IsDlgButtonChecked(h, ID_FONT + l)) v |= 1 << l; if (!v) return 0; get_fonts(v); }
        if (id == ID_WEB) ShellExecuteW(0, L"open", L"https://office.keshbusinesshub.com/fonts.html", 0, 0, SW_SHOW);
        if (id == ID_UPD) run_updater(L"/now");
        if (id == IDOK || id == IDCANCEL || id == ID_GET || id == ID_WEB || id == ID_UPD) DestroyWindow(h);
        return 0;
    }
    if (m == WM_NOTIFY && (((NMHDR *)lp)->code == NM_CLICK || ((NMHDR *)lp)->code == NM_RETURN)) {
        if (((NMHDR *)lp)->idFrom == ID_SITE) ShellExecuteW(0, L"open", L"https://keshbusinesshub.com/", 0, 0, SW_SHOW);
        if (((NMHDR *)lp)->idFrom == ID_HELP) ShellExecuteW(0, L"open", L"https://office.keshbusinesshub.com/", 0, 0, SW_SHOW);
        return 0;
    }
    if (m == WM_DESTROY) { dlg = 0; return 0; }
    return DefWindowProcW(h, m, wp, lp);
}
static void open_dlg(int kind) {
    static int was; INITCOMMONCONTROLSEX ic = {sizeof ic, ICC_LINK_CLASS | ICC_STANDARD_CLASSES}; MONITORINFO mi = {sizeof mi}; POINT p; RECT r, c; int y, w, l, x; HWND ok;
    if (dlg && was == kind) { SetForegroundWindow(dlg); return; }
    if (dlg) DestroyWindow(dlg);
    was = kind; InitCommonControlsEx(&ic); GetCursorPos(&p); GetMonitorInfoW(MonitorFromPoint(p, MONITOR_DEFAULTTONEAREST), &mi);
    if (dText) { DeleteObject(dText); DeleteObject(dBold); DeleteObject(dBig); DeleteObject(dSmall); }
    dDpi = monitor_dpi(p); dText = font(L"Segoe UI", DX(14), 0); dBold = font(L"Segoe UI", DX(15), 1); dBig = font(L"Segoe UI", DX(21), 1); dSmall = font(L"Segoe UI", DX(12), 0);
    dlg = CreateWindowExW(WS_EX_DLGMODALFRAME | WS_EX_TOPMOST, CLS(L"Dialog"), kind == D_ABOUT ? L"About " APP : kind == D_FONTS ? L"Get fonts" : APP L" Settings", WS_POPUP | WS_CAPTION | WS_SYSMENU | WS_CLIPCHILDREN, mi.rcWork.left, mi.rcWork.top, 100, 100, 0, 0, inst, 0);
    w = DX(kind == D_ABOUT ? 470 : kind == D_FONTS ? 500 : 420); x = DX(24); y = DX(20);
    if (kind == D_ABOUT) {
        SendMessageW(ctl(L"STATIC", 0, SS_ICON | SS_REALSIZECONTROL, 0, x, y, DX(48), DX(48), 0), STM_SETICON, (WPARAM)LoadImageW(inst, MAKEINTRESOURCEW(1), IMAGE_ICON, DX(48), DX(48), LR_SHARED), 0);
        label(APP, dBig, DX(86), y - DX(2), w - DX(110)); label(L"Version " VERSION, dSmall, DX(86), y + DX(29), w - DX(110)); y += DX(62);
        y = label(L"Type Sinhala, Tamil, Hindi, Urdu, Arabic, Korean, Russian and Japanese with English letters, in every Windows program. It is free, typing works without internet, and what you type stays on your computer.", dText, x, y, w - 2 * x) + DX(18);
        y = label(MAKER, dBold, x, y, w - 2 * x) + DX(5);
        y = label(L"We are an AI studio serving businesses worldwide. We design and build custom AI solutions that handle the repetitive work: AI chatbots and WhatsApp agents, voice and call agents, business automation, document and data tools, and web applications. We also offer AI consulting and training for teams.", dText, x, y, w - 2 * x) + DX(8);
        y = label(L"Our own products: OFFICE 360, Agent Kesh, Joblio and KeshPOS.", dText, x, y, w - 2 * x) + DX(12);
        ctl(L"SysLink", L"<a>keshbusinesshub.com</a>", WS_TABSTOP, ID_SITE, x, y, w - 2 * x, DX(20), dText); y += DX(23);
        ctl(L"SysLink", L"Help desk and fonts: <a>office.keshbusinesshub.com</a>", WS_TABSTOP, ID_HELP, x, y, w - 2 * x, DX(20), dText); y += DX(32);
        y = label(L"\x00A9 2026 Kesh Business Hub LLC. Word lists: FrequencyWords by Hermit Dave (from OpenSubtitles), CC BY-SA 4.0, changed. Japanese: Mozc, \x00A9 Google Inc., with IPAdic, \x00A9 Nara Institute of Science and Technology, made smaller. Licences: see How to type.", dSmall, x, y, w - 2 * x) + DX(16);
        if (!MANAGED_PC) ctl(L"BUTTON", L"Update now", WS_TABSTOP, ID_UPD, x, y, DX(110), DX(30), dText); ok = ctl(L"BUTTON", L"Close", WS_TABSTOP | BS_DEFPUSHBUTTON, IDOK, w - x - DX(92), y, DX(92), DX(30), dText);
    } else if (kind == D_FONTS) {
        int need = 0, win10 = win_build() != 0; y = label(L"Fonts for your languages", dBold, x, y, w - 2 * x) + DX(3);
        y = label(win10 ? L"You can already read and type every language. These are more fonts, free from Microsoft. Windows asks for permission and needs internet once." : L"Windows 7 and 8 already have most of these fonts. Our website has free fonts for every language.", dSmall, x, y, w - 2 * x) + DX(12);
        for (l = 1; l < NLANG; l++) {
            wchar_t t[160]; int miss = font_missing(l); wsprintfW(t, L"%s: %s", LANG[l].name, !ADDON[l].font ? L"nothing more needed" : ADDON[l].all); if (ADDON[l].font && !miss) lstrcatW(t, L" (you have it)");
            ctl(L"BUTTON", t, WS_TABSTOP | BS_AUTOCHECKBOX, ID_FONT + l, x, y, w - 2 * x, DX(26), dText); miss = miss && win10; EnableWindow(GetDlgItem(dlg, ID_FONT + l), miss); if (miss) need = 1; CheckDlgButton(dlg, ID_FONT + l, miss && barMask >> l & 1); y += DX(28);
        }
        y += DX(14); ctl(L"BUTTON", L"Get the ticked fonts", WS_TABSTOP, ID_GET, x, y, DX(156), DX(30), dText); EnableWindow(GetDlgItem(dlg, ID_GET), need);
        ctl(L"BUTTON", L"Fonts on our website", WS_TABSTOP, ID_WEB, x + DX(166), y, DX(166), DX(30), dText); ok = ctl(L"BUTTON", L"Close", WS_TABSTOP | BS_DEFPUSHBUTTON, IDCANCEL, w - x - DX(92), y, DX(92), DX(30), dText);
    } else {
        y = label(L"Languages on the bar", dBold, x, y, w - 2 * x) + DX(3);
        y = label(L"Choose up to 3. All languages are always in the menu: right-click the bar.", dSmall, x, y, w - 2 * x) + DX(12);
        for (l = 0; l < NLANG; l++) { ctl(L"BUTTON", LANG[l].menu, WS_TABSTOP | BS_AUTOCHECKBOX, ID_LANG + l, x + (l % 2) * DX(186), y + l / 2 * DX(32), DX(180), DX(28), dText); CheckDlgButton(dlg, ID_LANG + l, barMask >> l & 1); }
        y += (NLANG + 1) / 2 * DX(32) + DX(14); three();
        ctl(L"BUTTON", L"Show the language bar", WS_TABSTOP | BS_AUTOCHECKBOX, ID_BAR, x, y, w - 2 * x, DX(26), dText); CheckDlgButton(dlg, ID_BAR, reg_get(L"Bar", 1) != 0); y += DX(30);
        ctl(L"BUTTON", L"Start with Windows", WS_TABSTOP | BS_AUTOCHECKBOX, ID_START, x, y, w - 2 * x, DX(26), dText); CheckDlgButton(dlg, ID_START, !portable && autostart()); EnableWindow(GetDlgItem(dlg, ID_START), !portable); y += DX(30);
        ctl(L"BUTTON", L"Look for updates automatically", WS_TABSTOP | BS_AUTOCHECKBOX, ID_AUTO, x, y, w - 2 * x, DX(26), dText); CheckDlgButton(dlg, ID_AUTO, !portable && !MANAGED_PC && auto_update()); EnableWindow(GetDlgItem(dlg, ID_AUTO), !portable && !MANAGED_PC); y += DX(42);
        ok = ctl(L"BUTTON", L"OK", WS_TABSTOP | BS_DEFPUSHBUTTON, IDOK, w - x - DX(192), y, DX(92), DX(30), dText); ctl(L"BUTTON", L"Cancel", WS_TABSTOP, IDCANCEL, w - x - DX(92), y, DX(92), DX(30), dText);
    }
    GetWindowRect(dlg, &r); GetClientRect(dlg, &c); w += r.right - r.left - c.right; y += DX(50) + r.bottom - r.top - c.bottom;
    SetWindowPos(dlg, 0, (mi.rcWork.left + mi.rcWork.right - w) / 2, (mi.rcWork.top + mi.rcWork.bottom - y) / 2, w, y, SWP_NOZORDER | SWP_SHOWWINDOW); SetForegroundWindow(dlg); SetFocus(ok);
}
static void menu(int fromTray) {
    HMENU m = CreatePopupMenu(); POINT p; int c, l; wchar_t f[MAX_PATH];
    for (l = 0; l < NLANG; l++) AppendMenuW(m, mode == l ? MF_CHECKED : 0, ID_LANG + l, LANG[l].menu); AppendMenuW(m, MF_SEPARATOR, 0, 0);
    AppendMenuW(m, 0, 4, L"How to type"); AppendMenuW(m, 0, 5, L"Get fonts...");
    AppendMenuW(m, 0, 8, L"Forget the words I picked"); AppendMenuW(m, 0, 6, L"Settings..."); if (!MANAGED_PC) AppendMenuW(m, 0, 10, L"Update now..."); AppendMenuW(m, 0, 7, L"About"); AppendMenuW(m, MF_SEPARATOR, 0, 0); AppendMenuW(m, 0, 11, reg_get(L"Bar", 1) ? L"Close the bar" : L"Open the bar"); if (fromTray) AppendMenuW(m, 0, 9, L"Exit");      /* the bar only closes to the tray: Exit takes the icon away too */
    GetCursorPos(&p); SetForegroundWindow(mainWnd); c = TrackPopupMenu(m, TPM_RETURNCMD | TPM_RIGHTBUTTON, p.x, p.y, 0, mainWnd, 0); DestroyMenu(m);
    if (c >= ID_LANG) PostThreadMessageW(hookThread, T_MODE, c - ID_LANG, 0);
    if (c == 4) { folder(f, L"help.html"); ShellExecuteW(0, L"open", f, 0, 0, SW_SHOW); }
    if (c == 5) open_dlg(D_FONTS);
    if (c == 10) run_updater(L"/now");
    if (c == 6) open_dlg(D_SETTINGS);
    if (c == 7) open_dlg(D_ABOUT);
    if (c == 8 && MessageBoxW(0, L"Forget all the words you picked from the list?", APP, MB_YESNO | MB_ICONQUESTION | MB_SETFOREGROUND) == IDYES) { learn_path(f); DeleteFileW(f); PostThreadMessageW(hookThread, T_FORGET, 0, 0); }
    if (c == 11) show_bar(!reg_get(L"Bar", 1));
    if (c == 9) DestroyWindow(mainWnd);
}
static LRESULT CALLBACK main_proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case M_SHOW:
        EnterCriticalSection(&cs); LeaveCriticalSection(&cs);
        if (!wasShown) { wasShown = 1; find_caret(shown.fg); fonts(monitor_dpi(caret)); SetTimer(h, 1, 200, 0); }
        if (wasShown) place(); return 0;
    case M_HIDE: wasShown = 0; KillTimer(h, 1); ShowWindow(popWnd, SW_HIDE); return 0;
    case WM_TIMER: if (wp == 2) { run_updater(L"/check"); return 0; } if (GetForegroundWindow() != shown.fg) PostThreadMessageW(hookThread, T_CANCEL, 0, 0); return 0;
    case M_MODE: bar_place(0); InvalidateRect(barWnd, 0, 0); tray(NIM_MODIFY); reg_set(L"Language", lastMode); return 0;
    case M_LEARN: learn_save((Learned *)lp); free((void *)lp); return 0;
    case M_TRAY: if (lp == WM_LBUTTONUP && !reg_get(L"Bar", 1)) show_bar(1); else if (lp == WM_LBUTTONUP) { int at[MAXBAR], n = bar_items(at), i; for (i = 0; i < n && at[i] != mode; i++); PostThreadMessageW(hookThread, T_MODE, at[(i + 1) % n], 0); } if (lp == WM_RBUTTONUP) menu(1); return 0;
    case M_BAR: show_bar(1); return 0;
    case M_OPEN: open_dlg(wp == D_ABOUT || wp == D_FONTS ? wp : D_SETTINGS); return 0;              /* for live_test.py */
    case WM_DISPLAYCHANGE: case WM_SETTINGCHANGE: bar_place(0); return 0;
    case WM_DESTROY: tray(NIM_DELETE); PostThreadMessageW(hookThread, WM_QUIT, 0, 0); PostQuitMessage(0); return 0;
    }
    if (m == taskbarMsg && m) { tray(NIM_ADD); return 0; }
    return DefWindowProcW(h, m, wp, lp);
}

/* ---- setup ---- */
static void close_running(void) {
    HWND h = FindWindowW(L"O360TypingMain", 0); DWORD id; HANDLE p; if (!h) return;
    GetWindowThreadProcessId(h, &id); p = OpenProcess(SYNCHRONIZE, 0, id); PostMessageW(h, WM_CLOSE, 0, 0); if (p) { WaitForSingleObject(p, 5000); CloseHandle(p); }
}
static void target(wchar_t *p, const wchar_t *f) { SHGetFolderPathW(0, CSIDL_LOCAL_APPDATA, 0, 0, p); lstrcatW(p, L"\\Programs\\" APP L"\\"); lstrcatW(p, f); }
static void links(wchar_t *a, wchar_t *b) { SHGetFolderPathW(0, CSIDL_PROGRAMS, 0, 0, a); lstrcatW(a, L"\\" APP L".lnk"); SHGetFolderPathW(0, CSIDL_DESKTOPDIRECTORY, 0, 0, b); lstrcatW(b, L"\\" APP L".lnk"); }
static void link_to(const wchar_t *exe, const wchar_t *at) {
    IShellLinkW *l; IPersistFile *f; if (FAILED(CoCreateInstance(&CLSID_ShellLink, 0, CLSCTX_INPROC_SERVER, &IID_IShellLinkW, (void **)&l))) return;
    IShellLinkW_SetPath(l, exe); IShellLinkW_SetDescription(l, L"Type Sinhala, Tamil, Hindi and more with English letters");
    if (SUCCEEDED(IShellLinkW_QueryInterface(l, &IID_IPersistFile, (void **)&f))) { IPersistFile_Save(f, at, TRUE); IPersistFile_Release(f); } IShellLinkW_Release(l);
}
static const void *resource(int id, int *n) { HRSRC r = FindResourceW(0, MAKEINTRESOURCEW(id), RT_RCDATA); *n = SizeofResource(0, r); return LockResource(LoadResource(0, r)); }
static void add_updater(void) {
    wchar_t p[MAX_PATH], c[MAX_PATH + 20], sys[MAX_PATH]; int n; DWORD w = 0; const void *b = resource(4, &n); HANDLE h; STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi;
    target(p, L"update-setup.exe"); h = CreateFileW(p, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0); if (h == INVALID_HANDLE_VALUE) return; WriteFile(h, b, n, &w, 0); CloseHandle(h);
    GetSystemDirectoryW(sys, MAX_PATH); wsprintfW(c, L"\"%s\" /install", p); if (w == (DWORD)n && CreateProcessW(0, c, 0, 0, 0, 0, 0, sys, &si, &pi)) { WaitForSingleObject(pi.hProcess, 20000); CloseHandle(pi.hProcess); CloseHandle(pi.hThread); }
    for (n = 0; n < 10 && !DeleteFileW(p); n++) Sleep(200);
}
static int install(int quiet, int update) {                             /* update: what the user took away (icons, start with Windows) stays away */
    wchar_t me[MAX_PATH], exe[MAX_PATH], p[MAX_PATH], a[MAX_PATH], b[MAX_PATH], q[MAX_PATH + 40]; HANDLE h; DWORD n; int size, i; const void *html; DWORD one = 1, kb;
    if (!quiet && MessageBoxW(0, L"Install OFFICE 360 Typing on this PC?\n\nType Sinhala, Tamil, Hindi, Urdu, Arabic, Korean, Russian and Japanese with English letters in OFFICE 360, Microsoft Office and other programs. Works without internet. No administrator rights needed.", APP L" Setup", MB_YESNO | MB_ICONQUESTION) != IDYES) return 2;
    close_running(); GetModuleFileNameW(0, me, MAX_PATH); target(p, L""); SHCreateDirectoryExW(0, p, 0); target(exe, EXE);
    for (i = 0; i < 20 && !CopyFileW(me, exe, FALSE); i++) Sleep(250);
    if (i == 20) { if (!quiet) MessageBoxW(0, L"The program could not be copied. Close OFFICE 360 Typing and run the setup again.", APP L" Setup", MB_ICONERROR); return 1; }
    { wchar_t z[MAX_PATH + 20]; lstrcpyW(z, exe); lstrcatW(z, L":Zone.Identifier"); DeleteFileW(z); }
    html = resource(3, &size); target(p, L"help.html"); h = CreateFileW(p, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0); if (h != INVALID_HANDLE_VALUE) { WriteFile(h, html, size, &n, 0); CloseHandle(h); }
    links(a, b); if (!update || PathFileExistsW(a)) link_to(exe, a); if (!update || PathFileExistsW(b)) link_to(exe, b);
    wsprintfW(q, L"\"%s\" /start", exe); if (!update || autostart()) reg_str(RUN, APP, q);
    reg_str(UNINST, L"DisplayName", APP); reg_str(UNINST, L"DisplayVersion", VERSION); reg_str(UNINST, L"Publisher", MAKER); reg_str(UNINST, L"DisplayIcon", exe);
    wsprintfW(q, L"\"%s\" /uninstall", exe); reg_str(UNINST, L"UninstallString", q); lstrcatW(q, L" /S"); reg_str(UNINST, L"QuietUninstallString", q);
    RegSetKeyValueW(HKEY_CURRENT_USER, UNINST, L"NoModify", REG_DWORD, &one, 4); RegSetKeyValueW(HKEY_CURRENT_USER, UNINST, L"NoRepair", REG_DWORD, &one, 4); kb = 8000; RegSetKeyValueW(HKEY_CURRENT_USER, UNINST, L"EstimatedSize", REG_DWORD, &kb, 4);
    add_updater(); ShellExecuteW(0, L"open", exe, quiet ? L"/start" : L"/first", 0, SW_SHOW); return 0;
}
static int uninstall(int quiet) {
    wchar_t p[MAX_PATH], a[MAX_PATH], b[MAX_PATH], exe[MAX_PATH], c[1200], sys[MAX_PATH]; STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi;
    if (!quiet && MessageBoxW(0, L"Remove OFFICE 360 Typing from this PC?\n\nYour documents are not touched.", APP, MB_YESNO | MB_ICONQUESTION) != IDYES) return 2;
    close_running(); links(a, b); DeleteFileW(a); DeleteFileW(b); RegDeleteKeyValueW(HKEY_CURRENT_USER, RUN, APP); RegDeleteKeyW(HKEY_CURRENT_USER, UNINST); RegDeleteKeyW(HKEY_CURRENT_USER, REG); run_updater(L"/tidy");
    learn_path(p); DeleteFileW(p); *wcsrchr(p, '\\') = 0; RemoveDirectoryW(p); target(p, L"help.html"); DeleteFileW(p); target(exe, EXE); target(p, L""); p[lstrlenW(p) - 1] = 0;
    if (!quiet) MessageBoxW(0, L"OFFICE 360 Typing was removed.", APP, MB_ICONINFORMATION);
    GetSystemDirectoryW(sys, MAX_PATH); SetCurrentDirectoryW(sys);       /* a running file cannot delete itself: cmd does it two seconds later, only this file and its empty folder */
    wsprintfW(c, L"\"%s\\cmd.exe\" /d /c ping -n 3 127.0.0.1 >nul & del /f /q \"%s\" & rd \"%s\"", sys, exe, p);
    if (CreateProcessW(0, c, 0, 0, 0, CREATE_NO_WINDOW, 0, 0, &si, &pi)) CloseHandle(pi.hProcess), CloseHandle(pi.hThread);
    return 0;
}

int WINAPI WinMain(HINSTANCE hi, HINSTANCE pr, LPSTR cl, int sh) {
    WNDCLASSW c = {0}; MSG m; HANDLE ready; wchar_t me[MAX_PATH], t[MAX_PATH]; const wchar_t *cmd = GetCommandLineW(); int quiet = StrStrIW(cmd, L" /S") && !StrStrIW(cmd, L" /start");
    portable = StrStrIW(cmd, L" /portable") != 0;
    inst = hi; CoInitializeEx(0, COINIT_APARTMENTTHREADED);
    if (!MANAGED_PC && StrStrIW(cmd, L" /uninstall")) return uninstall(StrStrIW(StrStrIW(cmd, L" /uninstall") + 1, L" /S") != 0);
    GetModuleFileNameW(0, me, MAX_PATH); target(t, EXE);
    if (MANAGED_PC && StrStrIW(cmd, L" /start") && !autostart()) return 0;
    if (!MANAGED_PC && !portable && lstrcmpiW(me, t)) return install(quiet, StrStrIW(cmd, L" /update") != 0);
    CreateMutexW(0, 0, CLS(L"")); if (GetLastError() == ERROR_ALREADY_EXISTS) { HWND w = StrStrIW(cmd, L" /start") ? 0 : FindWindowW(CLS(L"Main"), 0); if (w) PostMessageW(w, M_BAR, 0, 0); return 0; }
    if (!StrStrIW(cmd, L" /start")) reg_set(L"Bar", 1);                  /* started by hand: the bar is open. With Windows: as it was */
    { int l; for (l = 1; l < NLANG; l++) { if (l != JA) DATA[l] = resource(10 + l, &DSIZE[l]); if (LANG[l].font2 && !has_font(LANG[l].font)) LANG[l].font = LANG[l].font2; } } engine_init(); learned = calloc(MAXLEARN, sizeof *learned); learn_load(); InitializeCriticalSection(&cs);
    lastMode = reg_get(L"Language", SI); if (lastMode < 1 || lastMode >= NLANG) lastMode = SI;
    { int v = reg_get(L"Languages", barMask) & ((1 << NLANG) - 1); if (v) barMask = v; }
    taskbarMsg = RegisterWindowMessageW(L"TaskbarCreated");
    c.hInstance = hi; c.hCursor = LoadCursorW(0, IDC_ARROW); c.hIcon = LoadIconW(hi, MAKEINTRESOURCEW(1));
    c.lpfnWndProc = main_proc; c.lpszClassName = CLS(L"Main"); RegisterClassW(&c); c.style = CS_DROPSHADOW; c.lpfnWndProc = pop_proc; c.lpszClassName = CLS(L"Popup"); RegisterClassW(&c); c.style = 0; c.lpfnWndProc = bar_proc; c.lpszClassName = CLS(L"Bar"); RegisterClassW(&c);
    c.lpfnWndProc = dlg_proc; c.hbrBackground = GetStockObject(WHITE_BRUSH); c.lpszClassName = CLS(L"Dialog"); RegisterClassW(&c);
    mainWnd = CreateWindowExW(WS_EX_TOOLWINDOW, CLS(L"Main"), APP, WS_POPUP, 0, 0, 0, 0, 0, 0, hi, 0);
    popWnd = CreateWindowExW(WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_TOOLWINDOW, CLS(L"Popup"), APP, WS_POPUP, 0, 0, 10, 10, 0, 0, hi, 0);
    barWnd = CreateWindowExW(WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_TOOLWINDOW, CLS(L"Bar"), APP, WS_POPUP, 0, 0, 10, 10, 0, 0, hi, 0);
    if (!portable && !MANAGED_PC) SetTimer(mainWnd, 2, 6 * 3600 * 1000, 0);                   /* PCs that are never switched off: the updater itself looks at most once in 20 hours */
    bar_place(0); tray(NIM_ADD); ready = CreateEventW(0, 0, 0, 0); CloseHandle(CreateThread(0, 0, hook_main, ready, 0, &hookThread)); WaitForSingleObject(ready, 5000);
    if (!keyHook) { MessageBoxW(0, L"The keyboard could not be reached. Restart the PC and try again.", APP, MB_ICONERROR); return 1; }
    if (StrStrIW(cmd, L" /first")) {
        folder(t, L"help.html"); ShellExecuteW(0, L"open", t, 0, 0, SW_SHOW);
        if (missing_fonts() && win_build()) open_dlg(D_FONTS);
    }
    while (GetMessageW(&m, 0, 0, 0) > 0) if (!dlg || !IsDialogMessageW(dlg, &m)) { TranslateMessage(&m); DispatchMessageW(&m); }
    return 0;
}
