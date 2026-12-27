"""Ajustes comunes a toda la suite (por ahora, el idioma). Cada programa guarda aparte
los suyos, en su propia carpeta."""

import json
import os

CONFIG = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
PATH = os.path.join(CONFIG, "catedratico-3-puertas", "ajustes.json")


def leer():
    try:
        with open(PATH, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def guardar(**cambios):
    d = leer()
    d.update(cambios)
    try:
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        tmp = PATH + ".nuevo"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1, ensure_ascii=False)
        os.replace(tmp, PATH)
    except OSError:
        pass  # sin permiso para escribir: se usa igual, solo que no se recuerda
