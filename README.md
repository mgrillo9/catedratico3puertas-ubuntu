# Catedrático 3 Puertas for Ubuntu (pre-release)

**English** · [Español](#español) · [Windows version](https://github.com/mgrillo9/Catedratico3puertas-windows)

Three apps for car photos, in a single window. The AI runs on your computer and your photos never leave it. The interface is available in English and Spanish.

- **Chau Patente**: erases license plates from your photos.
- **Filtrando La Voiture**: sorts car photos from all the others.
- **Late, Nola**: finds duplicate files.

> This is a pre-release: use copies of your photos, not the originals.

## Install

1. Download the `.deb` from [Releases](https://github.com/mgrillo9/catedratico3puertas-ubuntu/releases) (about 365 MB). You don't need the "Source code" files, and there is nothing to compile.
2. Open a terminal in the folder where you saved it and run:

   ```sh
   sudo apt install ./catedratico-3-puertas_*_all.deb
   ```

3. Look for "Catedrático 3 Puertas" in your applications menu.

`apt` installs anything that's missing. To remove it: `sudo apt remove catedratico-3-puertas`.

Requires Python 3.12 and GTK 4.14 or newer. Tested on Ubuntu 26.10.

## Report a problem

Open an [issue](https://github.com/mgrillo9/catedratico3puertas-ubuntu/issues) with your Ubuntu version and what you were doing. Issues are public: don't attach photos with visible plates or faces.

## Build from source

This repository holds the source code. It also builds the portable Windows version (`windows/`).

The AI models (`modelos/*.onnx`) are stored in [Git LFS](https://git-lfs.com): install it **before** cloning. "Download ZIP" may leave them empty.

```sh
sudo apt install git-lfs && git lfs install
git clone https://github.com/mgrillo9/catedratico3puertas-ubuntu.git
cd catedratico3puertas-ubuntu
./build-deb.sh                                   # puts the .deb in the parent folder
sudo apt install ../catedratico-3-puertas_*_all.deb
```

To run it without installing, once you have the [dependencies](build-deb.sh):

```sh
python3 -m catedratico
python3 herramientas/probar_linux.py             # automated tests
```

How it works inside: [LEEME.md](LEEME.md) (in Spanish).

## License

[GPL-3.0](LICENSE): you can use, study, modify and share the suite. If you distribute your own version, you must publish its source code under the same license. The car photos aren't covered by it, and the bundled models and font keep their own licenses: [LICENCIAS.txt](LICENCIAS.txt).

---

# Español

[English](#catedrático-3-puertas-for-ubuntu-pre-release) · **Español** · [Versión para Windows](https://github.com/mgrillo9/Catedratico3puertas-windows)

Tres programas para fotos de autos, en una sola ventana. La IA corre en tu compu y las fotos no salen de ahí. La interfaz está en español e inglés.

- **Chau Patente**: borra las patentes de las fotos.
- **Filtrando La Voiture**: separa las fotos de autos de las demás.
- **Late, Nola**: encuentra archivos repetidos.

> Es una versión preliminar (pre-release): usá copias de tus fotos, no los originales.

## Instalarlo

1. Bajá el `.deb` de [Releases](https://github.com/mgrillo9/catedratico3puertas-ubuntu/releases) (unos 365 MB). Los archivos «Source code» no hacen falta, y no hay que compilar nada.
2. Abrí una terminal en la carpeta donde lo guardaste y corré:

   ```sh
   sudo apt install ./catedratico-3-puertas_*_all.deb
   ```

3. Buscá «Catedrático 3 Puertas» en el menú de aplicaciones.

`apt` instala solo lo que falte. Para sacarlo: `sudo apt remove catedratico-3-puertas`.

Pide Python 3.12 y GTK 4.14 o más nuevos. Probado en Ubuntu 26.10.

## Avisar de un problema

Abrí un [issue](https://github.com/mgrillo9/catedratico3puertas-ubuntu/issues) con tu versión de Ubuntu y qué estabas haciendo. Los issues son públicos: no adjuntes fotos con patentes o caras a la vista.

## Armar el paquete desde el código

Este repositorio tiene el código fuente. También arma la versión portable de Windows (`windows/`).

Los modelos de IA (`modelos/*.onnx`) están en [Git LFS](https://git-lfs.com): hay que instalarlo **antes** de clonar. Con «Download ZIP» pueden venir vacíos.

```sh
sudo apt install git-lfs && git lfs install
git clone https://github.com/mgrillo9/catedratico3puertas-ubuntu.git
cd catedratico3puertas-ubuntu
./build-deb.sh                                   # deja el .deb en la carpeta de arriba
sudo apt install ../catedratico-3-puertas_*_all.deb
```

Para probarlo sin instalar, con las [dependencias](build-deb.sh) ya puestas:

```sh
python3 -m catedratico
python3 herramientas/probar_linux.py             # pruebas automáticas
```

Cómo está hecho por dentro: [LEEME.md](LEEME.md).

## Licencia

[GPL-3.0](LICENSE): podés usar, estudiar, modificar y compartir la suite. Si distribuís una versión propia, tenés que publicar su código fuente con la misma licencia. No incluye las fotos de autos, y los modelos y la letra conservan sus propias licencias: [LICENCIAS.txt](LICENCIAS.txt).
