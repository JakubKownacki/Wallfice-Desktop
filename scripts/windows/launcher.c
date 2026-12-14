#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>
#include <stdio.h>

/* Paths are passed directly to CreateProcessW. Keep the caller's working
   directory so relative document arguments still resolve correctly. */
int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args, int show) {
    wchar_t root[32768], interpreter[32768], command[32768];
    const size_t cap = sizeof(root) / sizeof(*root);
    DWORD length = GetModuleFileNameW(NULL, root, (DWORD)cap);
    if (!length || length >= cap) return 1;
    wchar_t *slash = wcsrchr(root, L'\\');
    if (!slash) return 1;
    *slash = L'\0';
    if (swprintf(interpreter, cap, L"%ls\\runtime\\pythonw.exe", root) < 0 ||
        swprintf(command, cap, L"\"%ls\" -B \"%ls\\start.py\" %ls", interpreter, root, args) < 0)
        return 1;
    STARTUPINFOW startup = { sizeof(STARTUPINFOW) };
    PROCESS_INFORMATION process = { 0 };
    if (!CreateProcessW(interpreter, command, NULL, NULL, FALSE, 0,
                        NULL, NULL, &startup, &process)) {
        MessageBoxW(NULL, L"Nie udało się uruchomić Wallfice. Uruchom ponownie instalator aplikacji.",
                    L"Wallfice", MB_OK | MB_ICONERROR);
        return 1;
    }
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return 0;
}
