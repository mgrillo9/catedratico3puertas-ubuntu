/* Lanzador de «Catedrático 3 Puertas» para Windows.
 *
 * Se compila una vez por programa:  gcc -mwindows -municode -DPROGRAMA=L"chau-patente" lanzador.c
 * Solo abre   runtime\bin\pythonw.exe  app\winstart.py  <programa>  <argumentos>
 * con lo mínimo del entorno; el resto lo prepara winstart.py. */
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <stdlib.h>
#include <wchar.h>

#ifndef PROGRAMA
#define PROGRAMA L"catedratico"
#endif

static void fallo(const wchar_t *texto)
{
    MessageBoxW(NULL, texto, L"Catedrático 3 Puertas", MB_OK | MB_ICONERROR);
}

int WINAPI wWinMain(HINSTANCE instancia, HINSTANCE previa, PWSTR argumentos, int mostrar)
{
    wchar_t exe[MAX_PATH], base[MAX_PATH], runtime[MAX_PATH + 16], pythonw[MAX_PATH + 32];
    wchar_t script[MAX_PATH + 32];
    wchar_t *barra, *path_viejo, *path_nuevo, *linea;
    DWORD n, tam_path;
    size_t largo;
    STARTUPINFOW inicio;
    PROCESS_INFORMATION proceso;

    (void)instancia; (void)previa; (void)mostrar;

    n = GetModuleFileNameW(NULL, exe, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) {
        fallo(L"La ruta de esta carpeta es demasiado larga. Movela a una más corta, por ejemplo C:\\Catedratico.\n\n"
              L"This folder's path is too long. Move it to a shorter one, such as C:\\Catedratico.");
        return 1;
    }
    wcscpy(base, exe);
    barra = wcsrchr(base, L'\\');
    if (barra) *barra = 0;

    _snwprintf(runtime, MAX_PATH + 16, L"%ls\\runtime", base);
    _snwprintf(pythonw, MAX_PATH + 32, L"%ls\\bin\\pythonw.exe", runtime);
    _snwprintf(script, MAX_PATH + 32, L"%ls\\app\\winstart.py", base);
    if (GetFileAttributesW(pythonw) == INVALID_FILE_ATTRIBUTES || GetFileAttributesW(script) == INVALID_FILE_ATTRIBUTES) {
        fallo(L"Faltan archivos de la carpeta (runtime\\bin\\pythonw.exe o app\\winstart.py).\n\n"
              L"Copiá la carpeta completa, sin sacar el .exe de su lugar.\n"
              L"Files are missing: copy the whole folder and keep the .exe in its place.");
        return 1;
    }

    /* PATH con runtime\bin primero, para que se carguen las DLL de esta carpeta y no otras. */
    tam_path = GetEnvironmentVariableW(L"PATH", NULL, 0);
    path_viejo = (wchar_t *)calloc(tam_path + 1, sizeof(wchar_t));
    path_nuevo = (wchar_t *)calloc(tam_path + MAX_PATH + 32, sizeof(wchar_t));
    if (!path_viejo || !path_nuevo) return 1;
    if (tam_path) GetEnvironmentVariableW(L"PATH", path_viejo, tam_path + 1);
    _snwprintf(path_nuevo, tam_path + MAX_PATH + 31, L"%ls\\bin;%ls", runtime, path_viejo);
    SetEnvironmentVariableW(L"PATH", path_nuevo);
    SetEnvironmentVariableW(L"PYTHONHOME", runtime);
    SetEnvironmentVariableW(L"PYTHONUTF8", L"1");

    largo = wcslen(pythonw) + wcslen(script) + wcslen(PROGRAMA) + (argumentos ? wcslen(argumentos) : 0) + 32;
    linea = (wchar_t *)calloc(largo, sizeof(wchar_t));
    if (!linea) return 1;
    _snwprintf(linea, largo - 1, L"\"%ls\" \"%ls\" %ls %ls", pythonw, script, PROGRAMA, argumentos ? argumentos : L"");

    ZeroMemory(&inicio, sizeof(inicio));
    inicio.cb = sizeof(inicio);
    ZeroMemory(&proceso, sizeof(proceso));
    if (!CreateProcessW(pythonw, linea, NULL, NULL, FALSE, 0, NULL, NULL, &inicio, &proceso)) {
        fallo(L"No se pudo abrir el programa / The program could not be opened (CreateProcess).");
        return 1;
    }
    CloseHandle(proceso.hThread);
    CloseHandle(proceso.hProcess);
    return 0;
}
