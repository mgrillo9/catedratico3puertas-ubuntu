"""Lo que la suite usa de `onnxruntime`, para Windows: MSYS2 trae la DLL pero no el módulo de Python.
Se instala como runtime/lib/python3.x/site-packages/onnxruntime/__init__.py y habla con ort_puente.dll
(ort_puente.c). Mismos nombres que el original, así el código de la suite es uno solo."""

import ctypes as C
import os
import sys
import threading

import numpy as np

_dll = C.CDLL(os.path.join(os.path.dirname(sys.executable), "ort_puente.dll"))
_i64p, _f32p = C.POINTER(C.c_int64), C.POINTER(C.c_float)
_LARGO, _DIMS = 1024, 16
for _nombre, _devuelve, _pide in (
        ("iniciar", C.c_int, [C.c_int, C.c_char_p, C.c_int]),
        ("version", C.c_char_p, []),
        ("abrir", C.c_void_p, [C.c_wchar_p, C.c_int, C.c_int, C.c_char_p, C.c_int]),
        ("cerrar", None, [C.c_void_p]),
        ("entradas", C.c_int, [C.c_void_p]),
        ("salidas", C.c_int, [C.c_void_p]),
        ("nombre", C.c_char_p, [C.c_void_p, C.c_int]),
        ("forma_entrada", C.c_int, [C.c_void_p, C.c_int, _i64p, C.c_int, C.c_char_p, C.c_int]),
        ("correr", C.c_int, [C.c_void_p, C.POINTER(_f32p), C.POINTER(_i64p), C.POINTER(C.c_int),
                             C.POINTER(C.c_void_p), C.c_char_p, C.c_int]),
        ("resultado", C.c_int, [C.c_void_p, C.POINTER(_f32p), _i64p, C.c_int, C.c_char_p, C.c_int]),
        ("soltar", None, [C.c_void_p])):
    _f = getattr(_dll, "puente_" + _nombre)
    _f.restype, _f.argtypes = _devuelve, _pide

__version__ = _dll.puente_version().decode()
_candado = threading.Lock()
_severidad = 3


def _revisar(mal, error):
    if mal:
        raise RuntimeError("onnxruntime: " + error.value.decode("utf-8", "replace"))


def set_default_logger_severity(nivel):
    global _severidad
    _severidad = nivel


class ExecutionMode:
    ORT_SEQUENTIAL = 0


class SessionOptions:
    def __init__(self):
        self.intra_op_num_threads = 0
        self.inter_op_num_threads = 1
        self.execution_mode = ExecutionMode.ORT_SEQUENTIAL
        self._extras = {}

    def add_session_config_entry(self, clave, valor):
        self._extras[clave] = valor


class _Entrada:
    def __init__(self, name, shape):
        self.name, self.shape = name, shape


class InferenceSession:
    def __init__(self, ruta, opciones=None, providers=None):
        self._m = None
        op, error = opciones or SessionOptions(), C.create_string_buffer(_LARGO)
        with _candado:
            _revisar(_dll.puente_iniciar(_severidad, error, _LARGO), error)
        girar = op._extras.get("session.intra_op.allow_spinning", "1") == "1"
        self._m = _dll.puente_abrir(os.path.abspath(ruta), op.intra_op_num_threads, girar, error, _LARGO)
        _revisar(not self._m, error)
        self._entradas = []
        for i in range(_dll.puente_entradas(self._m)):
            forma = (C.c_int64 * _DIMS)()
            n = _dll.puente_forma_entrada(self._m, i, forma, _DIMS, error, _LARGO)
            _revisar(n < 0, error)
            self._entradas.append(_Entrada(_dll.puente_nombre(self._m, i).decode(), list(forma[:n])))

    def __del__(self):
        if self._m:
            _dll.puente_cerrar(self._m)
            self._m = None

    def get_inputs(self):
        return self._entradas

    def run(self, _salidas, datos):
        en = [np.ascontiguousarray(datos[e.name], dtype=np.float32) for e in self._entradas]
        n, error = len(en), C.create_string_buffer(_LARGO)
        formas = [(C.c_int64 * a.ndim)(*a.shape) for a in en]
        salidas = (C.c_void_p * _dll.puente_salidas(self._m))()
        # ctypes suelta el GIL durante la llamada: los demás hilos y la ventana siguen andando.
        _revisar(_dll.puente_correr(self._m, (_f32p * n)(*[a.ctypes.data_as(_f32p) for a in en]),
                                    (_i64p * n)(*[C.cast(f, _i64p) for f in formas]),
                                    (C.c_int * n)(*[a.ndim for a in en]), salidas, error, _LARGO), error)
        try:
            resultados = []
            for v in salidas:
                puntero, forma = _f32p(), (C.c_int64 * _DIMS)()
                d = _dll.puente_resultado(v, C.byref(puntero), forma, _DIMS, error, _LARGO)
                _revisar(d < 0, error)
                forma = tuple(forma[:d])
                if 0 in forma:        # por ejemplo, ninguna patente en la foto
                    resultados.append(np.zeros(forma, np.float32))
                else:
                    resultados.append(np.ctypeslib.as_array(puntero, forma).copy())
            return resultados
        finally:
            for v in salidas:
                _dll.puente_soltar(v)
