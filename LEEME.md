# Catedrático 3 Puertas (v0.9.1, en prueba)

Suite para amantes de los autos: tres programas GTK4 + Python en **una sola ventana**, en español
e inglés. Las fotos de quien la usa nunca salen de su compu: lo único que se conecta es el botón «El Auto del Día», al tocarlo. La portada (`catedratico-3-puertas`) muestra tres puertas (también con las
teclas 1, 2 y 3) y, desde cualquier programa, la barra de arriba pasa a los otros o vuelve a la portada.

| Programa | Comando | Módulo | Qué hace |
|----------|---------|--------|----------|
| Chau Patente | `chau-patente` | `chaupatente/` | Borra patentes rellenando con el fondo (YOLO + LaMa) |
| Filtrando La Voiture | `filtrando-la-voiture` | `filtrandolavoiture/` | Separa con IA (CLIP) las fotos de autos del resto |
| Late, Nola | `late-nola` | `latenola/` | Muestra los archivos que se llaman igual y tira las copias idénticas de más |

## Cómo está armada

Lo común vive en `catedratico/`:

| Archivo | Para qué |
|---|---|
| `programas.py` | la lista de programas y el **usuario de Instagram** del enlace «Contacto» (`INSTAGRAM`, sin la @; vacío = no se muestra) |
| `ventana.py` | la ventana, la barra para cambiar de programa, el cierre y la clase `Pagina` que hereda cada programa |
| `portada.py`, `fondo.jpg` | la portada con la frase; el fondo y los íconos se dibujan con `arte/generar.py` |
| `autos.py`, `fotos/` | los autos al azar de la portada (30 fotos) y «El Auto del Día», que elige entre esas y las 300 de `fotos/coleccion/`, o trae otra de la carpeta pública `FOTOS` de `programas.py` (vacía = sin internet) |
| `estilo.css`, `estilo.py`, `letras/` | el diseño «Revista '90» de toda la suite y su letra, Ubuntu Sans (abajo) |
| `idioma.py`, `textos_en.py` | los idiomas (abajo) |
| `equipo.py` | el escaneo de la compu y los perfiles de esfuerzo que salen de él |
| `sistema.py` | prioridad, suspensión y memoria, en Linux y en Windows |
| `ajustes.py`, `__init__.py` | ajustes guardados y `VERSION` |

Pasar de un programa a otro no cierra nada: si uno está trabajando sigue de fondo, con una ruedita
en su botón. Tras un minuto sin fotos, los modelos se sueltan (de unos 2,8 GB a 0,4 GB de memoria).
Atajos: Ctrl+0 portada; Ctrl+1, 2 y 3 programas; Ctrl+O abrir; Ctrl+S guardar; Ctrl+F buscar.

**Sumar un programa:** agregarlo a `programas.py`, crear su módulo con una clase `Vista(ventana.Pagina)`
en `app.py`, y sumar su `.desktop`, su ícono y su línea en `build-deb.sh`.

**Idiomas:** los textos se escriben en español dentro de `_("…")`, y su versión en inglés va en
`textos_en.py`. `python3 herramientas/revisar_textos.py` avisa si falta alguno (`build-deb.sh` lo corre
y no arma el paquete si falta). El idioma se cambia en vivo y queda guardado; la primera vez se toma el del
sistema. Las opciones de la terminal (`--rendimiento Leve`, `--luz Spotter`…) no cambian con el idioma.

**Diseño («Revista '90»):** todo el estilo está en `catedratico/estilo.css`; los programas no traen CSS
propio. `estilo.py` fija el tema «Default» de GTK en modo claro (si la suite tomara el tema del sistema,
cada compu la mostraría distinta, y con Yaru, Mint-Y o un tema oscuro el estilo claro se rompe), y carga
la letra de `letras/` por si la compu no la tiene (si falla, usa Segoe UI o la del sistema). Ubuntu Sans
viaja sin modificar y con su licencia: la Ubuntu Font Licence exige no cambiarle el nombre si se la toca.
El CSS usa solo lo que entiende GTK 4.14 (Ubuntu 24.04, Mint 22): `@define-color` y `alpha()`, sin
`var()`, `color-mix()` ni `rgb(from …)`. Probado con GTK 4.24; con 4.14 no se pudo probar.

**Escaneo del equipo:** en cada arranque (menos de 1 ms) se miran el procesador, los núcleos rápidos y
los de bajo consumo, y la memoria; de ahí salen cuántas fotos a la vez y con cuántos hilos trabaja cada
perfil. Late, Nola compara varios archivos a la vez solo si la carpeta está en un SSD. Se ve en el botón
de la computadora, arriba a la derecha. Ya no hace falta una versión aparte para la i5.

## Formatos de foto

Chau Patente y Filtrando La Voiture abren JPEG, PNG, WebP y **HEIC/HEIF** (iPhone y varios
Android). El HEIC lo decodifica GdkPixbuf con `heif-gdk-pixbuf` y `libheif-plugin-libde265`
(dependencias del paquete; `python3-pillow-heif` no existe en Ubuntu). Chau Patente guarda en
JPEG, WebP o PNG: no escribe HEIC. Al exportar un HEIC con «Conservar datos de cámara», se
copia su EXIF (sin la ubicación GPS) al JPEG.

**Nombres al guardar:** cada foto tapada se llama como la original, con la extensión del formato de
salida. Si en una carpeta hay dos fotos con el mismo nombre y distinta extensión (el iPhone deja
`IMG_1234.HEIC` e `IMG_1234.JPG`), la que no tiene esa extensión lleva la suya en el nombre:
`IMG_1234.jpg` e `IMG_1234 (HEIC).jpg`. Si fotos de carpetas distintas van a una misma carpeta de
salida, la segunda sale `IMG_1234 (2).jpg`. Nunca se pisa una foto con otra (`output_path` y
`destination` en `chaupatente/trabajo.py`). Al procesar una carpeta de nuevo se saltean las que ya
tienen su versión tapada; lo guardado con versiones anteriores a la 0.9 queda como estaba.

**Copiar o sobrescribir:** se elige en el botón de la barra para cambiar de programa, junto a los de guardar. De fábrica
se hacen copias. Al sobrescribir (`save_over`), el original va antes a la papelera; si no se puede, no se toca. La foto
conserva su formato, los HEIC salen como copia y las que no tienen cambios no se reescriben. Después de reemplazarla, la
foto queda sin ediciones pendientes: ya están en el archivo. En la terminal: `--sobrescribir`.

**Cómo busca patentes** (`PlateDetector.detect` en `chaupatente/core.py`): mira la foto entera, después por mitades y
después de cerca, en pedazos. Lo que solo aparece de cerca se vuelve a mirar con lo que lo rodea y queda si el detector lo
confirma (así no tapa carteles ni logos). Las cajas cortadas de una misma patente se juntan.

## Armar e instalar

```sh
./build-deb.sh          # deja ../catedratico-3-puertas_<versión>_all.deb
sudo apt install ../catedratico-3-puertas_0.9.0_all.deb
```

La versión se cambia en `catedratico/__init__.py`. Las de prueba terminan en `~pruebaN` (apt las ordena antes de la definitiva) y pueden
sumar más fotos a las de `fotos/coleccion/`: `COLECCION=carpeta ./build-deb.sh`, y en Windows `--coleccion=carpeta`.
Las fotos se preparan con `herramientas/preparar_fotos.py` (saca patentes, caras, borrosas y datos de la cámara). El paquete lleva la «época» `1:` (`1:0.9.0`) para que apt
lo reconozca como más nuevo que las versiones privadas, que llegaron a la 1.4.0. **No sacarla nunca.**

Cada programa sigue leyendo los ajustes que tenía. La suite es GPL-3.0 (`LICENSE`); licencias de los modelos y qué cubre cada una: `LICENCIAS.txt`.

Probar sin instalar, desde esta carpeta: `python3 -m catedratico` (o `chaupatente`, `filtrandolavoiture`,
`latenola`; los modelos se buscan en `modelos/`).

**Pruebas:** `python3 herramientas/probar_linux.py` revisa los casos en que se podría perder un archivo o trabarse un
programa (enlaces, ocultos, carpetas sin permiso, papelera, ajustes). Todo nombre de archivo que se **muestre** pasa por
`visible()` de `idioma.py` (`_()` ya lo hace con sus valores): en Linux un nombre puede no ser UTF-8 y GTK no lo acepta.

## Versión de Windows (carpeta portable)

Se arma **desde Linux**, sin Windows (hace falta Wine para el compilador, más `7z`, `zstd` y `objdump`):

```sh
python3 -I windows/paquetes.py ../windows-armado               # baja las librerías de MSYS2 (530 MB, una vez)
python3 windows/armar_en_linux.py ../windows-armado --zip       # deja ../catedratico-3-puertas_<versión>_windows.zip
python3 windows/armar_en_linux.py ../windows-armado --codigo --zip   # solo cambió el código
```

| Archivo de `windows/` | Para qué |
|---|---|
| `paquetes.py` | resuelve, baja y verifica (SHA-256) los paquetes; fija versiones donde MSYS2 está desfasado |
| `armar_en_linux.py` | copia solo las DLL que se usan, compila los `.exe` y arma el `.zip` |
| `ort_puente.c`, `ort_windows.py` | onnxruntime para Python (MSYS2 trae la DLL pero no el módulo) |
| `winstart.py`, `lanzador.c`, `icono.py` | arranque, los `.exe` y sus íconos |
| `probar_runtime.py`, `plantillas/` | autodiagnóstico (`probar.cmd`), `consola.cmd` y `LEEME.txt` para el usuario |

Para tener en cuenta:
- La papelera en Windows es propia (`sistema.a_la_papelera`): la de GTK pregunta por cada archivo y, en pendrives
  y carpetas de red (no tienen papelera), Windows borraría definitivamente. Ahí se avisa y no se toca nada.
- La carpeta tiene que andar en rutas con acentos (`C:\Users\Martín`): probarlo siempre después de tocar `winstart.py`.
- Probado con Wine 10, **nunca en un Windows real**. En Wine las letras salen cortadas (pasa con cairo solo, sin la
  suite) y cerca del 1% de los arranques se cuelga (dentro del COMCTL32 de Wine): son problemas de Wine.
- Los `.exe` no están firmados: Windows muestra «Windows protegió su PC» la primera vez.

## Dónde queda cada cosa al instalar

- Código: `/usr/lib/python3/dist-packages/{catedratico,chaupatente,filtrandolavoiture,latenola}` y `/usr/bin/`.
- Modelos: `/usr/share/catedratico-3-puertas/` (`plates.onnx`, `lama.onnx`, `clip-vision.onnx`, `textos.npz`).
- Submenú: `/etc/xdg/menus/xfce-applications-merged/` (el que lee XFCE) y `applications-merged/`
  (el estándar), más `/usr/share/desktop-directories/ar.mg.Catedratico3Puertas.directory`.
  Los `.desktop` tienen solo la categoría `X-Catedratico3Puertas`, así no se repiten en Gráficos o Accesorios.

## Late, Nola

Recorre la carpeta y todas sus subcarpetas (sin ocultas ni enlaces simbólicos) y agrupa los
archivos por nombre, sin distinguir mayúsculas. Después compara contenidos en segundo plano,
con prioridad baja: primero por tamaño y, entre los del mismo tamaño, con una huella BLAKE2
del archivo completo. Los enlaces duros cuentan como el mismo archivo (no suman espacio).
Al terminar de comparar quedan tildadas las copias que sobran, según el criterio elegido abajo
a la izquierda («A la papelera:»):
- **Solo las sueltas de arriba** (por defecto): van a la papelera las copias que están sueltas
  directamente en la carpeta elegida, si hay otra igual en alguna subcarpeta. Las de subcarpetas
  no se tocan nunca, aunque la misma foto esté en varias (ahí ya están ordenadas por categoría).
- **Todas menos una**: de cada contenido queda una sola copia (la de la carpeta que elijas con
  «Preferir una carpeta…»; si no, la de ruta más corta y, si empatan, la más antigua).
Se puede destildar o tildar cada copia a mano, pero nunca la última de un contenido, ni archivos
con contenido distinto. Antes de mandar cada una a la papelera se comprueba que no haya cambiado
desde que se comparó y que la copia que se conserva siga ahí. `late-nola --listar CARPETA [--criterio una]` muestra lo mismo en la terminal sin tocar nada.

Detalles de Chau Patente y Filtrando La Voiture (modelos, mediciones, perfiles de esfuerzo):
ver los comentarios en `chaupatente/trabajo.py`, `filtrandolavoiture/trabajo.py` y
`herramientas/textos.py`.
