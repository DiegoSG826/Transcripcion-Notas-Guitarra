"""Ejecuta E08-T01 sobre un WAV y permite guardar la predicción por frame."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from transcripcion_guitarra.inference import ServicioInferencia


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path, help="Grabación WAV externa")
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "inferencia_e08.json")
    parser.add_argument(
        "--checkpoint", type=Path,
        default=ROOT / "reports" / "e06_entrenamiento" / "mejor_crnn.keras",
    )
    parser.add_argument("--salida", type=Path, help="Archivo NPZ nuevo para guardar la predicción")
    args = parser.parse_args()

    try:
        if not args.wav.is_file():
            raise FileNotFoundError(f"No se encontró el WAV: {args.wav}")
        servicio = ServicioInferencia.desde_archivos(args.config, args.checkpoint)
        resultado = servicio.predecir_frames(args.wav)
        tiempos = resultado.metadatos.frame_center_s
        if args.salida:
            metadata = {
                "source_wav": str(resultado.source_wav.resolve()),
                "checkpoint": str(args.checkpoint.resolve()),
                "duration_s": resultado.duration_s,
                "bloques": resultado.bloques,
                "bloques_con_relleno": resultado.bloques_con_relleno,
                "preprocesamiento": asdict(servicio.preprocesador.config),
                "cqt": asdict(servicio.extractor.config),
                "audio": asdict(resultado.configuracion_audio),
            }
            args.salida.parent.mkdir(parents=True, exist_ok=True)
            archivo = args.salida.open("xb")
            try:
                with archivo:
                    np.savez_compressed(
                        archivo,
                        frame_center_s=tiempos,
                        valid_mask=resultado.metadatos.valid_mask,
                        probabilidades=resultado.probabilidades,
                        estados=resultado.estados,
                        metadata=json.dumps(metadata, ensure_ascii=False),
                    )
            except BaseException:
                args.salida.unlink(missing_ok=True)
                raise
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Error de inferencia: {exc}\n")

    print(f"WAV: {resultado.source_wav} ({resultado.duration_s:.3f} s)")
    print(f"Bloques: {resultado.bloques} ({resultado.bloques_con_relleno} con relleno)")
    print(f"Probabilidades [T,6,21]: {resultado.probabilidades.shape}")
    print(f"Centros válidos: {tiempos[0]:.6f} s a {tiempos[-1]:.6f} s")
    if args.salida:
        print(f"Predicción guardada: {args.salida}")


if __name__ == "__main__":
    main()
