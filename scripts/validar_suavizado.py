"""E08-T02: elige la ventana con F1 micro de clases activas en validación."""

from __future__ import annotations

import argparse
import hashlib
import json
from importlib import metadata
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from transcripcion_guitarra.domain import CLASE_SILENCIO
from transcripcion_guitarra.inference import ServicioInferencia
from transcripcion_guitarra.label_policy import CatalogoEtiquetas
from transcripcion_guitarra.postprocessing import ConfiguracionSuavizado, SuavizadorPredicciones
from transcripcion_guitarra.supervision import mascara_supervision


VENTANAS = (1, 3, 5, 7, 9)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=ROOT / "data" / "raw" / "guitarset")
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "inferencia_e08.json")
    parser.add_argument("--checkpoint", type=Path, default=ROOT / "reports/e06_entrenamiento/mejor_crnn.keras")
    parser.add_argument("--salida", type=Path, default=ROOT / "reports/e08_t02/validacion_suavizado.json")
    args = parser.parse_args()

    catalogo = CatalogoEtiquetas.cargar(ROOT)
    ids = sorted(tid for tid, particion in catalogo.particion_por_pista.items() if particion == "validation")
    servicio = ServicioInferencia.desde_archivos(args.config, args.checkpoint)
    from tensorflow import function

    # Reutilizar el mismo grafo de predicción para los bloques de todas las pistas.
    modelo = servicio.modelo
    modelo.predecir_probabilidades = function(modelo.predecir_probabilidades, reduce_retracing=True)
    suavizadores = {n: SuavizadorPredicciones(ConfiguracionSuavizado(n)) for n in VENTANAS}
    tp = dict.fromkeys(VENTANAS, 0)
    activas_predichas = dict.fromkeys(VENTANAS, 0)
    activas_reales = posiciones = excluidas = 0

    for indice, tid in enumerate(ids, 1):
        pista = catalogo.pistas[tid]
        resultado = servicio.predecir_frames(args.data_root / pista["wav_path"])
        if abs(resultado.duration_s - pista["duration_s"]) > catalogo.config.tolerancia_tiempo_s:
            raise ValueError(f"La duración del WAV no coincide con el manifiesto: {tid}")
        metadatos = resultado.metadatos
        referencia = catalogo.alinear_pista(tid, metadatos.frame_center_s, fin_valido_s=resultado.duration_s)
        mascara = mascara_supervision(
            referencia.labels, referencia.valid_mask & metadatos.valid_mask, referencia.label_valid_mask,
        )
        reales = referencia.labels[mascara]
        activas_reales += int(np.count_nonzero(reales > CLASE_SILENCIO))
        posiciones += len(reales)
        excluidas += mascara.size - len(reales)

        for ventana, suavizador in suavizadores.items():
            predichas = suavizador.aplicar(resultado.probabilidades, metadatos.valid_mask)[mascara]
            activas_predichas[ventana] += int(np.count_nonzero(predichas > CLASE_SILENCIO))
            tp[ventana] += int(np.count_nonzero((reales > CLASE_SILENCIO) & (reales == predichas)))
        print(f"Validación {indice}/{len(ids)}: {tid}", flush=True)

    if not activas_reales:
        raise ValueError("La partición de validación no tiene notas supervisadas.")

    resultados = []
    for ventana in VENTANAS:
        aciertos, predichas = tp[ventana], activas_predichas[ventana]
        resultados.append({
            "ventana_frames": ventana,
            "verdaderos_positivos": aciertos,
            "falsos_positivos": predichas - aciertos,
            "falsos_negativos": activas_reales - aciertos,
            "precision_micro_activa": aciertos / predichas if predichas else 0.0,
            "recall_micro_activo": aciertos / activas_reales,
            "f1_micro_activo": 2 * aciertos / (predichas + activas_reales),
        })
    mejor = max(resultados, key=lambda r: (r["f1_micro_activo"], -r["ventana_frames"]))
    reporte = {
        "schema_version": "1.0",
        "particion": "validation",
        "track_ids": ids,
        "posiciones_supervisadas": posiciones,
        "posiciones_excluidas": excluidas,
        "metrica_seleccion": "f1_micro_activo por frame y cuerda; empate a favor de la ventana menor",
        "checkpoint_sha256": hashlib.sha256(args.checkpoint.read_bytes()).hexdigest(),
        "configuracion_inferencia": json.loads(args.config.read_text(encoding="utf-8")),
        "ejecucion_modelo": "tensorflow.function",
        "fuentes_etiquetas": catalogo.procedencia,
        "versiones": {biblioteca: metadata.version(biblioteca) for biblioteca in ("numpy", "scipy", "librosa", "tensorflow")},
        "resultados": resultados,
        "configuracion_elegida": {"ventana_frames": mejor["ventana_frames"]},
    }
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(reporte, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Ventana elegida: {mejor['ventana_frames']} frames. F1 micro activo: {mejor['f1_micro_activo']:.6f}")
    print(f"Reporte: {args.salida}")


if __name__ == "__main__":
    main()
