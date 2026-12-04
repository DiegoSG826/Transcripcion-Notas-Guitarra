"""Transcribe un WAV y guarda su tablatura y eventos en TXT, CSV y JSON."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from transcripcion_guitarra.inference import (
    CHECKPOINT_CRNN,
    CONFIG_INFERENCIA,
    CONFIG_SUAVIZADO,
    ServicioInferencia,
)
from transcripcion_guitarra.tablature_generator import ExportadorResultados


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path, help="Grabación WAV externa")
    parser.add_argument("--salida", type=Path, required=True, help="Carpeta nueva para TXT, CSV y JSON")
    parser.add_argument("--config", type=Path, default=CONFIG_INFERENCIA)
    parser.add_argument("--suavizado", type=Path, default=CONFIG_SUAVIZADO)
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINT_CRNN)
    args = parser.parse_args()

    try:
        if not args.wav.is_file():
            raise FileNotFoundError(f"No se encontró el WAV: {args.wav}")
        if args.salida.exists() or args.salida.is_symlink():
            raise FileExistsError(f"La salida ya existe. Indica otra carpeta: {args.salida}")
        servicio = ServicioInferencia.desde_archivos(
            args.config, args.checkpoint, suavizado_path=args.suavizado,
        )
        resultado = servicio.transcribir(args.wav)
        ExportadorResultados().guardar(resultado.tablatura_ascii, resultado.events, args.salida)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Error al transcribir: {exc}\n")

    print(f"WAV: {resultado.source_wav}")
    print(f"Eventos detectados: {len(resultado.events)}")
    print(f"Tablatura y eventos guardados en {args.salida}")


if __name__ == "__main__":
    main()
