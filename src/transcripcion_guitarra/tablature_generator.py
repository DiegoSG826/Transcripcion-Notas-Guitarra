"""E08-T03: representación ASCII y serialización de los mismos eventos."""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Sequence
from math import isfinite
from numbers import Integral
from pathlib import Path
from tempfile import TemporaryDirectory

from .domain import MIDI_CUERDAS_ABIERTAS, NUM_CUERDAS, EventoNota


CUERDAS_ASCII = ("E", "A", "D", "G", "B", "e")
CAMPOS_EVENTO = ("string_index", "string_conventional", "fret", "midi_note", "onset_s", "offset_s")


def _notas_ordenadas(eventos: Sequence[EventoNota]) -> list[EventoNota]:
    notas = [evento for evento in eventos if evento.fret is not None]
    if len({nota.track_id for nota in notas}) > 1:
        raise ValueError("Cada resultado debe contener las notas de una sola grabación.")
    for nota in notas:
        if any(isinstance(valor, bool) or not isinstance(valor, Integral)
               for valor in (nota.string_index, nota.fret)):
            raise ValueError("El índice de cuerda y el traste deben ser enteros.")
        if not isfinite(nota.onset_s) or not isfinite(nota.offset_s) or nota.onset_s < 0:
            raise ValueError("Los tiempos de las notas deben ser finitos y estar dentro del WAV.")
    return sorted(notas, key=lambda nota: (nota.onset_s, nota.string_index))


class GeneradorTablatura:
    """Dibuja cada intervalo entre cambios de nota en una columna de dos caracteres."""

    @staticmethod
    def limites_temporales(eventos: Sequence[EventoNota], *, duracion_s: float) -> list[float]:
        """Devuelve el inicio de cada columna y el final del audio."""
        if isinstance(duracion_s, bool) or not isfinite(duracion_s) or duracion_s <= 0:
            raise ValueError("La duración del WAV debe ser positiva y finita.")

        limites = {0.0, duracion_s}
        for nota in eventos:
            if nota.fret is None:
                continue
            if nota.offset_s > duracion_s:
                raise ValueError("Una nota termina después del final del WAV.")
            limites.update((nota.onset_s, nota.offset_s))
        return sorted(limites)

    def generar(self, eventos: Sequence[EventoNota], *, duracion_s: float) -> str:
        notas = _notas_ordenadas(eventos)
        limites = self.limites_temporales(notas, duracion_s=duracion_s)
        columnas = {tiempo: indice for indice, tiempo in enumerate(limites)}
        lineas = [["--"] * (len(columnas) - 1) for _ in range(NUM_CUERDAS)]
        for nota in notas:
            inicio, fin = columnas[nota.onset_s], columnas[nota.offset_s]
            linea = lineas[nota.string_index]
            if any(celda != "--" for celda in linea[inicio:fin]):
                raise ValueError("Hay notas solapadas en la misma cuerda.")
            linea[inicio:fin] = [str(nota.fret).ljust(2, "-")] + ["~~"] * (fin - inicio - 1)

        return "\n".join(
            f"{CUERDAS_ASCII[cuerda]}|{'-'.join(lineas[cuerda])}|"
            for cuerda in range(NUM_CUERDAS - 1, -1, -1)
        )


class ExportadorResultados:
    """Entrega textos reutilizables para la CLI y la interfaz web."""

    def filas_eventos(self, eventos: Sequence[EventoNota]) -> list[dict[str, int | float]]:
        return [
            {
                "string_index": int(nota.string_index),
                "string_conventional": NUM_CUERDAS - int(nota.string_index),
                "fret": int(nota.fret),
                "midi_note": MIDI_CUERDAS_ABIERTAS[nota.string_index] + int(nota.fret),
                "onset_s": float(nota.onset_s),
                "offset_s": float(nota.offset_s),
            }
            for nota in _notas_ordenadas(eventos)
        ]

    def serializar(self, tablatura_ascii: str, eventos: Sequence[EventoNota]) -> dict[str, str]:
        filas = self.filas_eventos(eventos)
        csv_eventos = io.StringIO(newline="")
        escritor = csv.DictWriter(csv_eventos, fieldnames=CAMPOS_EVENTO, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)
        return {
            "txt": tablatura_ascii.rstrip("\n") + "\n",
            "csv": csv_eventos.getvalue(),
            "json": json.dumps(filas, indent=2, allow_nan=False) + "\n",
        }

    def guardar(self, tablatura_ascii: str, eventos: Sequence[EventoNota], destino: Path) -> None:
        """Publica los tres archivos juntos en una carpeta nueva."""
        destino = destino.absolute()
        if destino.exists() or destino.is_symlink():
            raise FileExistsError(f"La salida ya existe. Indica otra carpeta: {destino}")

        archivos = self.serializar(tablatura_ascii, eventos)
        destino.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".e08_", dir=destino.parent) as temporal:
            paquete = Path(temporal) / "resultado"
            paquete.mkdir()
            for formato, texto in archivos.items():
                nombre = "tablatura" if formato == "txt" else "eventos"
                (paquete / f"{nombre}.{formato}").write_text(texto, encoding="utf-8", newline="\n")
            paquete.rename(destino)
