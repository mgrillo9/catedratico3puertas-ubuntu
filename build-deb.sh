#!/bin/sh
# Genera catedratico-3-puertas_<versión>_all.deb en la carpeta de arriba: la suite con
# Chau Patente, Filtrando La Voiture y Late, Nola, en su propio submenú. Un solo paquete
# sirve para cualquier compu: los perfiles salen del escaneo del equipo.
set -e
cd "$(dirname "$0")"
VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' catedratico/__init__.py)
# La numeración pública arranca en 0.9, pero hubo versiones privadas hasta la 1.4.0. La
# «época» 1: hace que apt la reconozca como más nueva; no se ve en la app ni en el archivo.
EPOCA=1
OUT=$(cd .. && pwd)
python3 herramientas/revisar_textos.py
grep -q '^INSTAGRAM = ""' catedratico/programas.py && \
  echo "AVISO: falta INSTAGRAM en catedratico/programas.py: la portada va a salir sin «Contacto»."
ROOT=$(mktemp -d)
trap 'rm -rf "$ROOT"' EXIT
SHARE=$ROOT/usr/share
PY=$ROOT/usr/lib/python3/dist-packages
mkdir -p "$PY" "$ROOT/DEBIAN" "$ROOT/usr/bin" "$SHARE/catedratico-3-puertas" "$SHARE/applications" \
  "$SHARE/icons/hicolor/scalable/apps" "$SHARE/desktop-directories" "$SHARE/doc/catedratico-3-puertas" \
  "$ROOT/etc/xdg/menus/applications-merged" "$ROOT/etc/xdg/menus/xfce-applications-merged"

# Programas: módulo de Python + comando
for app in catedratico:catedratico-3-puertas chaupatente:chau-patente filtrandolavoiture:filtrando-la-voiture latenola:late-nola; do
  mod=${app%%:*}; cmd=${app#*:}
  mkdir -p "$PY/$mod"
  cp "$mod"/*.py "$PY/$mod/"
  printf '#!/usr/bin/python3\nfrom %s.app import main\nraise SystemExit(main())\n' "$mod" > "$ROOT/usr/bin/$cmd"
done
cp catedratico/fondo.jpg catedratico/estilo.css "$PY/catedratico/"
cp -r catedratico/fotos "$PY/catedratico/"    # los autos de la portada
# Versión de prueba: COLECCION=carpeta ./build-deb.sh suma esas fotos para «El Auto del Día».
if [ -n "$COLECCION" ]; then mkdir -p "$PY/catedratico/fotos/coleccion"; cp "$COLECCION"/*.jpg "$PY/catedratico/fotos/coleccion/"; fi
cp -r catedratico/letras "$PY/catedratico/"   # Ubuntu Sans, con su licencia

# Modelos de IA (los usan Chau Patente y Filtrando La Voiture)
cp modelos/plates.onnx modelos/lama.onnx modelos/clip-vision.onnx modelos/textos.npz "$SHARE/catedratico-3-puertas/"

# Menú: los accesos, sus íconos y el submenú «Catedrático 3 Puertas»
cp packaging/*.desktop "$SHARE/applications/"
cp packaging/*.svg "$SHARE/icons/hicolor/scalable/apps/"
cp packaging/ar.mg.Catedratico3Puertas.directory "$SHARE/desktop-directories/"
cp packaging/ar.mg.Catedratico3Puertas.menu "$ROOT/etc/xdg/menus/applications-merged/"
cp packaging/ar.mg.Catedratico3Puertas.menu "$ROOT/etc/xdg/menus/xfce-applications-merged/"
cp LICENCIAS.txt "$SHARE/doc/catedratico-3-puertas/copyright"

# Sin correo personal: el paquete es público y ese dato lo ve cualquiera que lo baje.
cat > "$ROOT/DEBIAN/control" <<C
Package: catedratico-3-puertas
Version: $EPOCA:$VERSION
Architecture: all
Maintainer: Catedrático 3 Puertas <sin-correo@catedratico3puertas.invalid>
Depends: python3 (>= 3.12), python3-gi, python3-gi-cairo, gir1.2-gtk-4.0 (>= 4.14), python3-numpy, python3-onnxruntime, python3-opencv, python3-pil, gir1.2-gdkpixbuf-2.0, heif-gdk-pixbuf, libheif-plugin-libde265
Conflicts: tapa-patentes, filtra-autos
Replaces: tapa-patentes, filtra-autos
Section: graphics
Priority: optional
Installed-Size: $(du -sk "$ROOT" | cut -f1)
Description: Suite for car spotters / Suite para amantes de los autos
 Three apps in one window, in English and Spanish. Your photos never leave your computer:
  - Chau Patente: erases license plates by filling them in with the background.
  - Filtrando La Voiture: sorts car photos from the rest with AI.
  - Late, Nola: finds duplicate files and trashes the extra copies.
 .
 Tres programas en una sola ventana, en español e inglés. Tus fotos nunca salen de tu compu:
  - Chau Patente: borra las patentes de los autos rellenando con el fondo.
  - Filtrando La Voiture: separa con IA las fotos de autos del resto.
  - Late, Nola: encuentra archivos repetidos y tira las copias de más.
 .
 Only the "Car of the Day" button goes online, to fetch a photo.
 Solo el botón «El Auto del Día» usa internet, para traer una foto.
 .
 Opens / Abre: JPEG, PNG, WebP, HEIC/HEIF.
C
# Permisos estándar de Debian, sin depender del umask de quien arma el paquete.
find "$ROOT" -type d -exec chmod 755 {} +
find "$ROOT" -type f -exec chmod 644 {} +
chmod 755 "$ROOT"/usr/bin/*
# zstd: los modelos casi no comprimen y xz tardaría sin ganar nada.
dpkg-deb --root-owner-group -Zzstd --build "$ROOT" "$OUT/catedratico-3-puertas_${VERSION}_all.deb"
