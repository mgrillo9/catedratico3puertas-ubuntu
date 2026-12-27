"""Revisa las traducciones: que todo texto marcado con _() o N_() esté en textos_en.py, que
no sobren, que las {variables} coincidan y que no quede texto visible sin marcar.

    python3 herramientas/revisar_textos.py [--faltan]     (--faltan los imprime para pegar)"""

import ast
import glob
import os
import re
import string
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from catedratico.textos_en import EN

VISIBLES = {"label", "tooltip_text", "title", "placeholder_text", "accept_label", "message", "detail", "help",
            "description"}
# Se ven igual en los dos idiomas (marcas, unidades) o son solo de la terminal.
IGUALES = {"Ctrl+S", "Idioma · Language"}


def campos(texto):
    return sorted(c for _l, c, _f, _x in string.Formatter().parse(texto) if c is not None)


def revisar():
    usados, sin_marcar, tapados = {}, [], []
    for ruta in sorted(glob.glob(os.path.join(RAIZ, "*", "*.py"))):
        corto = os.path.relpath(ruta, RAIZ)
        if corto.split(os.sep)[0] in ("herramientas", "arte", "windows", "pruebas"):
            continue
        with open(ruta, encoding="utf-8") as f:
            arbol = ast.parse(f.read())
        for n in ast.walk(arbol):
            if isinstance(n, ast.Call):
                if isinstance(n.func, ast.Name) and n.func.id in ("_", "N_") and n.args:
                    a = n.args[0]
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        usados.setdefault(a.value, f"{corto}:{n.lineno}")
                        if n.func.id == "_":
                            dados = sorted(k.arg for k in n.keywords)
                            if dados != sorted(set(campos(a.value))):
                                tapados.append(f"{corto}:{n.lineno}: variables {dados} para {a.value!r}")
                for k in n.keywords:
                    if k.arg in VISIBLES and isinstance(k.value, (ast.Constant, ast.JoinedStr)) and "{fotos} × {hilos}" not in ast.unparse(k.value) and "VERSION" not in ast.unparse(k.value):
                        v = ast.unparse(k.value)
                        if re.search(r"[A-Za-zÁ-ú]{3}", v) and ast.literal_eval(v) if isinstance(k.value, ast.Constant) else True:
                            if not (isinstance(k.value, ast.Constant) and k.value.value in IGUALES | {""}):
                                sin_marcar.append(f"{corto}:{n.lineno}: {k.arg}={v[:90]}")
            # Un `_` local (for _, x in…) taparía a la función en ese mismo bloque.
            if isinstance(n, ast.FunctionDef):
                asigna = any(isinstance(m, ast.Name) and m.id == "_" and isinstance(m.ctx, ast.Store) for m in ast.walk(n)) \
                    or any(a.arg == "_" for a in n.args.args)
                llama = any(isinstance(m, ast.Call) and isinstance(m.func, ast.Name) and m.func.id == "_" for m in ast.walk(n))
                if asigna and llama:
                    tapados.append(f"{corto}:{n.lineno}: {n.name}() usa `_` como variable y como función")
    faltan = [t for t in usados if t not in EN]
    sobran = [t for t in EN if t not in usados]
    distintas = [t for t in usados if t in EN and campos(t) != campos(EN[t])]
    return usados, faltan, sobran, distintas, sin_marcar, tapados


if __name__ == "__main__":
    usados, faltan, sobran, distintas, sin_marcar, tapados = revisar()
    if "--faltan" in sys.argv:
        for t in faltan:
            print(repr(t))
        raise SystemExit
    for titulo, lista in (("SIN TRADUCIR", faltan), ("SOBRAN en textos_en.py", sobran),
                          ("VARIABLES DISTINTAS", distintas), ("VISIBLE SIN MARCAR", sin_marcar), ("ERRORES", tapados)):
        for t in lista:
            print(f"{titulo}: {t}" + (f"   ({usados[t]})" if t in usados else ""))
    print(f"{len(usados)} textos, {len(faltan)} sin traducir")
    raise SystemExit(bool(faltan or sobran or distintas or sin_marcar or tapados))
