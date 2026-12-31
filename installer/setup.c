/* OFFICE-360-Setup.exe: one file that installs OFFICE 360. No administrator rights needed.
   The packed files (cabinets, made by make_setup.py) stand behind the program in the same file. They are unpacked to a
   temporary folder, then setup.ps1 does the installing, the same as with the ZIP.
   The typing tool (typing/: Sinhala, Tamil, Hindi, Urdu, Arabic, Korean, Russian, Japanese) is packed too and is installed by its own setup when the box is ticked.
   /S = no questions. Codes: 0 all installed, 1 not installed, 3 OFFICE 360 is open, 4 OFFICE 360 installed but the typing tool not.
   /update = from the updater: icons the user deleted are not made again.  /notyping = without the typing tool.  /files "folder" = only copy the files there (for tests: no shortcuts, no registry,
   and no typing tool unless /typing is given too). */
#define _WIN32_WINNT 0x0601
#include <windows.h>
#include <wincrypt.h>
#include <commctrl.h>
#include <setupapi.h>
#include <shellapi.h>
#include <shlobj.h>
#include <shlwapi.h>
#include <tlhelp32.h>
#define T L"OFFICE 360 Setup"
#define M_DONE (WM_APP + 1)
#define M_STEP (WM_APP + 2)
typedef struct { char magic[8]; DWORD n, raw, size[32]; BYTE sum[32][32], prog[32], self[32]; } Foot;         /* the last bytes of the file; sums are SHA-256: of each cabinet, of this program, of the Foot before self */
/* Windows does not notice every damaged byte in a cabinet, so nothing is installed unless all sums are right */
typedef struct { HCRYPTPROV p; HCRYPTHASH h; } Sum;
static void sum_start(Sum *s) { s->p = 0; s->h = 0; if (CryptAcquireContextW(&s->p, 0, 0, PROV_RSA_AES, CRYPT_VERIFYCONTEXT)) CryptCreateHash(s->p, CALG_SHA_256, 0, 0, &s->h); }
static int sum_right(Sum *s, const BYTE *want) {                         /* also ends s */
    BYTE b[32]; DWORD n = 32; int ok = s->h && CryptGetHashParam(s->h, HP_HASHVAL, b, &n, 0) && n == 32 && !memcmp(b, want, 32);
    if (s->h) CryptDestroyHash(s->h); if (s->p) CryptReleaseContext(s->p, 0); return ok;
}
static Foot foot; static LONGLONG first; static wchar_t me[MAX_PATH], temp[MAX_PATH], target[MAX_PATH], note[4000], said[2000]; static int quiet, filesOnly, update, typing = 1, typingBad;
static volatile LONG done, stop, bad, next; static HWND win, bar, status, big, ok, cancel, tick; static HFONT f1, f2; static int state; static HANDLE worker; static int result = 1;

static int read_foot(void) {
    Sum c; BYTE b[16384]; LONGLONG left;
    HANDLE h = CreateFileW(me, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, 0, 0); LARGE_INTEGER s, p; DWORD n = 0, i; if (h == INVALID_HANDLE_VALUE) return 0;
    GetFileSizeEx(h, &s); p.QuadPart = s.QuadPart - (LONGLONG)sizeof foot; SetFilePointerEx(h, p, 0, FILE_BEGIN); ReadFile(h, &foot, sizeof foot, &n, 0);
    if (n != sizeof foot || memcmp(foot.magic, "O360PAK2", 8) || foot.n > 32) { CloseHandle(h); return 0; }
    sum_start(&c); CryptHashData(c.h, (BYTE *)&foot, sizeof foot - 32, 0); if (!sum_right(&c, foot.self)) { CloseHandle(h); return 0; }
    first = p.QuadPart; for (i = 0; i < foot.n; i++) first -= foot.size[i];
    p.QuadPart = 0; SetFilePointerEx(h, p, 0, FILE_BEGIN); sum_start(&c);
    for (left = first; left > 0 && ReadFile(h, b, left < sizeof b ? (DWORD)left : sizeof b, &n, 0) && n; left -= n) CryptHashData(c.h, b, n, 0);
    CloseHandle(h); if (!sum_right(&c, foot.prog) || left) return 0;
    return first > 0;
}
static UINT CALLBACK cab(PVOID ctx, UINT what, UINT_PTR a, UINT_PTR b) {
    if (what == SPFILENOTIFY_FILEINCABINET) {
        FILE_IN_CABINET_INFO_W *f = (void *)a; wchar_t d[MAX_PATH];
        if (stop) { f->Win32Error = ERROR_CANCELLED; return FILEOP_ABORT; }
        lstrcpyW(f->FullTargetName, temp); lstrcatW(f->FullTargetName, L"\\"); lstrcatW(f->FullTargetName, f->NameInCabinet);
        lstrcpyW(d, f->FullTargetName); PathRemoveFileSpecW(d); SHCreateDirectoryExW(0, d, 0);
        InterlockedExchangeAdd(&done, f->FileSize / 1024); return FILEOP_DOIT;
    }
    if (what == SPFILENOTIFY_FILEEXTRACTED) return ((FILEPATHS_W *)a)->Win32Error;
    return what == SPFILENOTIFY_NEEDNEWCABINET ? ERROR_FILE_NOT_FOUND : NO_ERROR;
}
static DWORD WINAPI unpack(void *x) {
    int i, k; char *buf = malloc(1 << 20); Sum c;
    while ((i = InterlockedIncrement(&next) - 1) < (int)foot.n && !stop && !bad) {
        wchar_t p[MAX_PATH]; HANDLE in, out; LARGE_INTEGER at; DWORD left = foot.size[i], n, w; at.QuadPart = first; for (k = 0; k < i; k++) at.QuadPart += foot.size[k];
        wsprintfW(p, L"%s\\%d.cab", temp, i);
        in = CreateFileW(me, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, 0, 0); out = CreateFileW(p, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0); SetFilePointerEx(in, at, 0, FILE_BEGIN);
        sum_start(&c); while (left && !stop) { n = left < 1 << 20 ? left : 1 << 20; if (!ReadFile(in, buf, n, &n, 0) || !n || !WriteFile(out, buf, n, &w, 0) || w != n) { bad = GetLastError() ? GetLastError() : ERROR_READ_FAULT; break; } CryptHashData(c.h, (BYTE *)buf, n, 0); left -= n; }
        CloseHandle(in); CloseHandle(out); if (!sum_right(&c, foot.sum[i]) && !bad && !stop) bad = ERROR_FILE_CORRUPT;
        if (!bad && !stop && !SetupIterateCabinetW(p, 0, cab, 0)) bad = GetLastError() ? GetLastError() : ERROR_FILE_CORRUPT;
        DeleteFileW(p);
    }
    free(buf); return 0;
}
static int is_open(void) {                                              /* the installed OFFICE 360 is running */
    HANDLE s = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0); PROCESSENTRY32W e; int r = 0; e.dwSize = sizeof e;
    if (Process32FirstW(s, &e)) do if (!lstrcmpiW(e.szExeFile, L"editors.exe") || !lstrcmpiW(e.szExeFile, L"DesktopEditors.exe")) {
        HANDLE p = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, e.th32ProcessID); wchar_t f[MAX_PATH], full[MAX_PATH]; DWORD n = MAX_PATH;
        if (p) { if (QueryFullProcessImageNameW(p, 0, f, &n) && GetFullPathNameW(f, MAX_PATH, full, 0) && !StrCmpNIW(full, target, lstrlenW(target))) r = 1; CloseHandle(p); }
    } while (Process32NextW(s, &e));
    CloseHandle(s); return r;
}
static int run_script(void) {
    wchar_t c[3 * MAX_PATH], sys[MAX_PATH], ps[MAX_PATH]; STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi; SECURITY_ATTRIBUTES sa = {sizeof sa, 0, TRUE}; HANDLE r, w; char out[1900]; DWORD n, all = 0, code = 1;
    GetWindowsDirectoryW(sys, MAX_PATH); wsprintfW(ps, L"%s\\Sysnative\\WindowsPowerShell\\v1.0\\powershell.exe", sys); if (!PathFileExistsW(ps)) wsprintfW(ps, L"%s\\System32\\WindowsPowerShell\\v1.0\\powershell.exe", sys);
    wsprintfW(c, L"\"%s\" -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"%s\\setup.ps1\" -Target \"%s\"%s", ps, temp, target, filesOnly ? L" -FilesOnly" : update ? L" -Update" : L"");
    CreatePipe(&r, &w, &sa, 0); SetHandleInformation(r, HANDLE_FLAG_INHERIT, 0); si.dwFlags = STARTF_USESTDHANDLES; si.hStdOutput = si.hStdError = w;
    if (!CreateProcessW(0, c, 0, 0, TRUE, CREATE_NO_WINDOW, 0, temp, &si, &pi)) { bad = GetLastError(); return 1; }
    CloseHandle(w);
    for (;;) { char b[512]; if (!ReadFile(r, b, sizeof b, &n, 0) || !n) break; if (all + n < sizeof out) memcpy(out + all, b, n), all += n; }
    out[all] = 0; WaitForSingleObject(pi.hProcess, INFINITE); GetExitCodeProcess(pi.hProcess, &code); CloseHandle(pi.hProcess); CloseHandle(pi.hThread); CloseHandle(r);
    MultiByteToWideChar(CP_OEMCP, 0, out, -1, said, 2000); if (code) lstrcpyW(note, said);
    return code;
}
static void log_line(const wchar_t *f, DWORD a, DWORD b, const wchar_t *more) {                /* %TEMP%\OFFICE360-Setup.log: what the last setup did, without names of documents */
    wchar_t p[MAX_PATH], t[1400]; char u[4300]; SYSTEMTIME n; HANDLE h; DWORD w; int l; GetTempPathW(MAX_PATH, p); lstrcatW(p, L"OFFICE360-Setup.log"); GetLocalTime(&n);
    l = wsprintfW(t, L"%04d-%02d-%02d %02d:%02d:%02d  ", n.wYear, n.wMonth, n.wDay, n.wHour, n.wMinute, n.wSecond); l += wsprintfW(t + l, f, a, b); if (more && more[0]) { lstrcatW(t, L": "); lstrcpynW(t + l + 2, more, 1000); } lstrcatW(t, L"\r\n");
    h = CreateFileW(p, FILE_APPEND_DATA, FILE_SHARE_READ, 0, OPEN_ALWAYS, 0, 0); if (h == INVALID_HANDLE_VALUE) return;
    l = WideCharToMultiByte(CP_UTF8, 0, t, -1, u, sizeof u, 0, 0); if (l > 1) WriteFile(h, u, l - 1, &w, 0); CloseHandle(h);
}
static void install_typing(void) {                                     /* its own setup, without questions; OFFICE 360 is complete even if this fails */
    wchar_t c[2 * MAX_PATH], sys[MAX_PATH], exe[MAX_PATH]; STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi; DWORD code, err; int i, late = 0;
    SHGetFolderPathW(0, CSIDL_LOCAL_APPDATA, 0, 0, exe); lstrcatW(exe, L"\\Programs\\OFFICE 360 Typing\\OFFICE360Typing.exe");
    GetSystemDirectoryW(sys, MAX_PATH);                                   /* not temp: the typing tool keeps running and would hold that folder, so it could not be removed */
    for (i = 0, typingBad = 1; i < 4 && typingBad && !late; i++) {                 /* Windows or a virus scanner can refuse a new program for a moment */
        if (i) Sleep(1500);
        code = 1; err = 0; wsprintfW(c, L"\"%s\\typing-setup.exe\" /S", temp);
        if (CreateProcessW(0, c, 0, 0, FALSE, 0, 0, sys, &si, &pi)) { if (WaitForSingleObject(pi.hProcess, 60000) == WAIT_OBJECT_0) GetExitCodeProcess(pi.hProcess, &code); else late = 1, err = WAIT_TIMEOUT; CloseHandle(pi.hProcess); CloseHandle(pi.hThread); }
        else err = GetLastError();
        typingBad = code != 0 || !PathFileExistsW(exe); log_line(typingBad ? L"typing tool: not installed, code %lu, Windows error %lu" : L"typing tool: installed", code, err, 0);
    }
}
static void remove_temp(void) {                                         /* only the folder this setup made itself */
    wchar_t p[MAX_PATH + 2] = {0}; SHFILEOPSTRUCTW o = {0}; if (!temp[0]) return; lstrcpyW(p, temp); o.wFunc = FO_DELETE; o.pFrom = p; o.fFlags = FOF_NO_UI; SHFileOperationW(&o);
}
static DWORD WINAPI work(void *x) {
    HANDLE t[4]; int i; ULARGE_INTEGER fr; wchar_t d[MAX_PATH], up[MAX_PATH]; GUID g; DWORD need = (DWORD)(foot.raw / 1024 * 2 + 300);                     /* MB: temporary copy and installed copy */
    done = stop = bad = next = 0; note[0] = temp[0] = 0; result = 1; typingBad = 0;
    GetTempPathW(MAX_PATH, d); GetLongPathNameW(d, d, MAX_PATH); CoCreateGuid(&g); wsprintfW(temp, L"%sOFFICE360-Setup-%08lx%04x", d, g.Data1, g.Data2);
    if (!CreateDirectoryW(temp, 0)) { bad = GetLastError(); temp[0] = 0; goto end; }
    if (GetDiskFreeSpaceExW(temp, &fr, 0, 0) && fr.QuadPart >> 20 < need) { wsprintfW(note, L"There is not enough free space on the disk. OFFICE 360 needs %lu MB during the setup and about half of it afterwards.", need); goto end; }
    for (i = 0; i < 4; i++) t[i] = CreateThread(0, 0, unpack, 0, 0, 0);
    WaitForMultipleObjects(4, t, TRUE, INFINITE); for (i = 0; i < 4; i++) CloseHandle(t[i]);
    if (stop || bad) goto end;
    PostMessageW(win, M_STEP, 0, 0); lstrcpyW(up, target); PathRemoveFileSpecW(up); SHCreateDirectoryExW(0, up, 0);
    for (i = 0; i < 2; i++) {                                             /* a shortcut or registry value can be locked for a moment; the script can safely run again */
        if (i) Sleep(2000);
        bad = 0; note[0] = said[0] = 0; result = run_script(); { wchar_t *q; for (q = said; *q; q++) if (*q < 32) *q = ' '; }
        log_line(L"OFFICE 360: code %lu, Windows error %lu", result, bad, said); if (!result) break;
        result = 1;
    }
    if (!result && typing) install_typing();
end:
    if (bad && !note[0]) { wchar_t m[600] = L""; FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, 0, bad, 0, m, 600, 0); wsprintfW(note, L"The files could not be unpacked. Download the setup again if this keeps happening.\n\n%s", m); }
    remove_temp(); PostMessageW(win, M_DONE, 0, 0); return 0;
}
static void say(const wchar_t *a, const wchar_t *b) { SetWindowTextW(big, a); SetWindowTextW(status, b); InvalidateRect(win, 0, TRUE); }
static void start(void) {
    while (!filesOnly && is_open()) if (quiet || MessageBoxW(win, L"OFFICE 360 is open. Save your work and close it, then click Retry.", T, MB_RETRYCANCEL | MB_ICONWARNING) != IDRETRY) { if (quiet) { result = 3; PostQuitMessage(0); } return; }
    typing = quiet ? typing : SendMessageW(tick, BM_GETCHECK, 0, 0) == BST_CHECKED; ShowWindow(tick, SW_HIDE); state = 1; say(L"Installing OFFICE 360", L"Unpacking the files..."); ShowWindow(bar, SW_SHOW); ShowWindow(ok, SW_HIDE); EnableWindow(cancel, TRUE); SetTimer(win, 1, 150, 0); worker = CreateThread(0, 0, work, 0, 0, 0);
}
static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case WM_CTLCOLORSTATIC: SetBkMode((HDC)wp, TRANSPARENT); return (LRESULT)GetSysColorBrush(COLOR_WINDOW);
    case WM_TIMER: SendMessageW(bar, PBM_SETPOS, state == 1 ? MulDiv(done, 850, foot.raw) : 900, 0); return 0;
    case M_STEP: state = 2; EnableWindow(cancel, FALSE); SetWindowTextW(status, L"Copying to your PC and making the shortcuts..."); InvalidateRect(h, 0, TRUE); return 0;
    case M_DONE:
        KillTimer(h, 1); if (quiet) { PostQuitMessage(0); return 0; }
        ShowWindow(bar, SW_HIDE); EnableWindow(cancel, TRUE); SetWindowTextW(cancel, L"Close"); state = 3;
        if (stop) { DestroyWindow(h); return 0; }
        SetWindowPos(status, 0, 0, 0, MulDiv(420, GetDeviceCaps(GetDC(h), LOGPIXELSX), 96), MulDiv(140, GetDeviceCaps(GetDC(h), LOGPIXELSX), 96), SWP_NOMOVE | SWP_NOZORDER);
        if (result) { say(L"OFFICE 360 was not installed", note[0] ? note : L"Windows could not finish the setup."); SetWindowTextW(ok, L"Try again"); state = 0; }
        else { say(L"OFFICE 360 is ready", filesOnly && !typing ? L"The files were copied." : !typing ? L"You find it on the desktop and in the Start menu." : typingBad ? L"You find it on the desktop and in the Start menu.\n\nThe typing tool could not be installed. Run this setup again to try once more." :
            L"You find it on the desktop and in the Start menu.\n\nTo type Sinhala or Tamil, use the small bar at the bottom right of the screen. For Hindi, Urdu, Arabic, Korean, Russian or Japanese, right-click the bar. Alt + ` changes back to English."); SetWindowTextW(ok, L"Open OFFICE 360"); }
        ShowWindow(ok, filesOnly && !result ? SW_HIDE : SW_SHOW); return 0;
    case WM_COMMAND:
        if (LOWORD(wp) == 1) { if (state == 0) start(); else if (state == 3) { wchar_t p[MAX_PATH]; wsprintfW(p, L"%s\\DesktopEditors.exe", target); ShellExecuteW(0, L"open", p, 0, 0, SW_SHOW); DestroyWindow(h); } }
        if (LOWORD(wp) == 2) SendMessageW(h, WM_CLOSE, 0, 0);
        return 0;
    case WM_CLOSE:
        if (state == 2) return 0;
        if (state == 1) { if (MessageBoxW(h, L"Stop the setup?", T, MB_YESNO | MB_ICONQUESTION) == IDYES && state == 1) { stop = 1; SetWindowTextW(status, L"Stopping..."); EnableWindow(cancel, FALSE); } return 0; }
        DestroyWindow(h); return 0;
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(h, m, wp, lp);
}
int WINAPI WinMain(HINSTANCE hi, HINSTANCE pr, LPSTR cl, int sh) {
    int n, i, dpi, want = -1; wchar_t **a = CommandLineToArgvW(GetCommandLineW(), &n); BOOL x64 = FALSE; WNDCLASSW c = {0}; MSG m; HDC d; HWND ic; INITCOMMONCONTROLSEX ic2 = {sizeof ic2, ICC_PROGRESS_CLASS}; RECT r;
#define X(v) MulDiv(v, dpi, 96)
    CoInitializeEx(0, COINIT_APARTMENTTHREADED); InitCommonControlsEx(&ic2); GetModuleFileNameW(0, me, MAX_PATH);
    SHGetFolderPathW(0, CSIDL_LOCAL_APPDATA, 0, 0, target); lstrcatW(target, L"\\Programs\\OFFICE 360");
    for (i = 1; i < n; i++) if (!lstrcmpiW(a[i], L"/S")) quiet = 1; else if (!lstrcmpiW(a[i], L"/update")) update = 1; else if (!lstrcmpiW(a[i], L"/files") && i + 1 < n) { GetFullPathNameW(a[++i], MAX_PATH, target, 0); filesOnly = 1; typing = 0; } else if (!lstrcmpiW(a[i], L"/typing")) want = 1; else if (!lstrcmpiW(a[i], L"/notyping")) want = 0;
    if (want >= 0) typing = want;
    IsWow64Process(GetCurrentProcess(), &x64);
    if (!x64) { if (!quiet) MessageBoxW(0, L"OFFICE 360 needs a 64-bit Windows. This PC has a 32-bit Windows.", T, MB_ICONERROR); return 1; }
    if (!read_foot()) { if (!quiet) MessageBoxW(0, L"This setup file is not complete. Please download or copy it again.", T, MB_ICONERROR); return 1; }
    d = GetDC(0); dpi = GetDeviceCaps(d, LOGPIXELSX); ReleaseDC(0, d); f1 = CreateFontW(-X(24), 0, 0, 0, 600, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI"); f2 = CreateFontW(-X(15), 0, 0, 0, 400, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    c.lpfnWndProc = proc; c.hInstance = hi; c.hIcon = LoadIconW(hi, MAKEINTRESOURCEW(1)); c.hCursor = LoadCursorW(0, (LPCWSTR)IDC_ARROW); c.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1); c.lpszClassName = L"O360Setup"; RegisterClassW(&c);
    r.left = r.top = 0; r.right = X(560); r.bottom = X(300); AdjustWindowRect(&r, WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX, 0); r.right -= r.left; r.bottom -= r.top;
    win = CreateWindowExW(0, L"O360Setup", T, WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX | WS_CLIPCHILDREN, (GetSystemMetrics(SM_CXSCREEN) - r.right) / 2, (GetSystemMetrics(SM_CYSCREEN) - r.bottom) / 2, r.right, r.bottom, 0, 0, hi, 0);
#define ADD(cls, text, style, x, y, w, h, id) CreateWindowExW(0, cls, text, WS_CHILD | (style), X(x), X(y), X(w), X(h), win, (HMENU)(INT_PTR)(id), hi, 0)
    ic = ADD(L"STATIC", 0, WS_VISIBLE | SS_ICON | SS_REALSIZECONTROL, 28, 28, 64, 64, 0); SendMessageW(ic, STM_SETICON, (WPARAM)LoadImageW(hi, MAKEINTRESOURCEW(1), IMAGE_ICON, X(64), X(64), 0), 0);
    big = ADD(L"STATIC", L"Install OFFICE 360", WS_VISIBLE, 112, 26, 420, 36, 0); SendMessageW(big, WM_SETFONT, (WPARAM)f1, 0);
    status = ADD(L"STATIC", L"Documents, spreadsheets, presentations and PDF, without internet. No administrator rights needed. Your files are not changed.", WS_VISIBLE | SS_NOPREFIX, 112, 68, 420, 78, 0); SendMessageW(status, WM_SETFONT, (WPARAM)f2, 0);
    tick = ADD(L"BUTTON", L"Also install typing in Sinhala, Tamil, Hindi and more", WS_VISIBLE | WS_TABSTOP | BS_AUTOCHECKBOX, 112, 160, 420, 26, 3); SendMessageW(tick, WM_SETFONT, (WPARAM)f2, 0); SendMessageW(tick, BM_SETCHECK, typing ? BST_CHECKED : BST_UNCHECKED, 0);
    bar = ADD(PROGRESS_CLASSW, 0, 0, 112, 176, 420, 14, 0); SendMessageW(bar, PBM_SETRANGE32, 0, 1000);
    { HWND l = ADD(L"STATIC", L"A modified version of ONLYOFFICE Desktop Editors, licence GNU AGPL v3. See NOTICE.txt and LICENSE.txt in the program folder.", WS_VISIBLE, 28, 248, 300, 40, 0); HFONT s = CreateFontW(-X(11), 0, 0, 0, 400, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI"); SendMessageW(l, WM_SETFONT, (WPARAM)s, 0); }
    ok = ADD(L"BUTTON", L"Install", WS_VISIBLE | WS_TABSTOP | BS_DEFPUSHBUTTON, 340, 248, 100, 32, 1); SendMessageW(ok, WM_SETFONT, (WPARAM)f2, 0); cancel = ADD(L"BUTTON", L"Cancel", WS_VISIBLE | WS_TABSTOP, 448, 248, 84, 32, 2); SendMessageW(cancel, WM_SETFONT, (WPARAM)f2, 0);
    SetWindowPos(ok, 0, X(296 + 8), X(248), X(136), X(32), SWP_NOZORDER);
    { HWND l = GetWindow(win, GW_CHILD); while (l) { RECT q; GetWindowRect(l, &q); if (q.right - q.left == X(300)) SetWindowPos(l, 0, 0, 0, X(268), X(44), SWP_NOMOVE | SWP_NOZORDER); l = GetWindow(l, GW_HWNDNEXT); } }
    if (quiet) start(); else { ShowWindow(win, SW_SHOW); SetFocus(ok); }
    while (GetMessageW(&m, 0, 0, 0) > 0) if (!IsDialogMessageW(win, &m)) { TranslateMessage(&m); DispatchMessageW(&m); }
    return result ? result : typingBad ? 4 : 0;
}
