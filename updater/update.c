/* OFFICE360Update.exe: looks for new versions of OFFICE 360 (with Kesh Ultimate Suite) and OFFICE 360 Typing and installs them.
   It is the only part that goes online, and it talks only to HOST.
   Counting (since 1.1.0): once a day it also sends a random number made for this PC, the versions of our programs and of Windows; never a
   name, a file or a real machine number. This starts only after the welcome window has told the user, and a tick in both windows turns it off.
   Name and email are sent only when the user writes them in the welcome window and clicks Send.
   /update/latest on the website is one small file: 384 bytes of signature (RSA-3072, SHA-256), then the text below. The private key is
   not on the website, so a changed file is refused, even when somebody takes over the website. The text names each setup with size and SHA-256.
       O360UPDATE 1
       office 10.0.2 331964156 <sha256> <file>
       patch 10.0.1 10.0.2 512000 <sha256> <file>       (from, to: only the changed files, for people who have "from")
       typing 1.3.0 7400000 <sha256> <file>
       news What is new, in one line
   No option or /now: show the window and look now.  /check: quiet, at most once in 20 hours; a window comes only when an update is ready.
   /hello: the welcome window, once.  /install: copy to its own folder and start with Windows.  /tidy: remove itself when neither product is installed any more. */
#define _WIN32_WINNT 0x0601
#define COBJMACROS
#include <windows.h>
#include <winhttp.h>
#include <bcrypt.h>
#include <commctrl.h>
#include <shellapi.h>
#include <shlobj.h>
#include <shlwapi.h>
#include <stdio.h>
#include "key.h"
#ifdef O360_TEST                                                         /* updater_test.py: own server, key, folder and registry names; never in a release */
#define HOST L"127.0.0.1"
#define PORT O360_TEST
#define SECURE 0
#define PAUSE 50
#define APP L"OFFICE 360 Update Test"
#define P_OFFICE L"OFFICE 360 UpTest"
#define P_TYPING L"OFFICE 360 Typing UpTest"
#define SCHEME L"office360-uptest"
#else
#define HOST L"office.keshbusinesshub.com"
#define PORT 443
#define SECURE 1
#define PAUSE 2000                                                       /* before the next try, longer each time */
#define APP L"OFFICE 360 Update"
#define P_OFFICE L"OFFICE 360"
#define P_TYPING L"OFFICE 360 Typing"
#define SCHEME L"office360-update"
#endif
#define EXE L"OFFICE360Update.exe"
#define OWN "1.1.0"
#define HELLO APP L" Welcome"
#define MAKER L"Kesh Business Hub LLC"
#define REG L"Software\\" APP
#define RUN L"Software\\Microsoft\\Windows\\CurrentVersion\\Run"
#define UNINST L"Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\"
#define SIG 384
enum { S_LOOK, S_NONE, S_READY, S_LOAD, S_INSTALL, S_DONE, S_BAD, S_OPEN, S_ASK };    /* ASK: an update exists, but the connection costs money, so nothing is loaded yet */
enum { B_MAIN = 1, B_CLOSE, B_AUTO, B_COUNT, B_NAME, B_MAIL, B_NEWS, B_PRIV };
enum { M_STATE = WM_APP + 1 };
typedef struct { wchar_t to[24], file[100]; ULONGLONG size; BYTE sum[32]; } Item;
static struct { const wchar_t *key, *title; Item full, patch; int want, hasPatch, usePatch; wchar_t have[24], path[MAX_PATH]; } P[2] = {
    {P_OFFICE, L"OFFICE 360 and Kesh Ultimate Suite"}, {P_TYPING, L"OFFICE 360 Typing"}};
static wchar_t news[400], why[300], dir[MAX_PATH]; static volatile ULONGLONG got, all; static volatile LONG stop; static int state, quiet, dpi = 96, shown, go;
static HWND win, big, text, bar, mainB, closeB, tick, countT; static HANDLE worker; static HFONT f1, f2; static HINSTANCE inst;
#define X(v) MulDiv(v, dpi, 96)

/* ---- small things ---- */
static int reg_get(const wchar_t *n, int d) { DWORD v, s = 4; return RegGetValueW(HKEY_CURRENT_USER, REG, n, RRF_RT_REG_DWORD, 0, &v, &s) ? d : (int)v; }
static void reg_set(const wchar_t *n, DWORD v) { RegSetKeyValueW(HKEY_CURRENT_USER, REG, n, REG_DWORD, &v, 4); }
static void reg_str(const wchar_t *k, const wchar_t *n, const wchar_t *v) { RegSetKeyValueW(HKEY_CURRENT_USER, k, n, REG_SZ, v, (lstrlenW(v) + 1) * 2); }
static DWORD minutes(void) { FILETIME f; ULARGE_INTEGER u; GetSystemTimeAsFileTime(&f); u.LowPart = f.dwLowDateTime; u.HighPart = f.dwHighDateTime; return (DWORD)(u.QuadPart / 600000000ULL); }
static int installed(int p, wchar_t *v) { wchar_t k[200]; DWORD s = 48; lstrcpyW(k, UNINST); lstrcatW(k, P[p].key); v[0] = 0; return !RegGetValueW(HKEY_CURRENT_USER, k, L"DisplayVersion", RRF_RT_REG_SZ, 0, v, &s) && v[0]; }
static int newer(const wchar_t *a, const wchar_t *b) {                  /* 10.0.10 is newer than 10.0.9 */
    int i; for (i = 0; i < 4; i++) { int x = StrToIntW(a), y = StrToIntW(b); if (x != y) return x > y; a = StrChrW(a, '.'); b = StrChrW(b, '.'); a = a ? a + 1 : L"0"; b = b ? b + 1 : L"0"; } return 0;
}
static void home(wchar_t *p, const wchar_t *f) { SHGetFolderPathW(0, CSIDL_LOCAL_APPDATA, 0, 0, p); lstrcatW(p, L"\\Programs\\" APP L"\\"); lstrcatW(p, f); }

/* ---- checking ---- */
typedef struct { BCRYPT_ALG_HANDLE a; BCRYPT_HASH_HANDLE h; } Sum;
static int sum_start(Sum *s) { s->a = 0; s->h = 0; return !BCryptOpenAlgorithmProvider(&s->a, BCRYPT_SHA256_ALGORITHM, 0, 0) && !BCryptCreateHash(s->a, &s->h, 0, 0, 0, 0, 0); }
static int sum_end(Sum *s, BYTE *o) { int ok = s->h && !BCryptFinishHash(s->h, o, 32, 0); if (s->h) BCryptDestroyHash(s->h); if (s->a) BCryptCloseAlgorithmProvider(s->a, 0); return ok; }
static int signed_by_us(const BYTE *b, DWORD n) {
    BCRYPT_ALG_HANDLE a = 0; BCRYPT_KEY_HANDLE k = 0; BCRYPT_PKCS1_PADDING_INFO pad = {BCRYPT_SHA256_ALGORITHM}; BYTE h[32]; Sum s; int ok = 0;
    if (n <= SIG || !sum_start(&s)) return 0; BCryptHashData(s.h, (BYTE *)b + SIG, n - SIG, 0); if (!sum_end(&s, h)) return 0;
    if (!BCryptOpenAlgorithmProvider(&a, BCRYPT_RSA_ALGORITHM, 0, 0) && !BCryptImportKeyPair(a, 0, BCRYPT_RSAPUBLIC_BLOB, &k, (BYTE *)KEY, sizeof KEY, 0)) ok = BCryptVerifySignature(k, &pad, h, 32, (BYTE *)b, SIG, BCRYPT_PAD_PKCS1) == 0;
    if (k) BCryptDestroyKey(k); if (a) BCryptCloseAlgorithmProvider(a, 0); return ok;
}
static int file_right(HANDLE f, const Item *t) {
    Sum s; BYTE *b = malloc(1 << 20), h[32]; DWORD n; LARGE_INTEGER z = {0}, size; int ok = 0;
    if (GetFileSizeEx(f, &size) && (ULONGLONG)size.QuadPart == t->size && SetFilePointerEx(f, z, 0, FILE_BEGIN) && sum_start(&s)) { while (ReadFile(f, b, 1 << 20, &n, 0) && n) BCryptHashData(s.h, b, n, 0); ok = sum_end(&s, h) && !memcmp(h, t->sum, 32); }
    free(b); return ok;
}
static int hex(const char *s, BYTE *o) { int i; for (i = 0; i < 64; i++) { char c = s[i]; int v = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1; if (v < 0) return 0; o[i / 2] = i & 1 ? o[i / 2] | v : v << 4; } return !s[64]; }
static int item(Item *t, const char *to, const char *size, const char *sum, const char *file) {
    const char *c; if (strlen(to) > 20 || strlen(file) > 90 || !*file || *file == '.') return 0;
    for (c = file; *c; c++) if (!(*c >= '0' && *c <= '9' || *c >= 'A' && *c <= 'Z' || *c >= 'a' && *c <= 'z' || strchr("-._", *c))) return 0;            /* a plain file name: no folders */
    MultiByteToWideChar(CP_UTF8, 0, to, -1, t->to, 24); MultiByteToWideChar(CP_UTF8, 0, file, -1, t->file, 100); t->size = _strtoui64(size, 0, 10); return t->size > 0 && t->size < 2000000000ULL && hex(sum, t->sum);
}
static int understand(char *t) {                                         /* only after signed_by_us */
    char *l, *next, a[6][101]; int n, i; wchar_t from[24];
    if (strncmp(t, "O360UPDATE 1\n", 13)) return 0;
    for (i = 0; i < 2; i++) { P[i].want = P[i].hasPatch = 0; memset(&P[i].full, 0, sizeof(Item)); }
    for (l = t + 13; *l; l = next) {
        next = strchr(l, '\n'); if (next) *next++ = 0; else next = l + strlen(l);
        if (!strncmp(l, "news ", 5)) { MultiByteToWideChar(CP_UTF8, 0, l + 5, -1, news, 399); news[399] = 0; continue; }
        n = sscanf(l, "%100s %100s %100s %100s %100s %100s", a[0], a[1], a[2], a[3], a[4], a[5]);
        if (n == 5 && (!strcmp(a[0], "office") || !strcmp(a[0], "typing"))) { if (!item(&P[a[0][0] == 't'].full, a[1], a[2], a[3], a[4])) return 0; }
        if (n == 6 && !strcmp(a[0], "patch") && strlen(a[1]) < 24) { MultiByteToWideChar(CP_UTF8, 0, a[1], -1, from, 24); if (installed(0, P[0].have) && !lstrcmpW(from, P[0].have)) { if (!item(&P[0].patch, a[2], a[3], a[4], a[5])) return 0; P[0].hasPatch = 1; } }
    }
    for (i = 0; i < 2; i++) if (installed(i, P[i].have) && P[i].full.size) P[i].want = newer(P[i].full.to, P[i].have);
    if (P[0].hasPatch && lstrcmpW(P[0].patch.to, P[0].full.to)) P[0].hasPatch = 0;
    return 1;
}

/* ---- the website ---- */
static HINTERNET net(void) {
    HINTERNET s = WinHttpOpen(L"OFFICE360Update/1", 4 /* automatic proxy, Windows 8.1 and later */, 0, 0, 0); DWORD p = WINHTTP_FLAG_SECURE_PROTOCOL_TLS1_2, q = p | 0x2000 /* TLS 1.3 */;
    if (!s) s = WinHttpOpen(L"OFFICE360Update/1", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY, 0, 0, 0); if (!s) return 0;
    if (!WinHttpSetOption(s, WINHTTP_OPTION_SECURE_PROTOCOLS, &q, 4)) WinHttpSetOption(s, WINHTTP_OPTION_SECURE_PROTOCOLS, &p, 4);
    WinHttpSetTimeouts(s, 15000, 15000, 30000, 60000); return s;
}
/* gets /update/<file>. Either into b (at most max bytes) or behind what is already in out. Returns the number of new bytes or -1 */
static LONGLONG get(const wchar_t *file, BYTE *b, DWORD max, HANDLE out, ULONGLONG from, ULONGLONG want) {
    HINTERNET s = net(), c = 0, r = 0; wchar_t u[160], h[60]; DWORD code = 0, l = 4, n, w, off = WINHTTP_DISABLE_REDIRECTS | WINHTTP_DISABLE_COOKIES | WINHTTP_DISABLE_AUTHENTICATION; LONGLONG t = -1; static BYTE buf[65536];
    wsprintfW(u, L"/update/%s", file);
    if (s && (c = WinHttpConnect(s, HOST, PORT, 0)) && (r = WinHttpOpenRequest(c, L"GET", u, 0, 0, 0, (SECURE ? WINHTTP_FLAG_SECURE : 0) | WINHTTP_FLAG_REFRESH))) {
        WinHttpSetOption(r, WINHTTP_OPTION_DISABLE_FEATURE, &off, 4);
        if (from) { swprintf(h, 60, L"Range: bytes=%I64u-", from); WinHttpAddRequestHeaders(r, h, -1, WINHTTP_ADDREQ_FLAG_ADD); }
        if (WinHttpSendRequest(r, 0, 0, 0, 0, 0, 0) && WinHttpReceiveResponse(r, 0) && WinHttpQueryHeaders(r, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, 0, &code, &l, 0) && code == (from ? 206 : 200)) {
            t = 0;
            for (;;) {
                if (stop) { t = -1; break; }
                if (b) { if (t >= max) { t = -1; break; } if (!WinHttpReadData(r, b + t, max - (DWORD)t, &n)) { t = -1; break; } if (!n) break; t += n; }
                else { if (!WinHttpReadData(r, buf, sizeof buf, &n) || !n) break; if (from + t + n > want || !WriteFile(out, buf, n, &w, 0) || w != n) { t = -1; break; } t += n; got += n; }
            }
        }
    }
    if (r) WinHttpCloseHandle(r); if (c) WinHttpCloseHandle(c); if (s) WinHttpCloseHandle(s); return t;
}
/* the setup file, checked, in our own folder; a broken download continues where it stopped */
static int fetch(int p, const Item *t) {
    HANDLE f; int i, ok = 0; LARGE_INTEGER s, z = {0}; ULONGLONG begin = got;
    wsprintfW(P[p].path, L"%s\\%s", dir, t->file);
    for (i = 0; i < 6 && !ok && !stop; i++) {
        if (i) Sleep(PAUSE * i);
        f = CreateFileW(P[p].path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ, 0, OPEN_ALWAYS, 0, 0); if (f == INVALID_HANDLE_VALUE) { lstrcpyW(why, L"The update could not be saved on this PC."); return 0; }
        GetFileSizeEx(f, &s); if ((ULONGLONG)s.QuadPart > t->size) { SetFilePointerEx(f, z, 0, FILE_BEGIN); SetEndOfFile(f); s.QuadPart = 0; }
        got = begin + s.QuadPart; SetFilePointerEx(f, z, 0, FILE_END);
        if ((ULONGLONG)s.QuadPart < t->size) get(t->file, 0, 0, f, s.QuadPart, t->size);
        GetFileSizeEx(f, &s); if ((ULONGLONG)s.QuadPart == t->size) { ok = file_right(f, t); if (!ok) { SetFilePointerEx(f, z, 0, FILE_BEGIN); SetEndOfFile(f); lstrcpyW(why, L"The downloaded update was damaged, so it was not installed."); i = i < 4 ? 4 : i; } }
        CloseHandle(f);
    }
    if (!ok && !why[0]) lstrcpyW(why, L"The download stopped. Check the internet connection and try again."); return ok;
}
/* ---- counting this PC ---- */
static int post(const char *body, DWORD *code) {                         /* a small answer to /api/install.php; *code = what the website said */
    HINTERNET s = net(), c = 0, r = 0; DWORD l = 4, off = WINHTTP_DISABLE_REDIRECTS | WINHTTP_DISABLE_COOKIES | WINHTTP_DISABLE_AUTHENTICATION; int ok = 0; *code = 0;
    if (s && (c = WinHttpConnect(s, HOST, PORT, 0)) && (r = WinHttpOpenRequest(c, L"POST", L"/api/install.php", 0, 0, 0, SECURE ? WINHTTP_FLAG_SECURE : 0))) {
        WinHttpSetOption(r, WINHTTP_OPTION_DISABLE_FEATURE, &off, 4);
        ok = WinHttpSendRequest(r, L"Content-Type: application/json", -1, (void *)body, strlen(body), strlen(body), 0) && WinHttpReceiveResponse(r, 0) && WinHttpQueryHeaders(r, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, 0, code, &l, 0);
    }
    if (r) WinHttpCloseHandle(r); if (c) WinHttpCloseHandle(c); if (s) WinHttpCloseHandle(s); return ok && *code == 200;
}
static int number(char *o, int make) {                                   /* 32 random letters; not made from anything on this PC */
    static const char H[] = "0123456789abcdef"; BYTE b[16]; wchar_t w[40] = L""; DWORD n = sizeof w; int i;
    if (!RegGetValueW(HKEY_CURRENT_USER, REG, L"Id", RRF_RT_REG_SZ, 0, w, &n) && lstrlenW(w) == 32) { for (i = 0; i < 33; i++) o[i] = (char)w[i]; return 1; }
    if (!make || BCryptGenRandom(0, b, 16, BCRYPT_USE_SYSTEM_PREFERRED_RNG)) return 0;
    for (i = 0; i < 16; i++) o[2 * i] = H[b[i] >> 4], o[2 * i + 1] = H[b[i] & 15]; o[32] = 0; for (i = 0; i < 33; i++) w[i] = o[i]; reg_str(REG, L"Id", w); return 1;
}
static void quoted(char *o, const wchar_t *s) {                          /* a JSON text in plain ASCII */
    *o++ = '"'; for (; *s; s++) if (*s >= 32 && *s < 127 && *s != '"' && *s != '\\') *o++ = (char)*s; else o += sprintf(o, "\\u%04x", *s); *o++ = '"'; *o = 0;
}
static int tell(const wchar_t *name, const wchar_t *mail, int more, DWORD *code) {        /* name: 0 = only count */
    char id[40], b[3000]; wchar_t v[24]; int l, i; OSVERSIONINFOW o = {sizeof o}; typedef LONG(WINAPI * F)(OSVERSIONINFOW *); F f = (F)(void *)GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "RtlGetVersion"); if (f) f(&o);
    if (!number(id, 1)) return 0; l = sprintf(b, "{\"id\":\"%s\",\"updater\":\"" OWN "\",\"windows\":\"%lu.%lu.%lu\"", id, o.dwMajorVersion, o.dwMinorVersion, o.dwBuildNumber);
    for (i = 0; i < 2; i++) if (installed(i, v)) { l += sprintf(b + l, ",\"%s\":", i ? "typing" : "office"); quoted(b + l, v); l += strlen(b + l); }
    if (name) { l += sprintf(b + l, ",\"name\":"); quoted(b + l, name); l += strlen(b + l); l += sprintf(b + l, ",\"email\":"); quoted(b + l, mail); l += strlen(b + l); l += sprintf(b + l, ",\"news\":%d", more); }
    strcpy(b + l, "}"); if (!post(b, code)) return 0; reg_set(L"Counted", minutes()); return 1;
}
static void count_me(void) {                                             /* at most once in 20 hours, and only when the welcome window was shown */
    DWORD last = reg_get(L"Counted", 0), now = minutes(), code; if (reg_get(L"Told", 0) && reg_get(L"Count", 1) && !(last <= now && now - last < 20 * 60)) tell(0, 0, 0, &code);
}
static DWORD WINAPI forget_me(void *x) {                                 /* the tick was taken away: the website deletes this PC and its details */
    char id[40], b[100]; DWORD code; if (number(id, 0)) { sprintf(b, "{\"id\":\"%s\",\"forget\":1}", id); if (post(b, &code)) { RegDeleteKeyValueW(HKEY_CURRENT_USER, REG, L"Id"); RegDeleteKeyValueW(HKEY_CURRENT_USER, REG, L"Counted"); } } return 0;
}
static void set_count(int on) { HANDLE t; reg_set(L"Count", on); if (!on && (t = CreateThread(0, 0, forget_me, 0, 0, 0))) { WaitForSingleObject(t, 6000); CloseHandle(t); } }
static int costly(void) {                                                /* Windows says that this connection is paid by the megabyte (Windows 8 and later) */
    static const CLSID mgr = {0xDCB00C01, 0x570F, 0x4A9B, {0x8D, 0x69, 0x19, 0x9F, 0xDB, 0xA5, 0x72, 0x3B}}; static const IID cost = {0xDCB00008, 0x570F, 0x4A9B, {0x8D, 0x69, 0x19, 0x9F, 0xDB, 0xA5, 0x72, 0x3B}};
    struct Vt { HRESULT(WINAPI *q)(void *, REFIID, void **); ULONG(WINAPI *a)(void *); ULONG(WINAPI *r)(void *); HRESULT(WINAPI *c)(void *, DWORD *, void *); } **o = 0; DWORD v = 0;
    if (SUCCEEDED(CoCreateInstance(&mgr, 0, CLSCTX_ALL, &cost, (void **)&o)) && o) { (*o)->c(o, &v, 0); (*o)->r(o); } return v != 0 && !(v & 1);      /* 1 = unrestricted */
}

/* ---- the work, beside the window ---- */
static void to(int s) { if (win) PostMessageW(win, M_STATE, s, 0); }
static void clear_old(void) {                                            /* setups of earlier updates; only our own file names, in our own folder */
    WIN32_FIND_DATAW d; wchar_t p[MAX_PATH]; HANDLE h; int i; wsprintfW(p, L"%s\\OFFICE-360-*.exe", dir); if ((h = FindFirstFileW(p, &d)) == INVALID_HANDLE_VALUE) return;
    do { for (i = 0; i < 2; i++) if (P[i].want && (!lstrcmpiW(d.cFileName, P[i].full.file) || P[i].hasPatch && !lstrcmpiW(d.cFileName, P[i].patch.file))) break; if (i == 2) { wsprintfW(p, L"%s\\%s", dir, d.cFileName); DeleteFileW(p); } } while (FindNextFileW(h, &d)); FindClose(h);
}
static int load(void) {
    int i; got = all = 0; for (i = 0; i < 2; i++) if (P[i].want) { P[i].usePatch = P[i].hasPatch; all += P[i].usePatch ? P[i].patch.size : P[i].full.size; }
    for (i = 0; i < 2; i++) if (P[i].want && !fetch(i, P[i].usePatch ? &P[i].patch : &P[i].full)) return 0; return 1;
}
static DWORD WINAPI look(void *x) {
    static BYTE b[16384]; LONGLONG n; int mode = (int)(INT_PTR)x; CoInitializeEx(0, COINIT_MULTITHREADED); why[0] = 0;
    if (mode == 0) {
        n = get(L"latest", b, sizeof b - 1, 0, 0, 0);
        if (n < 0) { lstrcpyW(why, L"The website could not be reached. Check the internet connection and try again."); to(S_BAD); return 0; }
        if (!signed_by_us(b, (DWORD)n)) { lstrcpyW(why, L"The answer of the website is not signed by us, so nothing was installed."); to(S_BAD); return 0; }
        b[n] = 0; if (!understand((char *)b + SIG)) { lstrcpyW(why, L"This update program is too old. Please download the setup from our website."); to(S_BAD); return 0; }
        reg_set(L"Last", minutes()); count_me(); clear_old(); if (!P[0].want && !P[1].want) { to(S_NONE); return 0; }
        if (costly()) { { int i; got = all = 0; for (i = 0; i < 2; i++) if (P[i].want) all += P[i].hasPatch ? P[i].patch.size : P[i].full.size; } to(S_ASK); return 0; }
    }
    to(S_LOAD); to(load() ? S_READY : S_BAD); return 0;
}
static int run(int p, const Item *t) {                                   /* checks once more and keeps the file closed to others until it runs */
    wchar_t c[MAX_PATH + 40], sys[MAX_PATH]; STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi; DWORD code = 1; HANDLE f = CreateFileW(P[p].path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, 0, 0);
    if (f == INVALID_HANDLE_VALUE || !file_right(f, t)) { if (f != INVALID_HANDLE_VALUE) CloseHandle(f); return 1; }
    GetSystemDirectoryW(sys, MAX_PATH); wsprintfW(c, L"\"%s\" /S /update%s", P[p].path, p ? L"" : L" /notyping");
    if (CreateProcessW(0, c, 0, 0, FALSE, 0, 0, sys, &si, &pi)) { WaitForSingleObject(pi.hProcess, INFINITE); GetExitCodeProcess(pi.hProcess, &code); CloseHandle(pi.hProcess); CloseHandle(pi.hThread); }
    CloseHandle(f); return code;
}
static DWORD WINAPI apply(void *x) {
    int i, r; wchar_t v[24]; CoInitializeEx(0, COINIT_MULTITHREADED); why[0] = 0;
    for (i = 0; i < 2; i++) if (P[i].want) {
        Item *t = P[i].usePatch ? &P[i].patch : &P[i].full; r = run(i, t);
        if (r == 3) { to(S_OPEN); return 0; }
        if (P[i].usePatch && (r || !installed(i, v) || lstrcmpW(v, t->to))) {        /* the small update did not fit: take the whole setup */
            P[i].usePatch = 0; got = 0; all = P[i].full.size; to(S_LOAD); if (!fetch(i, &P[i].full)) { to(S_BAD); return 0; } to(S_INSTALL); r = run(i, &P[i].full); if (r == 3) { to(S_OPEN); return 0; }
        }
        if (r) { wsprintfW(why, L"%s could not be updated. Restart the PC and try again, or download the setup from our website.", P[i].title); to(S_BAD); return 0; }
        DeleteFileW(P[i].path); P[i].want = 0;
    }
    to(S_DONE); return 0;
}
static void begin(LPTHREAD_START_ROUTINE f, int a) { if (worker) CloseHandle(worker); worker = CreateThread(0, 0, f, (void *)(INT_PTR)a, 0, 0); }

/* ---- the window ---- */
static void say(const wchar_t *a, const wchar_t *b, const wchar_t *button) {
    SetWindowTextW(big, a); SetWindowTextW(text, b); if (button) SetWindowTextW(mainB, button); ShowWindow(mainB, button ? SW_SHOW : SW_HIDE); InvalidateRect(win, 0, TRUE);
}
static void show(void) { if (shown) return; shown = 1; ShowWindow(win, quiet ? SW_SHOWNOACTIVATE : SW_SHOW); if (!quiet) { SetForegroundWindow(win); SetFocus(mainB); } }
static void list(wchar_t *o) {
    int i; wchar_t l[160]; o[0] = 0; for (i = 0; i < 2; i++) if (P[i].want) { wsprintfW(l, L"%s: version %s (you have %s)\n", P[i].title, P[i].full.to, P[i].have); lstrcatW(o, l); } if (news[0]) { lstrcatW(o, L"\n"); lstrcatW(o, news); }
}
static void enter(int s) {
    wchar_t t[1200], v[24]; int i; if (s == S_READY && go) { s = S_INSTALL; begin(apply, 0); } if (s != S_LOAD) go = 0; state = s; ShowWindow(bar, s == S_LOOK || s == S_LOAD || s == S_INSTALL ? SW_SHOW : SW_HIDE); EnableWindow(closeB, s != S_INSTALL); SetWindowTextW(closeB, s == S_READY || s == S_ASK || s == S_OPEN ? L"Later" : L"Close");
    if (s == S_INSTALL || s == S_LOOK) SetWindowLongPtrW(bar, GWL_STYLE, GetWindowLongPtrW(bar, GWL_STYLE) | PBS_MARQUEE); else SetWindowLongPtrW(bar, GWL_STYLE, GetWindowLongPtrW(bar, GWL_STYLE) & ~PBS_MARQUEE);
    SendMessageW(bar, PBM_SETMARQUEE, s == S_INSTALL || s == S_LOOK, 30); if (s == S_LOAD) SetTimer(win, 1, 300, 0); else KillTimer(win, 1);
    switch (s) {
    case S_LOOK: say(L"Looking for updates", L"Asking " HOST L"...", 0); break;
    case S_NONE:
        if (quiet) { DestroyWindow(win); return; }
        t[0] = 0; for (i = 0; i < 2; i++) if (installed(i, v)) wsprintfW(t + lstrlenW(t), L"%s: version %s\n", P[i].title, v); say(L"You have the newest version", t, 0); break;
    case S_ASK: list(t); wsprintfW(t + lstrlenW(t), L"\n\nThe download is %d MB, and Windows says that this connection may cost money.", (int)(all / 1000000) + 1); say(L"An update is available", t, L"Update now"); break;
    case S_READY: list(t); say(L"An update is ready", t, L"Update now"); break;
    case S_LOAD: list(t); say(L"Downloading the update", t, 0); break;
    case S_INSTALL: say(L"Installing the update", L"This takes about a minute. Please do not open OFFICE 360 until it is finished.", 0); break;
    case S_OPEN: say(L"OFFICE 360 is open", L"Save your work and close all OFFICE 360 windows. Then click Update now.", L"Update now"); break;
    case S_DONE: say(L"The update is installed", L"You can use your programs again.", 0); break;
    case S_BAD: if (quiet && !shown) { DestroyWindow(win); return; } say(L"The update did not work", why, L"Try again"); break;
    }
    if (!quiet || s == S_READY || s == S_ASK) show();
}
static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case WM_CTLCOLORSTATIC: case WM_CTLCOLORBTN: SetBkMode((HDC)wp, TRANSPARENT); return (LRESULT)GetSysColorBrush(COLOR_WINDOW);
    case M_STATE: enter((int)wp); return 0;
    case WM_TIMER: SendMessageW(bar, PBM_SETPOS, all ? (int)(got * 1000 / all) : 0, 0); return 0;
    case WM_COMMAND:
        if (LOWORD(wp) == B_AUTO) reg_set(L"Auto", IsDlgButtonChecked(h, B_AUTO) == BST_CHECKED);
        if (LOWORD(wp) == B_COUNT) { EnableWindow(countT, FALSE); set_count(IsDlgButtonChecked(h, B_COUNT) == BST_CHECKED); EnableWindow(countT, TRUE); }
        if (LOWORD(wp) == B_MAIN) {
            if (state == S_READY || state == S_OPEN) { enter(S_INSTALL); begin(apply, 0); }
            else if (state == S_ASK) { quiet = 0; go = 1; enter(S_LOAD); begin(look, 1); }
            else if (state == S_BAD) { quiet = 0; enter(S_LOOK); begin(look, 0); }
        }
        if (LOWORD(wp) == B_CLOSE || LOWORD(wp) == IDCANCEL) SendMessageW(h, WM_CLOSE, 0, 0);
        return 0;
    case WM_CLOSE: if (state == S_INSTALL) return 0; stop = 1; DestroyWindow(h); return 0;
    case WM_DESTROY: win = 0; PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(h, m, wp, lp);
}
#define ADD(cls, t, style, x, y, w, h, id) CreateWindowExW(0, cls, t, WS_CHILD | (style), X(x), X(y), X(w), X(h), win, (HMENU)(INT_PTR)(id), inst, 0)
static void make_window(void) {                                          /* quiet: above the language bar of the typing tool */
    WNDCLASSW c = {0}; HDC d = GetDC(0); RECT r = {0}, a; HWND ic; INITCOMMONCONTROLSEX ic2 = {sizeof ic2, ICC_PROGRESS_CLASS | ICC_STANDARD_CLASSES}; InitCommonControlsEx(&ic2); dpi = GetDeviceCaps(d, LOGPIXELSX); ReleaseDC(0, d);
    f1 = CreateFontW(-X(22), 0, 0, 0, 600, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI"); f2 = CreateFontW(-X(14), 0, 0, 0, 400, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    c.lpfnWndProc = proc; c.hInstance = inst; c.hIcon = LoadIconW(inst, MAKEINTRESOURCEW(1)); c.hCursor = LoadCursorW(0, (LPCWSTR)IDC_ARROW); c.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1); c.lpszClassName = APP; RegisterClassW(&c);
    r.right = X(540); r.bottom = X(330); AdjustWindowRect(&r, WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX, 0); r.right -= r.left; r.bottom -= r.top; SystemParametersInfoW(SPI_GETWORKAREA, 0, &a, 0);
    win = CreateWindowExW(0, APP, APP, WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX | WS_CLIPCHILDREN, quiet ? a.right - r.right - X(16) : (a.left + a.right - r.right) / 2, quiet ? a.bottom - r.bottom - X(130) : (a.top + a.bottom - r.bottom) / 2, r.right, r.bottom, 0, 0, inst, 0);
    ic = ADD(L"STATIC", 0, WS_VISIBLE | SS_ICON | SS_REALSIZECONTROL, 24, 24, 48, 48, 0); SendMessageW(ic, STM_SETICON, (WPARAM)LoadImageW(inst, MAKEINTRESOURCEW(1), IMAGE_ICON, X(48), X(48), 0), 0);
    big = ADD(L"STATIC", L"", WS_VISIBLE | SS_NOPREFIX, 90, 22, 426, 34, 0); text = ADD(L"STATIC", L"", WS_VISIBLE | SS_NOPREFIX, 90, 62, 426, 158, 0); bar = ADD(PROGRESS_CLASSW, 0, 0, 90, 226, 426, 12, 0); SendMessageW(bar, PBM_SETRANGE32, 0, 1000);
    tick = ADD(L"BUTTON", L"Look for updates automatically", WS_VISIBLE | WS_TABSTOP | BS_AUTOCHECKBOX, 24, 268, 250, 24, B_AUTO); CheckDlgButton(win, B_AUTO, reg_get(L"Auto", 1) != 0);
    countT = ADD(L"BUTTON", L"Count this PC (no personal details)", WS_VISIBLE | WS_TABSTOP | BS_AUTOCHECKBOX, 24, 294, 250, 24, B_COUNT); CheckDlgButton(win, B_COUNT, reg_get(L"Count", 1) != 0);
    mainB = ADD(L"BUTTON", L"Update now", WS_TABSTOP | BS_DEFPUSHBUTTON, 292, 280, 124, 32, B_MAIN); closeB = ADD(L"BUTTON", L"Close", WS_VISIBLE | WS_TABSTOP, 424, 280, 92, 32, B_CLOSE);
    SendMessageW(big, WM_SETFONT, (WPARAM)f1, 0); { HWND l[] = {text, tick, countT, mainB, closeB}; int i; for (i = 0; i < 5; i++) SendMessageW(l[i], WM_SETFONT, (WPARAM)f2, 0); }
}

/* ---- the welcome window: once, tells about the counting and asks for name and email. Everything can be skipped ---- */
static HWND nameE, mailE, noteT; static wchar_t hn[100], hm[170]; static int more;
static DWORD WINAPI send_hello(void *x) { DWORD code = 0; int ok; CoInitializeEx(0, COINIT_MULTITHREADED); ok = x ? tell(hn, hm, more, &code) : tell(0, 0, 0, &code); if (x) PostMessageW(win, M_STATE, ok ? 1 : code == 422 ? 2 : 3, 0); return 0; }
static void note(const wchar_t *t) { SetWindowTextW(noteT, t); InvalidateRect(win, 0, TRUE); }
static LRESULT CALLBACK hello_proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    HANDLE t; switch (m) {
    case WM_CTLCOLORSTATIC: case WM_CTLCOLORBTN: SetBkMode((HDC)wp, TRANSPARENT); if ((HWND)lp == noteT) SetTextColor((HDC)wp, RGB(179, 38, 30)); return (LRESULT)GetSysColorBrush(COLOR_WINDOW);
    case M_STATE:
        EnableWindow(mainB, TRUE); if (wp == 1) { state = S_DONE; DestroyWindow(h); return 0; }
        note(wp == 2 ? L"Please check the email address." : L"It could not be sent. Check the internet connection, or choose Skip."); return 0;
    case WM_NOTIFY: if (((NMHDR *)lp)->idFrom == B_PRIV && (((NMHDR *)lp)->code == NM_CLICK || ((NMHDR *)lp)->code == NM_RETURN)) ShellExecuteW(0, L"open", L"https://office.keshbusinesshub.com/privacy.html", 0, 0, SW_SHOW); return 0;
    case WM_COMMAND:
        if (LOWORD(wp) == B_MAIN) {
            wchar_t *at; GetWindowTextW(nameE, hn, 81); GetWindowTextW(mailE, hm, 151); StrTrimW(hn, L" "); StrTrimW(hm, L" "); at = StrChrW(hm, '@');
            if (lstrlenW(hn) < 2) { note(L"Please write your name, or choose Skip."); SetFocus(nameE); return 0; }
            if (!at || at == hm || !StrChrW(at, '.') || StrChrW(hm, ' ')) { note(L"Please check the email address."); SetFocus(mailE); return 0; }
            more = IsDlgButtonChecked(h, B_NEWS) == BST_CHECKED; reg_set(L"Count", 1); CheckDlgButton(h, B_COUNT, BST_CHECKED);      /* the details belong to this PC's number */
            note(L""); EnableWindow(mainB, FALSE); if ((t = CreateThread(0, 0, send_hello, (void *)1, 0, 0))) CloseHandle(t);
        }
        if (LOWORD(wp) == B_CLOSE || LOWORD(wp) == IDCANCEL) SendMessageW(h, WM_CLOSE, 0, 0);
        return 0;
    case WM_CLOSE:
        reg_set(L"Count", IsDlgButtonChecked(h, B_COUNT) == BST_CHECKED); ShowWindow(h, SW_HIDE);
        if (reg_get(L"Count", 1) && (t = CreateThread(0, 0, send_hello, 0, 0, 0))) { WaitForSingleObject(t, 20000); CloseHandle(t); }
        DestroyWindow(h); return 0;
    case WM_DESTROY: win = 0; PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(h, m, wp, lp);
}
static int hello(void) {
    WNDCLASSW c = {0}; HDC d; RECT r = {0}, a; HWND ic, l; MSG m; HFONT f3; INITCOMMONCONTROLSEX i2 = {sizeof i2, ICC_LINK_CLASS | ICC_STANDARD_CLASSES}; int i; wchar_t v[24];
    CreateMutexW(0, 0, HELLO); if (GetLastError() == ERROR_ALREADY_EXISTS || reg_get(L"Told", 0)) return 0;
#ifndef O360_TEST
    Sleep(15000);                                                        /* let the setup finish first */
#endif
    if (!installed(0, v) && !installed(1, v)) return 0;
    InitCommonControlsEx(&i2); d = GetDC(0); dpi = GetDeviceCaps(d, LOGPIXELSX); ReleaseDC(0, d);
    f1 = CreateFontW(-X(22), 0, 0, 0, 600, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI"); f2 = CreateFontW(-X(14), 0, 0, 0, 400, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI"); f3 = CreateFontW(-X(12), 0, 0, 0, 400, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    c.lpfnWndProc = hello_proc; c.hInstance = inst; c.hIcon = LoadIconW(inst, MAKEINTRESOURCEW(1)); c.hCursor = LoadCursorW(0, (LPCWSTR)IDC_ARROW); c.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1); c.lpszClassName = HELLO; RegisterClassW(&c);
    r.right = X(500); r.bottom = X(424); AdjustWindowRect(&r, WS_CAPTION | WS_SYSMENU, 0); r.right -= r.left; r.bottom -= r.top; SystemParametersInfoW(SPI_GETWORKAREA, 0, &a, 0);
    win = CreateWindowExW(0, HELLO, L"OFFICE 360", WS_CAPTION | WS_SYSMENU | WS_CLIPCHILDREN, (a.left + a.right - r.right) / 2, (a.top + a.bottom - r.bottom) / 2, r.right, r.bottom, 0, 0, inst, 0);
    ic = ADD(L"STATIC", 0, WS_VISIBLE | SS_ICON | SS_REALSIZECONTROL, 24, 22, 48, 48, 0); SendMessageW(ic, STM_SETICON, (WPARAM)LoadImageW(inst, MAKEINTRESOURCEW(1), IMAGE_ICON, X(48), X(48), 0), 0);
    big = ADD(L"STATIC", L"Thank you for using OFFICE 360", WS_VISIBLE | SS_NOPREFIX, 88, 20, 390, 32, 0);
    ADD(L"STATIC", L"Would you like to tell us who you are? You do not have to.", WS_VISIBLE | SS_NOPREFIX, 88, 54, 390, 22, 0);
    ADD(L"STATIC", L"Your &name", WS_VISIBLE, 24, 92, 200, 20, 0); nameE = ADD(L"EDIT", L"", WS_VISIBLE | WS_TABSTOP | WS_BORDER | ES_AUTOHSCROLL, 24, 114, 452, 28, B_NAME);
    ADD(L"STATIC", L"Your &email", WS_VISIBLE, 24, 152, 200, 20, 0); mailE = ADD(L"EDIT", L"", WS_VISIBLE | WS_TABSTOP | WS_BORDER | ES_AUTOHSCROLL, 24, 174, 452, 28, B_MAIL);
    ADD(L"BUTTON", L"Send me an email about new versions", WS_VISIBLE | WS_TABSTOP | BS_AUTOCHECKBOX, 24, 210, 452, 24, B_NEWS);
    noteT = ADD(L"STATIC", L"", WS_VISIBLE | SS_NOPREFIX, 24, 238, 452, 20, 0);
    ADD(L"STATIC", 0, WS_VISIBLE | SS_ETCHEDHORZ, 24, 264, 452, 2, 0);
    ADD(L"BUTTON", L"Count this PC, so that we know how many people use OFFICE 360", WS_VISIBLE | WS_TABSTOP | BS_AUTOCHECKBOX, 24, 274, 452, 24, B_COUNT); CheckDlgButton(win, B_COUNT, reg_get(L"Count", 1) != 0);
    l = ADD(L"STATIC", L"Once a day we get a random number for this PC, the versions of our programs and of Windows, and the country. Nothing about your files or what you type.", WS_VISIBLE | SS_NOPREFIX, 42, 300, 434, 48, 0);
    ic = ADD(L"SysLink", L"<a>Privacy</a>", WS_VISIBLE | WS_TABSTOP, 24, 380, 100, 22, B_PRIV);
    mainB = ADD(L"BUTTON", L"Send", WS_VISIBLE | WS_TABSTOP | BS_DEFPUSHBUTTON, 284, 372, 92, 32, B_MAIN); closeB = ADD(L"BUTTON", L"Skip", WS_VISIBLE | WS_TABSTOP, 384, 372, 92, 32, B_CLOSE);
    { HWND k = GetWindow(win, GW_CHILD); for (; k; k = GetWindow(k, GW_HWNDNEXT)) SendMessageW(k, WM_SETFONT, (WPARAM)(k == big ? f1 : k == l ? f3 : f2), 0); }
    for (i = 0; i < 2; i++) SendMessageW(i ? mailE : nameE, EM_SETLIMITTEXT, i ? 150 : 80, 0); reg_set(L"Told", 1); ShowWindow(win, SW_SHOWNOACTIVATE);
    while (GetMessageW(&m, 0, 0, 0) > 0) if (!win || !IsDialogMessageW(win, &m)) { TranslateMessage(&m); DispatchMessageW(&m); }
    return 0;
}

/* ---- installing itself ---- */
static int own_version(const wchar_t *f, ULONGLONG *v) {
    DWORD z, n = GetFileVersionInfoSizeW(f, &z); BYTE *b; VS_FIXEDFILEINFO *i; UINT l; int ok = 0; if (!n) return 0; b = malloc(n);
    if (GetFileVersionInfoW(f, 0, n, b) && VerQueryValueW(b, L"\\", (void **)&i, &l)) { *v = (ULONGLONG)i->dwFileVersionMS << 32 | i->dwFileVersionLS; ok = 1; } free(b); return ok;
}
static int install(void) {
    wchar_t me[MAX_PATH], p[MAX_PATH], old[MAX_PATH], q[MAX_PATH + 40]; ULONGLONG a = 0, b = 0; int i, ok = 0;
    GetModuleFileNameW(0, me, MAX_PATH); home(p, L""); SHCreateDirectoryExW(0, p, 0); home(p, EXE); home(old, L"old.tmp");
    if (lstrcmpiW(me, p) && !(own_version(me, &a) && own_version(p, &b) && b > a)) {                  /* an older setup never replaces a newer updater */
        DeleteFileW(old); ok = CopyFileW(me, p, FALSE);
        for (i = 0; i < 10 && !ok; i++) { MoveFileExW(p, old, MOVEFILE_REPLACE_EXISTING); ok = CopyFileW(me, p, FALSE); if (!ok) Sleep(300); }   /* a running program can be renamed, not overwritten */
        if (!ok) return 1;
        wsprintfW(q, L"%s:Zone.Identifier", p); DeleteFileW(q);
    }
    wsprintfW(q, L"\"%s\" /check", p); reg_str(RUN, APP, q);
    reg_str(L"Software\\Classes\\" SCHEME, 0, L"URL:" APP); reg_str(L"Software\\Classes\\" SCHEME, L"URL Protocol", L""); wsprintfW(q, L"\"%s\" /now", p); reg_str(L"Software\\Classes\\" SCHEME L"\\shell\\open\\command", 0, q);      /* our programs open the window with a link; nothing in the link is used */
    if (!reg_get(L"Told", 0)) { STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi; wchar_t sys[MAX_PATH]; GetSystemDirectoryW(sys, MAX_PATH); wsprintfW(q, L"\"%s\" /hello", p); if (CreateProcessW(0, q, 0, 0, 0, 0, 0, sys, &si, &pi)) CloseHandle(pi.hProcess), CloseHandle(pi.hThread); }
    return 0;
}
static int tidy(void) {
    wchar_t v[24], me[MAX_PATH], p[MAX_PATH], c[1200], sys[MAX_PATH]; STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi; HWND w; if (installed(0, v) || installed(1, v)) return 0;
    if ((w = FindWindowW(APP, 0))) PostMessageW(w, WM_CLOSE, 0, 0); if ((w = FindWindowW(HELLO, 0))) PostMessageW(w, WM_DESTROY, 0, 0);
    RegDeleteKeyValueW(HKEY_CURRENT_USER, RUN, APP); RegDeleteTreeW(HKEY_CURRENT_USER, L"Software\\Classes\\" SCHEME); RegDeleteTreeW(HKEY_CURRENT_USER, REG);
    P[0].want = P[1].want = 0; clear_old(); RemoveDirectoryW(dir); home(p, L"old.tmp"); DeleteFileW(p); GetModuleFileNameW(0, me, MAX_PATH); home(p, EXE); if (lstrcmpiW(me, p)) return 0;
    home(p, L""); p[lstrlenW(p) - 1] = 0; GetSystemDirectoryW(sys, MAX_PATH); SetCurrentDirectoryW(sys);        /* only this file and its empty folder, two seconds later */
    wsprintfW(c, L"\"%s\\cmd.exe\" /d /c ping -n 3 127.0.0.1 >nul & del /f /q \"%s\" & rd \"%s\"", sys, me, p);
    if (CreateProcessW(0, c, 0, 0, 0, CREATE_NO_WINDOW, 0, 0, &si, &pi)) CloseHandle(pi.hProcess), CloseHandle(pi.hThread); return 0;
}

int WINAPI WinMain(HINSTANCE hi, HINSTANCE pr, LPSTR cl, int sh) {
    int n; wchar_t **a = CommandLineToArgvW(GetCommandLineW(), &n), p[MAX_PATH]; MSG m; const wchar_t *o = n > 1 ? a[1] : L"/now";
    inst = hi; CoInitializeEx(0, COINIT_APARTMENTTHREADED); home(dir, L"files");
    if (!lstrcmpiW(o, L"/install")) return install();
    if (!lstrcmpiW(o, L"/tidy")) return tidy();
    if (!lstrcmpiW(o, L"/hello")) return hello();
    quiet = !lstrcmpiW(o, L"/check");
    CreateMutexW(0, 0, APP); if (GetLastError() == ERROR_ALREADY_EXISTS) {                    /* one at a time: the click brings the window forward */
        HWND w = FindWindowW(APP, 0); if (!quiet && w) { if (IsWindowVisible(w)) SetForegroundWindow(w); else PostMessageW(w, WM_APP + 9, 0, 0); } return 0;
    }
    if (quiet) {
        DWORD last = reg_get(L"Last", 0), now = minutes(); if (!reg_get(L"Auto", 1) || last <= now && now - last < 20 * 60) return 0;
#ifndef O360_TEST
        Sleep(60000 + GetTickCount() % 120000);                          /* not while Windows is still starting */
#endif
    }
    home(p, L"old.tmp"); DeleteFileW(p); SHCreateDirectoryExW(0, dir, 0); make_window(); enter(S_LOOK); begin(look, 0);
    while (GetMessageW(&m, 0, 0, 0) > 0) {
        if (m.message == WM_APP + 9) { quiet = 0; enter(state); continue; }              /* somebody clicked Update now while the quiet check was running */
        if (!win || !IsDialogMessageW(win, &m)) { TranslateMessage(&m); DispatchMessageW(&m); }
    }
    stop = 1; if (worker) WaitForSingleObject(worker, 5000); return 0;
}
