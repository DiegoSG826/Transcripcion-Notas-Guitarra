"""Interfaz local de E08 para presentar un resultado de inferencia."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

import soundfile as sf
from flask import Flask, render_template, request
from markupsafe import Markup
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from .domain import EventoNota, ResultadoInferencia
from .inference import CHECKPOINT_CRNN, CONFIG_INFERENCIA, CONFIG_SUAVIZADO, ServicioInferencia
from .tablature_generator import ExportadorResultados, GeneradorTablatura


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

NOMBRES_NOTAS = ("C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B")
TIPOS_DESCARGA = {"txt": "text/plain", "csv": "text/csv", "json": "application/json"}


def _segundos(valor: float) -> str:
    entero, fraccion = f"{valor:.3f}".split(".")
    return f"{entero},{fraccion.rstrip('0') or '0'} s"


def _nombre_nota(midi: int) -> str:
    return f"{NOMBRES_NOTAS[midi % 12]}{midi // 12 - 1}"


def _estilizar_tablatura(tablatura: str) -> Markup:
    partes = re.split(r"(^[eBGDAE](?=\|)|[0-9]+)", tablatura, flags=re.MULTILINE)
    for indice in range(1, len(partes), 2):
        texto = partes[indice]
        clase = "traste-tablatura" if texto.isdigit() else "cuerda-tablatura"
        partes[indice] = Markup('<span class="{}">{}</span>').format(clase, texto)
    return Markup("").join(partes)


def create_app(
    transcribir: Callable[[Path], ResultadoInferencia] | None = None,
    *,
    modo_ejemplo: bool = False,
    config_path: str | Path = CONFIG_INFERENCIA,
    checkpoint_path: str | Path = CHECKPOINT_CRNN,
    suavizado_path: str | Path = CONFIG_SUAVIZADO,
) -> Flask:
    """Carga el servicio real en la primera solicitud válida y reutiliza el modelo."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024
    app.jinja_env.filters.update(
        segundos=_segundos, nombre_nota=_nombre_nota, estilizar_tablatura=_estilizar_tablatura,
    )
    exportador = ExportadorResultados()

    if transcribir is None and not modo_ejemplo:
        servicio: ServicioInferencia | None = None
        bloqueo = Lock()

        def transcribir_modelo(wav: Path) -> ResultadoInferencia:
            nonlocal servicio
            with bloqueo:
                if servicio is None:
                    servicio = ServicioInferencia.desde_archivos(
                        config_path, checkpoint_path, suavizado_path=suavizado_path,
                    )
            return servicio.transcribir(wav)

        transcribir = transcribir_modelo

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
        nombre = "arpegio-ejemplo" if ejemplo else secure_filename(Path(archivo).stem) or "transcripcion"
        archivos = exportador.serializar(tablatura, notas)

        return render_template(
            "web_app.html",
            archivo=archivo,
            duracion=duracion,
            tablatura=tablatura,
            tiempos_tablatura=None if ejemplo else GeneradorTablatura.limites_temporales(notas, duracion_s=duracion),
            eventos=exportador.filas_eventos(notas),
            ejemplo=ejemplo,
            modo_ejemplo=transcribir is None,
            descargas={
                formato: dict(nombre=f"{nombre}.{formato}", contenido=texto, tipo=TIPOS_DESCARGA[formato])
                for formato, texto in archivos.items()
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
