"""Interfaz local de E08 para presentar un resultado de inferencia."""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Callable, Sequence
from pathlib import Path
from tempfile import TemporaryDirectory

import soundfile as sf
from flask import Flask, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from .domain import MIDI_CUERDAS_ABIERTAS, NUM_CUERDAS, EventoNota, ResultadoInferencia


TABLATURA_EJEMPLO = """e|----------------0---|
B|-------------0------|
G|----------0---------|
D|-------2------------|
A|----2---------------|
E|-0------------------|"""

EVENTOS_EJEMPLO = tuple(
    EventoNota("arpegio", cuerda, inicio, round(inicio + 0.3, 1), traste)
    for cuerda, (inicio, traste) in enumerate(
        ((0.0, 0), (0.4, 2), (0.8, 2), (1.2, 0), (1.6, 0), (2.0, 0))
    )
)

CAMPOS_EVENTO = (
    "string_index", "string_conventional", "fret", "midi_note", "onset_s", "offset_s",
)
NOMBRES_NOTAS = ("C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B")


def _segundos(valor: float) -> str:
    entero, fraccion = f"{valor:.3f}".split(".")
    return f"{entero},{fraccion.rstrip('0') or '0'} s"


def _nombre_nota(midi: int) -> str:
    return f"{NOMBRES_NOTAS[midi % 12]}{midi // 12 - 1}"


def create_app(transcribir: Callable[[Path], ResultadoInferencia] | None = None) -> Flask:
    """Recibe el método de inferencia compartido con la CLI cuando esté disponible."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024
    app.jinja_env.filters.update(segundos=_segundos, nombre_nota=_nombre_nota)

    def mostrar_error(mensaje: str, codigo: int):
        return render_template("web_app.html", error=mensaje, modo_ejemplo=transcribir is None), codigo

    def mostrar_resultado(
        archivo: str,
        duracion: float,
        tablatura: str,
        notas: Sequence[EventoNota],
        *,
        ejemplo: bool,
    ):
        eventos = [
            {
                "string_index": nota.string_index,
                "string_conventional": NUM_CUERDAS - nota.string_index,
                "fret": nota.fret,
                "midi_note": MIDI_CUERDAS_ABIERTAS[nota.string_index] + nota.fret,
                "onset_s": nota.onset_s,
                "offset_s": nota.offset_s,
            }
            for nota in notas
            if nota.fret is not None
        ]

        csv_eventos = io.StringIO(newline="")
        escritor = csv.DictWriter(csv_eventos, fieldnames=CAMPOS_EVENTO)
        escritor.writeheader()
        escritor.writerows(eventos)
        nombre = "arpegio-ejemplo" if ejemplo else secure_filename(Path(archivo).stem) or "transcripcion"

        return render_template(
            "web_app.html",
            archivo=archivo,
            duracion=duracion,
            tablatura=tablatura,
            eventos=eventos,
            ejemplo=ejemplo,
            modo_ejemplo=transcribir is None,
            descargas={
                "txt": dict(nombre=f"{nombre}.txt", contenido=tablatura + "\n", tipo="text/plain"),
                "csv": dict(nombre=f"{nombre}.csv", contenido=csv_eventos.getvalue(), tipo="text/csv"),
                "json": dict(
                    nombre=f"{nombre}.json",
                    contenido=json.dumps(eventos, indent=2) + "\n",
                    tipo="application/json",
                ),
            },
        )

    @app.errorhandler(RequestEntityTooLarge)
    def carga_demasiado_grande(_error):
        return mostrar_error("La carga supera el límite de 64 MiB.", 413)

    @app.get("/")
    def inicio():
        if transcribir is None and request.args.get("ejemplo") == "1":
            return mostrar_resultado("arpegio.wav", 3.0, TABLATURA_EJEMPLO, EVENTOS_EJEMPLO, ejemplo=True)
        return render_template("web_app.html", modo_ejemplo=transcribir is None)

    @app.post("/transcribir")
    def procesar_wav():
        archivos = request.files.getlist("wav")
        if len(archivos) != 1 or len(request.files) != 1 or not archivos[0].filename:
            return mostrar_error("Selecciona un solo archivo WAV.", 400)

        archivo = archivos[0]
        nombre = Path(archivo.filename).name
        if Path(nombre).suffix.lower() != ".wav":
            return mostrar_error("Selecciona un archivo con extensión .wav.", 400)

        with TemporaryDirectory(prefix="transcripcion_guitarra_") as directorio:
            ruta = Path(directorio) / "entrada.wav"
            try:
                archivo.save(ruta)
                info = sf.info(ruta)
            except (OSError, RuntimeError):
                return mostrar_error("No se pudo leer el WAV. Selecciona un archivo de audio válido.", 400)

            if info.format not in {"WAV", "WAVEX", "RF64"} or info.frames == 0:
                return mostrar_error("El archivo debe ser un WAV con al menos una muestra de audio.", 400)

            if transcribir is None:
                return mostrar_resultado(
                    nombre, info.duration, TABLATURA_EJEMPLO, EVENTOS_EJEMPLO, ejemplo=True,
                )

            try:
                resultado = transcribir(ruta)
            except FileNotFoundError:
                return mostrar_error("Falta el checkpoint del modelo o su configuración.", 503)
            except Exception:
                app.logger.exception("Falló el servicio de inferencia")
                return mostrar_error("La transcripción falló. Revisa la configuración e inténtalo de nuevo.", 500)

            return mostrar_resultado(nombre, info.duration, resultado.tablatura_ascii, resultado.events, ejemplo=False)

    return app
