"""Prueba en Linux los casos en los que se podría perder un archivo o trabarse un programa.

    python3 herramientas/probar_linux.py

No toca los ajustes ni la papelera de quien la corre: usa una carpeta temporal en su carpeta personal
(la papelera no funciona en /tmp). El equivalente de Windows es windows/probar_runtime.py."""

import os
import subprocess
import sys
import tempfile

from PIL import Image

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAJA = tempfile.TemporaryDirectory(prefix=".prueba-catedratico-", dir=os.path.expanduser("~"))
os.environ["XDG_CONFIG_HOME"] = os.path.join(CAJA.name, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(CAJA.name, "datos")
sys.path.insert(0, RAIZ)

from catedratico import sistema  # noqa: E402
from catedratico.idioma import _, visible  # noqa: E402
from chaupatente import trabajo as chau  # noqa: E402
from filtrandolavoiture import trabajo as filtro  # noqa: E402
from latenola import buscar  # noqa: E402

RARO = os.fsdecode(b"foto \xe9.jpg")            # nombre que no es UTF-8 (discos viejos)


def escribir(*partes, datos=b"x"):
    ruta = os.path.join(*partes)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as f:
        f.write(datos)
    return ruta


def recorrido(t):
    """Ocultos, enlaces, carpetas sin permiso y nombres raros: ni copias falsas ni errores."""
    unica = escribir(t, "real", "única 日本.jpg")
    escribir(t, "real", RARO)
    escribir(t, ".oculta", "única 日本.jpg")
    escribir(t, ".única 日本.jpg")
    escribir(t, "cerrada", "única 日本.jpg")
    os.symlink(os.path.join(t, "real"), os.path.join(t, "enlace"))
    os.symlink(t, os.path.join(t, "real", "vuelta"))
    os.symlink(unica, os.path.join(t, "única 日本.jpg"))
    os.symlink("no-existe", os.path.join(t, "roto.jpg"))
    os.mkfifo(os.path.join(t, "cola.jpg"))
    os.chmod(os.path.join(t, "cerrada"), 0)
    try:
        assert buscar.scan(t) == ([], 2), buscar.scan(t)
        assert len(filtro.scan(t, True)[0]) == 2
        assert len([p for p in chau.find_images([t], True) if "real" in p.split(os.sep)]) == 2
        assert not [p for p in chau.find_images([t], True) if ".oculta" in p or "enlace" in p]
    finally:
        os.chmod(os.path.join(t, "cerrada"), 0o700)


def enlaces_duros(t):
    """El mismo archivo con dos nombres no ocupa de más."""
    a = escribir(t, "a", "x.jpg", datos=b"igual")
    os.makedirs(os.path.join(t, "b"))
    os.link(a, os.path.join(t, "b", "x.jpg"))
    grupos, total = buscar.scan(t)
    assert total == 2 and len(grupos) == 1
    buscar.compare(grupos[0])
    assert grupos[0].state == "iguales" and grupos[0].wasted == 0


def ajustes(t):
    """Se guardan y se leen carpetas con cualquier nombre."""
    for clase, campo in ((buscar.Settings, "last_folder"), (filtro.Settings, "last_src")):
        clase.PATH = os.path.join(t, clase.__module__, "ajustes.json")
        for carpeta in ("/fotos/日本 😀", "/fotos/" + RARO):
            s = clase()
            setattr(s, campo, carpeta)
            s.save()
            assert getattr(clase.load(), campo) == carpeta, (clase.__module__, carpeta)


def papelera(t):
    """Va a la papelera de verdad y se puede recuperar; lo que no se puede mandar, queda donde está."""
    for nombre in ("copia.txt", "日本.txt", RARO):
        ruta = escribir(t, nombre, datos=b"no me pierdas")
        sistema.a_la_papelera(ruta)
        assert not os.path.exists(ruta)
        with open(os.path.join(os.environ["XDG_DATA_HOME"], "Trash", "files", nombre), "rb") as f:
            assert f.read() == b"no me pierdas"
    try:
        sistema.a_la_papelera(os.path.join(t, "no-existe"))
    except Exception:
        pass
    else:
        raise AssertionError("no avisó que el archivo no existe")


def rutas(t):
    assert sistema.ruta_relativa("/a/b/c", "/a") == "b/c"
    assert sistema.ruta_relativa("/a", "/b") == "../a"
    assert not sistema.saltear_carpeta(t, os.path.basename(escribir(t, "x", "y")) and "x")
    assert sistema.saltear_carpeta(t, "no-existe")


def nombres(t):
    """Los nombres que no son UTF-8 se pueden mostrar, y los programas de terminal no se cortan ni se traban."""
    assert visible(RARO) == "foto \ufffd.jpg" and visible("日本 ñ.jpg") == "日本 ñ.jpg"
    assert _("carpeta {x}", x=RARO).isprintable()
    for carpeta in ("a", "b"):
        Image.new("RGB", (320, 240), (90, 140, 60)).save(os.path.join(t, "foto.png"))
        os.makedirs(os.path.join(t, carpeta))
        os.rename(os.path.join(t, "foto.png"), os.path.join(t, carpeta, RARO.replace(".jpg", ".png")))
    for orden in (["latenola", "--listar", t], ["filtrandolavoiture", "--recursivo", "--listar", t],
                  ["chaupatente", "--auto", "--recursivo", "--salida", os.path.join(t, "sal"), t]):
        r = subprocess.run([sys.executable, "-m", *orden], cwd=RAIZ, capture_output=True, timeout=90)
        assert r.returncode == 0 and "foto \ufffd" in r.stdout.decode(), (orden[0], r.stderr.decode()[-300:])


fallas = 0
for prueba in (recorrido, enlaces_duros, ajustes, papelera, rutas, nombres):
    with tempfile.TemporaryDirectory(dir=CAJA.name) as carpeta:
        try:
            prueba(carpeta)
            print(f"  {prueba.__name__:15} OK")
        except Exception as ex:
            fallas += 1
            print(f"  {prueba.__name__:15} FALLÓ  {type(ex).__name__}: {ascii(ex)}")
CAJA.cleanup()
raise SystemExit(bool(fallas))
