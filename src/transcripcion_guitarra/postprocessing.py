"""E08-T02: suavizado temporal por cuerda y eventos de nota."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Sequence

import numpy as np
from scipy.ndimage import uniform_filter1d

from .domain import CLASE_SILENCIO, NUM_CLASES_POR_CUERDA, NUM_CUERDAS, EventoNota, MetadatosFrame


def _mascara_temporal(mascara: Sequence[bool], frames: int) -> np.ndarray:
    validos = np.asarray(mascara)
    if validos.shape != (frames,) or (validos.size and validos.dtype != np.bool_):
        raise ValueError("valid_mask debe ser un vector booleano [T].")
    return validos.astype(bool, copy=False)


@dataclass(frozen=True)
class ConfiguracionSuavizado:
    ventana_frames: int

    def __post_init__(self) -> None:
        if type(self.ventana_frames) is not int or self.ventana_frames < 1 or self.ventana_frames % 2 == 0:
            raise ValueError("ventana_frames debe ser un entero positivo impar.")


class SuavizadorPredicciones:
    """Promedia probabilidades en el tiempo, por separado en cada cuerda y clase."""

    def __init__(self, config: ConfiguracionSuavizado) -> None:
        self.config = config

    def aplicar(self, probabilidades: np.ndarray, valid_mask: Sequence[bool]) -> np.ndarray:
        """Devuelve estados [T,6] con -1 en frames fuera del audio real."""
        probs = np.asarray(probabilidades, dtype=np.float32)
        if probs.ndim != 3 or probs.shape[1:] != (NUM_CUERDAS, NUM_CLASES_POR_CUERDA):
            raise ValueError("Las probabilidades deben tener forma [T,6,21].")
        validos = _mascara_temporal(valid_mask, len(probs))
        reales = probs[validos]
        if (not np.isfinite(reales).all() or np.any(reales < 0)
                or not np.allclose(reales.sum(axis=-1), 1, atol=1e-5)):
            raise ValueError("Cada cuerda de un frame válido debe tener probabilidades que sumen 1.")

        estados = np.full((len(probs), NUM_CUERDAS), -1, dtype=np.int16)
        limites = np.flatnonzero(np.diff(np.r_[False, validos, False]))
        for inicio, fin in limites.reshape(-1, 2):
            filtradas = uniform_filter1d(probs[inicio:fin], self.config.ventana_frames, axis=0, mode="nearest")
            estados[inicio:fin] = filtradas.argmax(axis=-1)
        return estados


def convertir_estados_en_eventos(
    estados: np.ndarray, metadatos: MetadatosFrame, *, duracion_s: float, track_id: str,
) -> list[EventoNota]:
    """Agrupa clases activas consecutivas en intervalos semiabiertos por cuerda."""
    clases = np.asarray(estados)
    tiempos = np.asarray(metadatos.frame_center_s, dtype=np.float64)
    if tiempos.ndim != 1:
        raise ValueError("Se requiere un tiempo y una marca de validez por frame.")
    validos = _mascara_temporal(metadatos.valid_mask, len(tiempos))
    if clases.shape != (len(tiempos), NUM_CUERDAS) or not np.issubdtype(clases.dtype, np.integer):
        raise ValueError("Los estados deben ser enteros con forma [T,6].")
    if (not isfinite(duracion_s) or duracion_s <= 0 or not np.isfinite(tiempos).all()
            or np.any(tiempos < 0) or np.any(np.diff(tiempos) <= 0) or np.any(tiempos[validos] >= duracion_s)):
        raise ValueError("Los centros deben aumentar y los frames válidos deben caer dentro del WAV.")
    if np.any((clases[validos] < CLASE_SILENCIO) | (clases[validos] >= NUM_CLASES_POR_CUERDA)):
        raise ValueError("Los estados de frames válidos deben estar entre 0 y 20.")

    eventos = []
    if not len(tiempos):
        return eventos

    for cuerda, secuencia in enumerate(np.where(validos[:, None], clases, -1).T):
        cambios = np.flatnonzero(secuencia[1:] != secuencia[:-1]) + 1
        limites = np.r_[0, cambios, len(secuencia)]
        for inicio, fin in zip(limites[:-1], limites[1:]):
            clase = int(secuencia[inicio])
            if clase <= CLASE_SILENCIO:
                continue
            offset = min(float(tiempos[fin]), duracion_s) if fin < len(tiempos) else duracion_s
            eventos.append(EventoNota(track_id, cuerda, float(tiempos[inicio]), offset, clase - 1))

    return sorted(eventos, key=lambda evento: (evento.onset_s, evento.string_index))
