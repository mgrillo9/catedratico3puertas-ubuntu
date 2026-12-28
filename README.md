# Catedrático 3 Puertas para Linux (beta)

Tres programas para fotos de autos, en una sola ventana. La IA corre en tu compu y las fotos no salen de ahí.

- **Chau Patente**: borra las patentes de las fotos.
- **Filtrando La Voiture**: separa las fotos de autos de las demás.
- **Late, Nola**: encuentra archivos repetidos.

## Instalarlo

1. Bajá el `.deb` de [Releases](https://github.com/mgrillo9/catedratico3puertas-ubuntu/releases). No hace falta clonar ni compilar nada.
2. Abrí una terminal en la carpeta donde lo bajaste y corré:

   ```sh
   sudo apt install ./catedratico-3-puertas_*_all.deb
   ```

3. Buscá «Catedrático 3 Puertas» en el menú de aplicaciones.

`apt` instala solo lo que falte. Para sacarlo: `sudo apt remove catedratico-3-puertas`.

Pide Python 3.12 o más nuevo y GTK 4.14 o más nuevo. Probado en Ubuntu 26.10 con Python 3.14.

Es una versión de prueba: usá copias de tus fotos, no los originales.

## Armar el paquete desde el código

Este repo es el código fuente. También arma la versión portable de Windows (`windows/`).

Los modelos de IA (`modelos/*.onnx`) están en [Git LFS](https://git-lfs.com): hay que tenerlo **antes** de clonar. Con «Download ZIP» pueden venir vacíos.

```sh
sudo apt install git-lfs && git lfs install
git clone https://github.com/mgrillo9/catedratico3puertas-ubuntu.git
cd catedratico3puertas-ubuntu
./build-deb.sh                                   # deja el .deb en la carpeta de arriba
sudo apt install ../catedratico-3-puertas_*_all.deb
```

## Probar sin instalar

```sh
python3 -m catedratico
python3 herramientas/probar_linux.py             # enlaces, ocultos, papelera, ajustes y nombres raros
```

Cómo está hecho por dentro: [LEEME.md](LEEME.md). Licencias: [LICENCIAS.txt](LICENCIAS.txt).
