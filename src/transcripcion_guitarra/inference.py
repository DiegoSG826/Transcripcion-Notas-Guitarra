"""E08-T01: predicción por bloques y unión sobre los tiempos del WAV original."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from .cqt_extraction import CQTExtractor, ConfiguracionCQT
from .domain import NUM_CLASES_POR_CUERDA, NUM_CUERDAS, ConfiguracionAudio, MetadatosFrame
from .preprocessing import (
    AudioPreparado,
    AudioPreprocessor,
    ConfiguracionPreprocesamiento,
    SegmentadorAudio,
)

if TYPE_CHECKING:
    from .model_crnn import CRNNTranscriptor


@dataclass(frozen=True)
class PrediccionFrames:
    """Probabilidades [T,6,21] sobre una rejilla única de centros reales."""

    source_wav: Path
    duration_s: float
    configuracion_audio: ConfiguracionAudio
    metadatos: MetadatosFrame
    probabilidades: np.ndarray
    bloques: int
    bloques_con_relleno: int

    @property
    def estados(self) -> np.ndarray:
        """Clases crudas [T,6] en orden de cuerda grave a aguda."""
        return self.probabilidades.argmax(axis=-1).astype(np.int16)


def _interpolar_probabilidades(
    tiempos_bloque: np.ndarray, probabilidades: np.ndarray, tiempos_salida: np.ndarray,
) -> np.ndarray:
    """Interpola entre centros válidos y prolonga el último valor hasta el fin real."""
    derecha = np.minimum(np.searchsorted(tiempos_bloque, tiempos_salida), len(tiempos_bloque) - 1)
    izquierda = np.maximum(derecha - 1, 0)
    distancia = tiempos_bloque[derecha] - tiempos_bloque[izquierda]
    pesos = np.divide(
        tiempos_salida - tiempos_bloque[izquierda], distancia,
        out=np.zeros_like(tiempos_salida), where=distancia > 0,
    )
    pesos = np.clip(pesos, 0, 1).astype(np.float32)[:, None, None]
    return probabilidades[izquierda] * (1 - pesos) + probabilidades[derecha] * pesos


class ServicioInferencia:
    """Procesa un WAV con los mismos módulos de audio, CQT y modelo que E06."""

    def __init__(
        self,
        preprocesador: AudioPreprocessor,
        segmentador: SegmentadorAudio,
        extractor: CQTExtractor,
        modelo: CRNNTranscriptor,
    ) -> None:
        self.preprocesador = preprocesador
        self.segmentador = segmentador
        self.extractor = extractor
        self.modelo = modelo

    @classmethod
    def desde_archivos(
        cls, config_path: str | Path, checkpoint_path: str | Path,
    ) -> ServicioInferencia:
        config = json.loads(Path(config_path).read_text(encoding="utf-8"))
        try:
            audio = ConfiguracionPreprocesamiento(**config["preprocesamiento"])
            cqt = ConfiguracionCQT(**config["cqt"])
        except (KeyError, TypeError) as exc:
            raise ValueError(f"Configuración de inferencia inválida: {exc}") from exc

        checkpoint = Path(checkpoint_path)
        if not checkpoint.is_file():
            raise FileNotFoundError(f"No se encontró el checkpoint: {checkpoint}")

        from .model_crnn import CRNNTranscriptor, ConfiguracionCRNN

        modelo = CRNNTranscriptor.cargar(checkpoint, ConfiguracionCRNN(n_bins=cqt.n_bins))
        if modelo.modelo.input_shape[-2:] != (cqt.n_bins, 1):
            raise ValueError("La entrada del checkpoint es incompatible con las bandas CQT configuradas.")
        return cls(AudioPreprocessor(audio), SegmentadorAudio(audio), CQTExtractor(cqt), modelo)

    def predecir_frames(self, wav_path: str | Path) -> PrediccionFrames:
        """Devuelve un solo frame por instante de la rejilla, sin relleno."""
        fuente = Path(wav_path)
        audio = self.preprocesador.procesar(fuente)
        if not len(audio.samples):
            raise ValueError(f"El WAV no contiene muestras: {fuente}")

        segmentos = self.segmentador.segmentar(audio)
        cqt_config = self.extractor.config
        centros = np.arange(0, len(audio.samples), cqt_config.hop_length) / audio.sample_rate
        # El remuestreo puede redondear hacia arriba la cantidad de muestras.
        centros = centros[centros < audio.duration_original_s]
        forma = (len(centros), NUM_CUERDAS, NUM_CLASES_POR_CUERDA)
        sumas = np.zeros(forma, dtype=np.float32)
        aportes = np.zeros(len(centros), dtype=np.intp)

        for segmento in segmentos:
            fin_real_s = min(segmento.end_s, audio.duration_original_s)
            inicio, fin = np.searchsorted(centros, [segmento.start_s, fin_real_s])
            if inicio >= fin:
                continue

            bloque = AudioPreparado(
                samples=segmento.samples,
                sample_rate=segmento.sample_rate,
                duration_original_s=segmento.valid_samples / segmento.sample_rate,
                transformaciones=audio.transformaciones + ("segmentacion",),
                source=audio.source,
            )
            cqt = self.extractor.extraer(bloque)
            tiempos_bloque = cqt.frame_center_s + segmento.start_s
            validos = (cqt.frame_center_s < bloque.duration_original_s) & (tiempos_bloque < fin_real_s)
            prediccion = np.asarray(
                self.modelo.predecir_probabilidades(cqt.cqt[None, ..., None]), dtype=np.float32,
            )
            if prediccion.shape != (1, len(tiempos_bloque), NUM_CUERDAS, NUM_CLASES_POR_CUERDA):
                raise ValueError("El checkpoint debe producir probabilidades con forma [1,T,6,21].")
            probabilidades = prediccion[0, validos]
            if not len(probabilidades) or not np.isfinite(probabilidades).all():
                raise ValueError("El bloque no produjo probabilidades finitas para sus frames reales.")
            if np.any(probabilidades < 0) or not np.allclose(probabilidades.sum(axis=-1), 1, atol=1e-5):
                raise ValueError("Cada cuerda debe tener probabilidades no negativas que sumen 1.")

            sumas[inicio:fin] += _interpolar_probabilidades(
                tiempos_bloque[validos], probabilidades, centros[inicio:fin],
            )
            aportes[inicio:fin] += 1

        if not len(centros) or np.any(aportes == 0):
            raise ValueError("La segmentación no cubrió todos los centros de frame del WAV.")
        sumas /= aportes[:, None, None]
        return PrediccionFrames(
            source_wav=fuente,
            duration_s=audio.duration_original_s,
            configuracion_audio=ConfiguracionAudio(audio.sample_rate, cqt_config.hop_length, cqt_config.center),
            metadatos=MetadatosFrame(centros, np.ones(len(centros), dtype=bool)),
            probabilidades=sumas,
            bloques=len(segmentos),
            bloques_con_relleno=sum(segmento.padded for segmento in segmentos),
        )
