/* Puente mínimo entre Python (ctypes) y la API en C de onnxruntime.
 *
 * MSYS2 distribuye onnxruntime.dll pero no su módulo de Python. La suite solo necesita abrir un modelo
 * en la CPU y correrlo con entradas y salidas de números reales (float32): es esto. Lo usa ort_windows.py. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#include <onnxruntime/onnxruntime_c_api.h>

#define PUBLICA __declspec(dllexport)
#define MAX_TENSORES 8

static const OrtApi *api;
static OrtEnv *entorno;

typedef struct {
    OrtSession *sesion;
    size_t entradas, salidas;
    char *nombre_entrada[MAX_TENSORES], *nombre_salida[MAX_TENSORES];
} Modelo;

static int fallo(OrtStatus *st, char *error, int largo)
{
    if (!st) return 0;
    snprintf(error, largo, "%s", api->GetErrorMessage(st));
    api->ReleaseStatus(st);
    return 1;
}
#define SI(llamada) if (fallo((llamada), error, largo)) goto mal

/* Se llama una sola vez, al importar. */
PUBLICA int puente_iniciar(int severidad, char *error, int largo)
{
    if (entorno) return 0;
    api = OrtGetApiBase()->GetApi(ORT_API_VERSION);
    if (!api) { snprintf(error, largo, "onnxruntime.dll es de otra version (%s)", OrtGetApiBase()->GetVersionString()); return 1; }
    SI(api->CreateEnv((OrtLoggingLevel)severidad, "catedratico", &entorno));
    SI(api->DisableTelemetryEvents(entorno));
    return 0;
mal:
    return 1;
}

PUBLICA const char *puente_version(void) { return OrtGetApiBase()->GetVersionString(); }

PUBLICA void puente_cerrar(Modelo *m)
{
    OrtAllocator *a = NULL;
    size_t i;
    if (!m) return;
    if (!fallo(api->GetAllocatorWithDefaultOptions(&a), (char[8]){0}, 8)) {
        for (i = 0; i < m->entradas; i++) if (m->nombre_entrada[i]) a->Free(a, m->nombre_entrada[i]);
        for (i = 0; i < m->salidas; i++) if (m->nombre_salida[i]) a->Free(a, m->nombre_salida[i]);
    }
    if (m->sesion) api->ReleaseSession(m->sesion);
    free(m);
}

PUBLICA Modelo *puente_abrir(const wchar_t *ruta, int hilos, int girar, char *error, int largo)
{
    OrtSessionOptions *op = NULL;
    OrtAllocator *a = NULL;
    size_t i;
    Modelo *m = calloc(1, sizeof(Modelo));
    if (!m) { snprintf(error, largo, "sin memoria"); return NULL; }
    SI(api->CreateSessionOptions(&op));
    SI(api->SetIntraOpNumThreads(op, hilos));
    SI(api->SetInterOpNumThreads(op, 1));
    SI(api->SetSessionExecutionMode(op, ORT_SEQUENTIAL));
    SI(api->SetSessionGraphOptimizationLevel(op, ORT_ENABLE_ALL));
    SI(api->AddSessionConfigEntry(op, "session.intra_op.allow_spinning", girar ? "1" : "0"));
    SI(api->CreateSession(entorno, ruta, op, &m->sesion));
    api->ReleaseSessionOptions(op);
    op = NULL;
    SI(api->GetAllocatorWithDefaultOptions(&a));
    SI(api->SessionGetInputCount(m->sesion, &m->entradas));
    SI(api->SessionGetOutputCount(m->sesion, &m->salidas));
    if (m->entradas > MAX_TENSORES || m->salidas > MAX_TENSORES) {
        snprintf(error, largo, "el modelo tiene demasiadas entradas o salidas");
        m->entradas = m->salidas = 0;
        goto mal;
    }
    for (i = 0; i < m->entradas; i++) SI(api->SessionGetInputName(m->sesion, i, a, &m->nombre_entrada[i]));
    for (i = 0; i < m->salidas; i++) SI(api->SessionGetOutputName(m->sesion, i, a, &m->nombre_salida[i]));
    return m;
mal:
    if (op) api->ReleaseSessionOptions(op);
    puente_cerrar(m);
    return NULL;
}

PUBLICA int puente_entradas(Modelo *m) { return (int)m->entradas; }
PUBLICA int puente_salidas(Modelo *m) { return (int)m->salidas; }
PUBLICA const char *puente_nombre(Modelo *m, int i) { return m->nombre_entrada[i]; }

/* Forma de una entrada (-1 donde es variable). Devuelve la cantidad de dimensiones, o -1. */
PUBLICA int puente_forma_entrada(Modelo *m, int i, int64_t *forma, int max, char *error, int largo)
{
    OrtTypeInfo *tipo = NULL;
    const OrtTensorTypeAndShapeInfo *info;
    size_t n = 0;
    SI(api->SessionGetInputTypeInfo(m->sesion, i, &tipo));
    SI(api->CastTypeInfoToTensorInfo(tipo, &info));
    SI(api->GetDimensionsCount(info, &n));
    if ((int)n > max) { snprintf(error, largo, "demasiadas dimensiones"); goto mal; }
    SI(api->GetDimensions(info, forma, n));
    api->ReleaseTypeInfo(tipo);
    return (int)n;
mal:
    if (tipo) api->ReleaseTypeInfo(tipo);
    return -1;
}

/* Corre el modelo. Las entradas van en el orden del modelo; en `salidas` quedan los resultados. */
PUBLICA int puente_correr(Modelo *m, float **datos, int64_t **formas, const int *dims, OrtValue **salidas,
                          char *error, int largo)
{
    OrtMemoryInfo *mem = NULL;
    OrtValue *en[MAX_TENSORES] = {0};
    size_t i;
    int d, mal_ = 1;
    SI(api->CreateCpuMemoryInfo(OrtArenaAllocator, OrtMemTypeDefault, &mem));
    for (i = 0; i < m->entradas; i++) {
        size_t n = sizeof(float);
        for (d = 0; d < dims[i]; d++) n *= (size_t)formas[i][d];
        SI(api->CreateTensorWithDataAsOrtValue(mem, datos[i], n, formas[i], dims[i],
                                               ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT, &en[i]));
    }
    SI(api->Run(m->sesion, NULL, (const char *const *)m->nombre_entrada, (const OrtValue *const *)en, m->entradas,
                (const char *const *)m->nombre_salida, m->salidas, salidas));
    mal_ = 0;
mal:
    for (i = 0; i < m->entradas; i++) if (en[i]) api->ReleaseValue(en[i]);
    if (mem) api->ReleaseMemoryInfo(mem);
    return mal_;
}

/* Datos y forma de un resultado. Devuelve la cantidad de dimensiones, o -1. */
PUBLICA int puente_resultado(OrtValue *v, float **datos, int64_t *forma, int max, char *error, int largo)
{
    OrtTensorTypeAndShapeInfo *info = NULL;
    ONNXTensorElementDataType tipo;
    size_t n = 0;
    SI(api->GetTensorTypeAndShape(v, &info));
    SI(api->GetTensorElementType(info, &tipo));
    SI(api->GetDimensionsCount(info, &n));
    if (tipo != ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT || (int)n > max) {
        snprintf(error, largo, "resultado de un tipo no previsto (%d)", (int)tipo);
        goto mal;
    }
    SI(api->GetDimensions(info, forma, n));
    SI(api->GetTensorMutableData(v, (void **)datos));
    api->ReleaseTensorTypeAndShapeInfo(info);
    return (int)n;
mal:
    if (info) api->ReleaseTensorTypeAndShapeInfo(info);
    return -1;
}

PUBLICA void puente_soltar(OrtValue *v) { if (v) api->ReleaseValue(v); }
