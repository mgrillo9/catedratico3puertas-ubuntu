"""Los programas de la suite: lo que necesitan la portada, la barra para cambiar de uno a
otro y los accesos del menú. Sumar uno nuevo es agregarlo acá y crear su módulo con una
clase `Vista` (ver ventana.Pagina)."""

from dataclasses import dataclass

from .idioma import N_

SUITE = "Catedrático 3 Puertas"
SUITE_ID = "ar.mg.Catedratico3Puertas"

# El Instagram del autor, sin la @ (el enlace «Contacto» de la portada).
INSTAGRAM = ""

# La carpeta pública con las fotos de «El Auto del Día» (https://…, ver autos.py). Vacía: el botón
# muestra solo las fotos que viajan con la suite, sin conectarse.
FOTOS = ""


@dataclass(frozen=True)
class Programa:
    clave: str          # nombre del módulo de Python
    nombre: str         # marca: no se traduce
    app_id: str         # .desktop, ícono y clase de ventana
    descripcion: str
    color: str          # clase de CSS de su puerta


PROGRAMAS = [
    Programa("chaupatente", "Chau Patente", "ar.mg.ChauPatente",
             N_("Borra las patentes de los autos rellenando con el fondo, y retoca tus fotos."), "azul"),
    Programa("filtrandolavoiture", "Filtrando La Voiture", "ar.mg.FiltrandoLaVoiture",
             N_("Separa las fotos de autos del resto: mueve unas y manda las otras a la papelera."), "verde"),
    Programa("latenola", "Late, Nola", "ar.mg.LateNola",
             N_("Encuentra los archivos repetidos de tus copias de seguridad y libera espacio."), "naranja"),
]
POR_CLAVE = {p.clave: p for p in PROGRAMAS}
