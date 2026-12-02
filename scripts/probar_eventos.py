"""Ejecuta E08-T02 sobre un archivo NPZ de E08-T01."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from zipfile import BadZipFile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from transcripcion_guitarra.domain import NUM_CUERDAS, MetadatosFrame
from transcripcion_guitarra.postprocessing import (
    ConfiguracionSuavizado,
    SuavizadorPredicciones,
    convertir_estados_en_eventos,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prediccion", type=Path, help="NPZ producido por probar_inferencia.py")
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "suavizado_e08.json")
    parser.add_argument("--salida", type=Path, help="JSON nuevo para guardar la evidencia de eventos")
    args = parser.parse_args()

    try:
        config = ConfiguracionSuavizado(**json.loads(args.config.read_text(encoding="utf-8")))
        with np.load(args.prediccion, allow_pickle=False) as prediccion:
            metadata = json.loads(str(prediccion["metadata"]))
            metadatos = MetadatosFrame(prediccion["frame_center_s"], prediccion["valid_mask"])
            estados = SuavizadorPredicciones(config).aplicar(prediccion["probabilidades"], metadatos.valid_mask)
        track_id = Path(metadata["source_wav"].replace("\\", "/")).stem
        eventos = convertir_estados_en_eventos(
            estados, metadatos, duracion_s=metadata["duration_s"], track_id=track_id,
        )
        if args.salida:
            documento = json.dumps({
                "source_wav": metadata["source_wav"],
                "duration_s": metadata["duration_s"],
                "audio": metadata["audio"],
                "suavizado": asdict(config),
                "eventos": [asdict(evento) for evento in eventos],
            }, indent=2, ensure_ascii=False) + "\n"
            args.salida.parent.mkdir(parents=True, exist_ok=True)
            archivo = args.salida.open("x", encoding="utf-8")
            try:
                with archivo:
                    archivo.write(documento)
            except BaseException:
                args.salida.unlink(missing_ok=True)
                raise
    except (OSError, KeyError, TypeError, ValueError, BadZipFile) as exc:
        parser.exit(1, f"Error al extraer eventos: {exc}\n")

    print(f"Eventos: {len(eventos)} | Ventana: {config.ventana_frames} frames | Audio: {metadata['duration_s']:.3f} s")
    for evento in eventos[:8]:
        cuerda = NUM_CUERDAS - evento.string_index
        print(f"Cuerda {cuerda}, traste {evento.fret}: {evento.onset_s:.3f} a {evento.offset_s:.3f} s")
    if args.salida:
        print(f"Eventos guardados: {args.salida}")


if __name__ == "__main__":
    main()
