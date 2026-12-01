"""E07: evaluación de una sola pasada sobre test con checkpoint/config congelados."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from transcripcion_guitarra.cqt_extraction import ConfiguracionCQT
from transcripcion_guitarra.model_crnn import ConfiguracionCRNN, CRNNTranscriptor
from transcripcion_guitarra.preprocessing import ConfiguracionPreprocesamiento
from transcripcion_guitarra.supervision import entropia_cruzada_enmascarada
from transcripcion_guitarra.train import ProveedorLotesGuitarSet


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def metricas(confusion: np.ndarray) -> dict:
    soporte = confusion.sum(axis=1)
    tp = np.diag(confusion)
    fp = confusion.sum(axis=0) - tp
    fn = soporte - tp
    precision = np.divide(tp, tp + fp, out=np.zeros(21, dtype=float), where=(tp + fp) > 0)
    recall = np.divide(tp, soporte, out=np.zeros(21, dtype=float), where=soporte > 0)
    f1 = np.divide(2 * precision * recall, precision + recall,
                   out=np.zeros(21, dtype=float), where=(precision + recall) > 0)
    activos = soporte[1:] > 0
    return {
        "exactitud": float(tp.sum() / soporte.sum()) if soporte.sum() else None,
        "macro_f1_clases_con_soporte": float(f1[1:][activos].mean()) if activos.any() else None,
        "por_clase": [
            {"clase": i, "soporte": int(soporte[i]), "precision": float(precision[i]),
             "recall": float(recall[i]), "f1": float(f1[i])}
            for i in range(21)
        ],
        "matriz_confusion": confusion.tolist(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evalúa el checkpoint congelado en el split test.")
    parser.add_argument("--data-root", type=Path, required=True,
                        help="Carpeta con audio_mono-mic/ y anotaciones locales de GuitarSet")
    parser.add_argument("--freeze", type=Path, default=ROOT / "configs/evaluacion_e07.json")
    parser.add_argument("--output", type=Path, default=ROOT / "reports/e07_test/e07_test_resultados.json")
    args = parser.parse_args()
    freeze = json.loads(args.freeze.read_text(encoding="utf-8"))
    checkpoint = (ROOT / freeze["checkpoint"]).resolve()
    if not checkpoint.is_file():
        raise FileNotFoundError(f"No existe el checkpoint congelado: {checkpoint}")
    checkpoint_hash = sha256(checkpoint)
    if checkpoint_hash.lower() != freeze["checkpoint_sha256"].lower():
        raise RuntimeError("El checkpoint cambió desde la congelación; abortando para evitar evaluar otro modelo.")
    for key, hash_key in (("particiones", "particiones_sha256"), ("config_e02", "config_e02_sha256")):
        source = (ROOT / freeze[key]).resolve()
        if sha256(source).lower() != freeze[hash_key].lower():
            raise RuntimeError(f"La fuente congelada {freeze[key]} cambió; abortando evaluación.")

    prep = ConfiguracionPreprocesamiento(**freeze["preprocesamiento"])
    cqt = ConfiguracionCQT(**freeze["cqt"])
    model_cfg = ConfiguracionCRNN(n_bins=cqt.n_bins, **freeze["modelo"])
    model = CRNNTranscriptor.cargar(checkpoint, model_cfg)
    provider = ProveedorLotesGuitarSet(
        data_root=args.data_root, config_json_path=freeze["config_e02"], repo_root=ROOT,
        prep_config=prep, cqt_config=cqt,
    )
    test_ids = provider.pistas_de("test")
    if not test_ids:
        raise RuntimeError("El split test no contiene pistas disponibles; no se generó resultado.")

    confusions = np.zeros((6, 21, 21), dtype=np.int64)
    loss_sum, evaluated = 0.0, 0
    for batch in provider.iterar_lotes("test", batch_size=freeze["batch_size"], mezclar=False):
        probs = model.predecir_probabilidades(batch["x"], training=False).numpy()
        loss = float(entropia_cruzada_enmascarada(
            batch["y"], probs, batch["valid_mask"], batch["label_valid_mask"], from_logits=False
        ))
        pred = probs.argmax(axis=-1)
        mask = batch["valid_mask"][..., None] & batch["label_valid_mask"]
        labels = batch["y"]
        for string in range(6):
            np.add.at(confusions[string], (labels[..., string][mask[..., string]],
                                           pred[..., string][mask[..., string]]), 1)
        n = int(mask.sum())
        loss_sum += loss * n
        evaluated += n

    per_string = [metricas(confusions[s]) for s in range(6)]
    total_confusion = confusions.sum(axis=0)
    result = {
        "schema_version": "1.0", "tarea": "E07-T02", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "runtime": {"python": platform.python_version(), "tensorflow": __import__("tensorflow").__version__,
                    "numpy": np.__version__, "librosa": __import__("librosa").__version__},
        "split": "test", "pistas_test": len(test_ids), "ids_test": test_ids,
        "checkpoint": str(checkpoint.relative_to(ROOT)), "checkpoint_sha256": checkpoint_hash,
        "freeze_sha256": sha256(args.freeze), "splits_sha256": freeze["particiones_sha256"],
        "config_e02_sha256": freeze["config_e02_sha256"], "evaluados_frame_cuerda": evaluated,
        "excluidos_por_padding_o_ambiguedad": "excluidos mediante las máscaras de supervisión",
        "loss": loss_sum / evaluated if evaluated else None,
        "exactitud_global_micro": float(np.trace(total_confusion) / evaluated) if evaluated else None,
        "macro_f1_por_cuerda_promedio": float(np.mean([m["macro_f1_clases_con_soporte"] for m in per_string
                                                       if m["macro_f1_clases_con_soporte"] is not None])),
        "por_cuerda": per_string,
        "limitacion": "Métricas frame a frame; no miden segmentación de eventos ni calidad perceptual de tablatura.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Resultado guardado: {args.output}")
    print(f"Pistas test: {len(test_ids)} | posiciones cuerda evaluadas: {evaluated} | loss: {result['loss']}")


if __name__ == "__main__":
    main()
