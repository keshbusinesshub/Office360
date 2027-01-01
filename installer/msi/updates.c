/* OFFICE360Updates.exe: what "Update now" opens when OFFICE 360 was installed for the whole PC with the .msi file.
   It never goes online and changes nothing: only the administrator can change Program Files. */
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <shlwapi.h>
int WINAPI WinMain(HINSTANCE hi, HINSTANCE pr, LPSTR cl, int sh) {
    wchar_t v[40] = L"", m[400]; DWORD n = sizeof v;
    RegGetValueW(HKEY_LOCAL_MACHINE, L"Software\\OFFICE 360", L"Version", RRF_RT_REG_SZ | RRF_SUBKEY_WOW6464KEY, 0, v, &n);
    wsprintfW(m, L"OFFICE 360%s%s is installed for everybody on this PC.\n\nNew versions are installed by your administrator. You do not have to do anything.", v[0] ? L" " : L"", v);
    MessageBoxW(0, m, L"OFFICE 360 updates", MB_OK | MB_ICONINFORMATION | MB_SETFOREGROUND); return 0;
}
