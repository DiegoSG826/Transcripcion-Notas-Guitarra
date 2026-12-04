import csv
import io
import json
import re
import sys
import unittest
import wave
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from transcripcion_guitarra.domain import EventoNota, ResultadoInferencia
from transcripcion_guitarra.tablature_generator import ExportadorResultados
from transcripcion_guitarra.web_app import TABLATURA_EJEMPLO, create_app


def wav_corto():
    archivo = io.BytesIO()
    with wave.open(archivo, "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(1600))
    archivo.seek(0)
    return archivo


class TestWebApp(unittest.TestCase):
    def setUp(self):
        self.cliente = create_app(modo_ejemplo=True).test_client()

    def descargas(self, respuesta):
        pagina = respuesta.get_data(as_text=True)
        bloque = re.search(r'<script type="application/json" id="descargas">(.*?)</script>', pagina)
        self.assertIsNotNone(bloque)
        return json.loads(bloque[1])

    def test_estado_inicial_y_ejemplo_explicito(self):
        inicio = self.cliente.get("/")
        self.assertEqual(inicio.status_code, 200)
        self.assertIn("Ver ejemplo", inicio.get_data(as_text=True))
        self.assertNotIn('id="descargas"', inicio.get_data(as_text=True))
        self.assertNotIn('id="visor-pentagrama"', inicio.get_data(as_text=True))

        ejemplo = self.cliente.get("/?ejemplo=1")
        pagina = ejemplo.get_data(as_text=True)
        self.assertIn("Resultado de ejemplo", pagina)
        tablatura = re.search(r'<pre class="tablatura">(.*?)</pre>', pagina, re.DOTALL)[1]
        self.assertIn('<span class="traste-tablatura">0</span>', tablatura)
        self.assertEqual(re.sub(r"<[^>]+>", "", tablatura), TABLATURA_EJEMPLO)
        self.assertIn('data-duracion="3.0"', ejemplo.get_data(as_text=True))
        self.assertNotIn('id="tiempos-tablatura"', ejemplo.get_data(as_text=True))
        archivos = self.descargas(ejemplo)
        self.assertEqual(archivos["txt"]["contenido"], TABLATURA_EJEMPLO + "\n")
        eventos = json.loads(archivos["json"]["contenido"])
        csv_eventos = list(csv.DictReader(io.StringIO(archivos["csv"]["contenido"])))
        self.assertEqual(len(eventos), 6)
        self.assertEqual(csv_eventos, [{k: str(v) for k, v in evento.items()} for evento in eventos])

    def test_acepta_wav_corto_y_marca_la_salida_como_ejemplo(self):
        respuesta = self.cliente.post("/transcribir", data={"wav": (wav_corto(), "audio.WAV")})
        pagina = respuesta.get_data(as_text=True)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("audio.WAV", pagina)
        self.assertIn("Resultado de ejemplo", pagina)
        self.assertEqual(self.descargas(respuesta)["json"]["nombre"], "arpegio-ejemplo.json")

    def test_rechaza_ausencia_multiples_cargas_y_audio_invalido(self):
        casos = (
            {},
            {"wav": [(wav_corto(), "uno.wav"), (wav_corto(), "dos.wav")]},
            {"wav": (wav_corto(), "audio.mp3")},
            {"wav": (io.BytesIO(b"archivo invalido"), "audio.wav")},
        )
        for datos in casos:
            with self.subTest(datos=datos):
                respuesta = self.cliente.post("/transcribir", data=datos)
                self.assertEqual(respuesta.status_code, 400)
                self.assertNotIn('id="descargas"', respuesta.get_data(as_text=True))

    def test_presenta_y_exporta_el_resultado_del_servicio(self):
        rutas = []

        def transcribir(ruta):
            self.assertTrue(ruta.is_file())
            rutas.append(ruta)
            return ResultadoInferencia(
                ruta, "e|-0-|", (
                    EventoNota("audio", 5, 0.0, 0.1, 0),
                    EventoNota("audio", 4, 0.0, 0.1, None),
                ), Path("config.json"), Path("modelo.keras"),
            )

        cliente = create_app(transcribir).test_client()
        respuesta = cliente.post("/transcribir", data={"wav": (wav_corto(), "audio.wav")})
        pagina = respuesta.get_data(as_text=True)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("Transcripción lista", pagina)
        self.assertNotIn("Resultado de ejemplo", pagina)
        self.assertLess(pagina.index('id="titulo-tablatura"'), pagina.index('id="titulo-pentagrama"'))
        self.assertLess(pagina.index('id="titulo-pentagrama"'), pagina.index('id="titulo-eventos"'))
        self.assertIn('data-duracion="0.1"', pagina)
        self.assertIn('<script type="application/json" id="tiempos-tablatura">[0.0, 0.1]</script>', pagina)
        self.assertEqual(len(rutas), 1)
        self.assertFalse(rutas[0].exists())

        archivos = self.descargas(respuesta)
        self.assertEqual(archivos["txt"]["contenido"], "e|-0-|\n")
        self.assertEqual(archivos["json"]["nombre"], "audio.json")
        self.assertEqual(json.loads(archivos["json"]["contenido"]), [{
            "string_index": 5, "string_conventional": 1, "fret": 0,
            "midi_note": 64, "onset_s": 0.0, "offset_s": 0.1,
        }])

    def test_muestra_error_sin_descargas_si_falta_el_checkpoint(self):
        cliente = create_app(checkpoint_path="no-existe.keras").test_client()
        respuesta = cliente.post("/transcribir", data={"wav": (wav_corto(), "audio.wav")})
        self.assertEqual(respuesta.status_code, 503)
        self.assertIn("Falta el checkpoint", respuesta.get_data(as_text=True))
        self.assertNotIn('id="descargas"', respuesta.get_data(as_text=True))

    def test_modo_real_carga_una_vez_y_reutiliza_el_exportador(self):
        tablatura = "e|-0-|"
        eventos = (EventoNota("audio", 5, 0.0, 0.1, 0),)
        servicio = Mock()
        servicio.transcribir.return_value = ResultadoInferencia(
            Path("audio.wav"), tablatura, eventos, Path("config.json"), Path("modelo.keras"),
        )
        with patch(
            "transcripcion_guitarra.web_app.ServicioInferencia.desde_archivos", return_value=servicio,
        ) as cargar:
            cliente = create_app(
                config_path="config.json", checkpoint_path="modelo.keras", suavizado_path="suavizado.json",
            ).test_client()
            self.assertNotIn("Modo de ejemplo", cliente.get("/").get_data(as_text=True))
            cargar.assert_not_called()
            for nombre in ("audio.wav", "otro.wav"):
                respuesta = cliente.post("/transcribir", data={"wav": (wav_corto(), nombre)})
                self.assertEqual(respuesta.status_code, 200)
                archivos = self.descargas(respuesta)
                self.assertEqual(
                    {formato: archivo["contenido"] for formato, archivo in archivos.items()},
                    ExportadorResultados().serializar(tablatura, eventos),
                )
        cargar.assert_called_once_with("config.json", "modelo.keras", suavizado_path="suavizado.json")
        self.assertEqual(servicio.transcribir.call_count, 2)
