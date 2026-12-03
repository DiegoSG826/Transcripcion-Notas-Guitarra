import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from transcripcion_guitarra.domain import MetadatosFrame
from transcripcion_guitarra.postprocessing import (
    ConfiguracionSuavizado,
    SuavizadorPredicciones,
    convertir_estados_en_eventos,
)


class TestSuavizado(unittest.TestCase):
    def test_elimina_un_pico_aislado_sin_cambiar_la_otra_cuerda(self):
        clases = np.zeros((5, 6), dtype=np.int16)
        clases[:, 1] = 1
        clases[2, 0] = 19
        probabilidades = np.eye(21, dtype=np.float32)[clases]
        mascara = [True] * 5

        base = SuavizadorPredicciones(ConfiguracionSuavizado(1)).aplicar(probabilidades, mascara)
        resultado = SuavizadorPredicciones(ConfiguracionSuavizado(3)).aplicar(probabilidades, mascara)

        np.testing.assert_array_equal(base, clases)
        np.testing.assert_array_equal(resultado[:, 0], 0)
        np.testing.assert_array_equal(resultado[:, 1], 1)

    def test_un_frame_excluido_no_contamina_los_tramos_vecinos(self):
        probabilidades = np.eye(21, dtype=np.float32)[np.zeros((4, 6), dtype=np.int16)]
        probabilidades[:2, 0, 0] = 0
        probabilidades[:2, 0, 1] = 1
        probabilidades[2] = np.nan

        resultado = SuavizadorPredicciones(ConfiguracionSuavizado(5)).aplicar(
            probabilidades, [True, True, False, True],
        )

        np.testing.assert_array_equal(resultado[:, 0], [1, 1, -1, 0])
        np.testing.assert_array_equal(resultado[2], -1)


class TestEventos(unittest.TestCase):
    def test_agrupa_por_cuerda_distingue_traste_cero_y_recorta_el_final(self):
        metadatos = MetadatosFrame([0, 0.04, 0.09, 0.14, 0.19, 0.23], [True, True, False, True, True, False])
        estados = np.zeros((6, 6), dtype=np.int16)
        estados[:, 0] = [1, 1, 1, 1, 3, 3]
        estados[1, 5] = 20

        eventos = convertir_estados_en_eventos(estados, metadatos, duracion_s=0.208, track_id="guitarra")

        self.assertEqual(
            [(e.string_index, e.fret, e.onset_s, e.offset_s) for e in eventos],
            [(0, 0, 0, 0.09), (5, 19, 0.04, 0.09), (0, 0, 0.14, 0.19), (0, 2, 0.19, 0.208)],
        )
        self.assertTrue(all(e.track_id == "guitarra" for e in eventos))

    def test_silencio_no_genera_eventos(self):
        estados = np.zeros((2, 6), dtype=np.int16)
        eventos = convertir_estados_en_eventos(
            estados, MetadatosFrame([0, 0.04], [True, True]), duracion_s=0.07, track_id="silencio",
        )
        self.assertEqual(eventos, [])

    def test_rechaza_centros_de_frame_duplicados(self):
        with self.assertRaisesRegex(ValueError, "centros deben aumentar"):
            convertir_estados_en_eventos(
                np.zeros((2, 6), dtype=np.int16), MetadatosFrame([0, 0], [True, True]),
                duracion_s=0.07, track_id="erroneo",
            )
