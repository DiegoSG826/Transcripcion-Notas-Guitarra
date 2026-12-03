import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from transcripcion_guitarra.cqt_extraction import ConfiguracionCQT, ResultadoCQT
from transcripcion_guitarra.inference import ServicioInferencia
from transcripcion_guitarra.preprocessing import (
    AudioPreprocessor,
    ConfiguracionPreprocesamiento,
    SegmentadorAudio,
)


class ExtractorDePrueba:
    config = ConfiguracionCQT(hop_length=3, n_bins=1)

    def extraer(self, audio):
        centros = np.arange(0, len(audio.samples) + 1, self.config.hop_length) / audio.sample_rate
        return ResultadoCQT(np.zeros((len(centros), 1), dtype=np.float32), centros, {})


class ModeloDePrueba:
    def __init__(self, bloques):
        self.bloques = iter(bloques)

    def predecir_probabilidades(self, x):
        clase_1, relleno = next(self.bloques)
        salida = np.zeros((1, x.shape[1], 6, 21), dtype=np.float32)
        salida[0, :, :, 1] = np.asarray(clase_1)[:, None]
        salida[0, :, :, 0] = 1 - salida[0, :, :, 1]
        # Una clase detectable en el relleno permite comprobar que no llega a la salida.
        salida[0, relleno:, :, 0:2] = 0
        salida[0, relleno:, :, 20] = 1
        return salida


class TestServicioInferencia(unittest.TestCase):
    def setUp(self):
        directorio = TemporaryDirectory()
        self.addCleanup(directorio.cleanup)
        self.wav = Path(directorio.name) / "externo.wav"

    def servicio(self, probabilidades):
        config = ConfiguracionPreprocesamiento(target_sample_rate=10, window_s=1.0, hop_s=0.5)
        return ServicioInferencia(
            AudioPreprocessor(config), SegmentadorAudio(config), ExtractorDePrueba(),
            ModeloDePrueba(probabilidades),
        )

    def test_proyecta_el_solapamiento_y_excluye_el_relleno_final(self):
        sf.write(self.wav, np.ones(16) * 0.25, 10)
        resultado = self.servicio([
            ([0, 0, 0, 0], 4),
            ([0.2, 0.5, 0.8, 1.0], 4),
            ([1, 1, 0, 0], 2),
        ]).predecir_frames(self.wav)

        self.assertEqual(resultado.bloques, 3)
        self.assertEqual(resultado.bloques_con_relleno, 1)
        np.testing.assert_array_equal(resultado.metadatos.frame_center_s, [0, 0.3, 0.6, 0.9, 1.2, 1.5])
        self.assertTrue(resultado.metadatos.valid_mask.all())
        np.testing.assert_allclose(resultado.probabilidades[:, 0, 1], [0, 0, 0.15, 0.3, 14/15, 1])
        np.testing.assert_array_equal(resultado.probabilidades[..., 20], 0)
        np.testing.assert_array_equal(resultado.estados[:, 0], [0, 0, 0, 0, 1, 1])

    def test_remuestrea_wav_silencioso_mas_corto_que_un_bloque(self):
        sf.write(self.wav, np.zeros(1), 16)
        resultado = self.servicio([([0, 0, 0, 0], 1)]).predecir_frames(self.wav)

        self.assertEqual(resultado.duration_s, 1 / 16)
        self.assertEqual(resultado.configuracion_audio.sample_rate, 10)
        self.assertEqual(resultado.bloques_con_relleno, 1)
        np.testing.assert_array_equal(resultado.metadatos.frame_center_s, [0])
        self.assertEqual(resultado.probabilidades.shape, (1, 6, 21))
        np.testing.assert_array_equal(resultado.estados, 0)

    def test_transcribe_eventos_y_tablatura_hasta_el_final_real(self):
        sf.write(self.wav, np.ones(16) * 0.25, 10)
        resultado = self.servicio([
            ([0, 0, 0, 0], 4),
            ([0.2, 0.5, 0.8, 1.0], 4),
            ([1, 1, 0, 0], 2),
        ]).transcribir(self.wav)

        self.assertEqual(resultado.source_wav, self.wav)
        self.assertEqual([evento.string_index for evento in resultado.events], list(range(6)))
        for evento in resultado.events:
            self.assertEqual(evento.fret, 0)
            self.assertEqual(evento.onset_s, 1.2)
            self.assertEqual(evento.offset_s, 1.6)
        self.assertEqual(resultado.tablatura_ascii.splitlines(), [f"{c}|---0-|" for c in "eBGDAE"])

    def test_rechaza_wav_sin_muestras(self):
        sf.write(self.wav, np.zeros(0), 10)
        with self.assertRaisesRegex(ValueError, "no contiene muestras"):
            self.servicio([]).predecir_frames(self.wav)
