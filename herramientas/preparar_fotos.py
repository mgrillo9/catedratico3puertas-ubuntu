"""Prepara las fotos de «El Auto del Día» para la carpeta pública. No sube nada.

    python3 herramientas/preparar_fotos.py ORIGEN TRABAJO

ORIGEN es una carpeta (o un .zip) con las fotos. En TRABAJO deja:
    publicar/           lo que se sube: las fotos achicadas y lista.json (lo que lee catedratico/autos.py)
    analisis.jsonl      lo que se midió de cada foto; al correrlo de nuevo solo se miran las nuevas
    informe.txt         cuáles quedaron afuera y por qué
    excluir.txt         (a mano) nombres de fotos que no van, uno por línea
    aprobar.txt         (a mano) fotos apartadas por una posible cara que sí pueden ir

Quedan afuera, ante la duda, las que muestran una posible patente o cara, las borrosas u oscuras, las
que no muestran claramente un auto y las casi repetidas. Las publicadas no llevan datos de la cámara ni
ubicación, y su nombre no dice la fecha."""

import base64
import collections
import hashlib
import io
import json
import os
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
EXT = (".jpg", ".jpeg", ".png", ".webp")
MIRAR, PUBLICA, CALIDAD = 1600, 1280, 78            # lado largo al analizar y al publicar
PATENTE, AUTO, NITIDEZ, LUZ, CARA = 0.25, 0.80, 160, 35, 2.0
PARTE = 500                                         # lado de los pedazos del repaso de patentes
IGUALES, VECINAS = 0.96, 6                          # parecido, y entre cuántas fotos seguidas se busca


def preparar(origen, salida):
    global leer, SALIDA, np, cv2, Image, ImageOps, core, ia, clasificador, detector, frente, perfil
    os.nice(10)
    import cv2
    import numpy as np
    from PIL import Image, ImageOps

    from chaupatente import core
    from filtrandolavoiture import ia
    cv2.setNumThreads(1)
    SALIDA, detector, clasificador = salida, None, ia.Classifier(threads=1)
    frente, perfil = (cv2.CascadeClassifier(f"{AQUI}/caras/haarcascade_{n}.xml") for n in ("frontalface_alt2", "profileface"))
    if os.path.isdir(origen):
        def leer(nombre):
            with open(os.path.join(origen, nombre), "rb") as f:
                return f.read()
    else:
        leer = zipfile.ZipFile(origen).read


def _caras(gris):
    """[x1, y1, x2, y2, confianza] de cada posible cara, de frente o de perfil (hacia los dos lados)."""
    halladas, ancho = [], gris.shape[1]
    for cascada, imagen, espejo in ((frente, gris, False), (perfil, gris, False), (perfil, cv2.flip(gris, 1), True)):
        cajas, _niveles, pesos = cascada.detectMultiScale3(imagen, 1.1, 4, minSize=(26, 26), outputRejectLevels=True)
        for (x, y, w, h), p in zip(cajas, pesos):
            x = ancho - x - w if espejo else x
            halladas.append([int(x), int(y), int(x + w), int(y + h), round(float(np.ravel(p)[0]), 2)])
    return halladas


def mirar(nombre, sabido):
    """Mide la foto y deja la versión para publicar. `sabido`: lo que ya se había medido."""
    global detector
    d = dict(sabido, n=nombre)
    try:
        im = Image.open(io.BytesIO(leer(nombre)))
        if im.format == "JPEG":
            im.draft("RGB", (MIRAR, MIRAR))
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((MIRAR, MIRAR), Image.LANCZOS)
        if "pat" not in d:
            detector = detector or core.PlateDetector(threads=1, spin=False)
            d["pat"] = [[round(v) for v in (b.x1, b.y1, b.x2, b.y2)] + [round(float(b.score), 2)]
                        for b in detector.detect(im, PATENTE)]
        chica = im.copy()
        chica.thumbnail((800, 800))
        gris = cv2.cvtColor(np.asarray(chica), cv2.COLOR_RGB2GRAY)
        d["luz"], d["nitidez"] = float(gris.mean()), float(cv2.Laplacian(gris, cv2.CV_64F).var())
        d["caras"] = _caras(cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY))
        emb = clasificador.embed(ia.to_input(im)[None])
        prob, cual = clasificador.car_probability(emb)
        d["auto"], d["frase"] = float(prob[0]), clasificador.phrases[int(cual[0])]
        d["emb"] = base64.b64encode(emb[0].astype(np.float16).tobytes()).decode()
        im.thumbnail((PUBLICA, PUBLICA), Image.LANCZOS)
        datos = io.BytesIO()
        im.save(datos, "JPEG", quality=CALIDAD, optimize=True, progressive=True)     # sin exif: no lleva nada
        d["sale"] = hashlib.sha256(datos.getvalue()).hexdigest()[:12] + ".jpg"
        with open(os.path.join(SALIDA, d["sale"]), "wb") as f:
            f.write(datos.getvalue())
        d.pop("error", None)
    except Exception as ex:
        d["error"] = f"{type(ex).__name__}: {ex}"
    return d


def repasar(nombre):
    """Las patentes que se escapan con la foto entera: la vuelve a mirar de a pedazos, agrandados si es chica."""
    global detector
    detector = detector or core.PlateDetector(threads=1, spin=False)
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(leer(nombre)))).convert("RGB")
    f = MIRAR / max(im.size)
    im = im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS)
    cortes = [[round((lado - PARTE) * i / n) for i in range(n + 1)]
              for lado in im.size for n in [max(1, -(-(lado - PARTE) // (PARTE * 3 // 4)))]]
    halladas = [[round(b.x1) + x, round(b.y1) + y, round(b.x2) + x, round(b.y2) + y, round(float(b.score), 2)]
                for x in cortes[0] for y in cortes[1] for b in detector._run(im.crop((x, y, x + PARTE, y + PARTE))) if b.score >= 0.1]
    return nombre, sorted(halladas, key=lambda b: -b[4])


def anotados(ruta):
    if not os.path.exists(ruta):
        return set()
    with open(ruta, encoding="utf-8") as f:
        return {r.strip() for r in f if r.strip() and not r.startswith("#")}


def motivo(d, excluir, aprobar):
    """Por qué no se publica, o None."""
    if d["n"] in excluir:
        return "excluida a mano"
    if "error" in d:
        return "no se pudo abrir"
    if d["pat"] or any(b[4] >= PATENTE for b in d.get("partes", ())):
        return "posible patente"
    if d["n"] not in aprobar and any(c[4] >= CARA for c in d["caras"]):
        return "posible cara"
    if d["auto"] < AUTO:
        return "no es claramente un auto"
    if d["nitidez"] < NITIDEZ:
        return "borrosa"
    return "oscura" if d["luz"] < LUZ else None


def main(origen, trabajo):
    import numpy as np
    todas, publicar = os.path.join(trabajo, "todas"), os.path.join(trabajo, "publicar")
    os.makedirs(todas, exist_ok=True)
    os.makedirs(publicar, exist_ok=True)
    registro = os.path.join(trabajo, "analisis.jsonl")
    sabido = {}
    if os.path.exists(registro):
        with open(registro, encoding="utf-8") as f:
            for linea in f:
                d = json.loads(linea)
                sabido[d["n"]] = d
    if os.path.isdir(origen):
        nombres = [n for n in os.listdir(origen) if n.lower().endswith(EXT)]
    else:
        with zipfile.ZipFile(origen) as z:
            nombres = [n for n in z.namelist() if n.lower().endswith(EXT)]
    faltan = [n for n in nombres if not os.path.exists(os.path.join(todas, sabido.get(n, {}).get("sale", "-")))]
    print(f"{len(nombres)} fotos, {len(faltan)} para mirar", flush=True)
    t = time.time()
    procesos = max(1, min(8, (os.cpu_count() or 2) // 2))
    if faltan:
        with ProcessPoolExecutor(procesos, initializer=preparar, initargs=(origen, todas)) as ex, \
             open(registro, "a", encoding="utf-8") as f:
            for i, h in enumerate(as_completed([ex.submit(mirar, n, sabido.get(n, {})) for n in faltan]), 1):
                d = h.result()
                sabido[d["n"]] = d
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
                if i % 200 == 0:
                    print(f"  {i} de {len(faltan)} ({time.time() - t:.0f} s)", flush=True)

    excluir, aprobar = (anotados(os.path.join(trabajo, n)) for n in ("excluir.txt", "aprobar.txt"))
    repaso = [n for n in nombres if "partes" not in sabido[n] and not motivo(sabido[n], excluir, aprobar)]
    if repaso:
        print(f"{len(repaso)} para repasar patentes de cerca", flush=True)
        with ProcessPoolExecutor(procesos, initializer=preparar, initargs=(origen, todas)) as ex, \
             open(registro, "a", encoding="utf-8") as f:
            for i, (n, partes) in enumerate(ex.map(repasar, repaso, chunksize=4), 1):
                sabido[n]["partes"] = partes
                f.write(json.dumps(sabido[n], ensure_ascii=False) + "\n")
                if i % 200 == 0:
                    print(f"  {i} de {len(repaso)} ({time.time() - t:.0f} s)", flush=True)
    afuera, van = collections.defaultdict(list), []
    for n in sorted(nombres):
        porque = motivo(sabido[n], excluir, aprobar)
        afuera[porque].append(n) if porque else van.append(sabido[n])
    quedan, embs = [], []
    for d in van:       # las tomas seguidas del mismo auto: queda la más nítida
        e = np.frombuffer(base64.b64decode(d["emb"]), np.float16).astype(np.float32)
        igual = next((i for i in range(len(quedan) - 1, max(-1, len(quedan) - 1 - VECINAS), -1) if embs[i] @ e >= IGUALES), None)
        if igual is None:
            quedan.append(d)
            embs.append(e)
        elif d["nitidez"] > quedan[igual]["nitidez"]:
            afuera["casi repetida"].append(quedan[igual]["n"])
            quedan[igual], embs[igual] = d, e
        else:
            afuera["casi repetida"].append(d["n"])

    lista = sorted({d["sale"] for d in quedan})
    for sobra in set(os.listdir(publicar)) - set(lista) - {"lista.json"}:
        if sobra.endswith(".jpg"):
            os.remove(os.path.join(publicar, sobra))
    for n in lista:
        if not os.path.exists(os.path.join(publicar, n)):
            os.link(os.path.join(todas, n), os.path.join(publicar, n))      # no ocupa lugar dos veces
    with open(os.path.join(publicar, "lista.json"), "w", encoding="utf-8") as f:
        json.dump(lista, f, indent=0)
    with open(os.path.join(trabajo, "informe.txt"), "w", encoding="utf-8") as f:
        f.write(f"{len(lista)} fotos para publicar\n")
        for porque, ns in sorted(afuera.items(), key=lambda p: -len(p[1])):
            f.write(f"\n{porque}: {len(ns)}\n" + "".join(f"  {n}\n" for n in ns))
    peso = sum(os.path.getsize(os.path.join(publicar, n)) for n in lista) / 1e6
    print(f"para publicar: {len(lista)} fotos, {peso:.0f} MB; afuera: " + ", ".join(f"{k} {len(v)}" for k, v in afuera.items()))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
