"""Ejecuta E08-T03 sobre los eventos JSON de E08-T02."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from transcripcion_guitarra.domain import EventoNota
from transcripcion_guitarra.tablature_generator import ExportadorResultados, GeneradorTablatura


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("eventos", type=Path, help="JSON producido por probar_eventos.py")
    parser.add_argument("--salida", type=Path, required=True, help="Carpeta nueva para TXT, CSV y JSON")
    args = parser.parse_args()

    try:
        destino = args.salida.absolute()
        if destino.exists() or destino.is_symlink():
            raise FileExistsError(f"La salida ya existe. Indica otra carpeta: {destino}")
        resultado = json.loads(args.eventos.read_text(encoding="utf-8"))
        eventos = [EventoNota(**registro) for registro in resultado["eventos"]]
        tablatura = GeneradorTablatura().generar(eventos, duracion_s=resultado["duration_s"])
        archivos = ExportadorResultados().serializar(tablatura, eventos)
        destino.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".e08_t03_", dir=destino.parent) as temporal:
            paquete = Path(temporal) / "resultado"
            paquete.mkdir()
            for formato, texto in archivos.items():
                nombre = "tablatura" if formato == "txt" else "eventos"
                (paquete / f"{nombre}.{formato}").write_text(texto, encoding="utf-8", newline="\n")
            paquete.rename(destino)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"Error al exportar la tablatura: {exc}\n")

    print(f"Tablatura y eventos guardados en {destino}")


if __name__ == "__main__":
    main()
