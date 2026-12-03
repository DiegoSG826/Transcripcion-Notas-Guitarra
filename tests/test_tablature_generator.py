import csv
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from transcripcion_guitarra.domain import EventoNota
from transcripcion_guitarra.tablature_generator import ExportadorResultados, GeneradorTablatura


class TestTablatura(unittest.TestCase):
    def setUp(self):
        self.generador = GeneradorTablatura()
        self.exportador = ExportadorResultados()

    def test_alinea_notas_simultaneas_y_distingue_silencio_sostenido_y_traste_cero(self):
        eventos = [
            EventoNota("guitarra", 3, 0.75, 1.25, 5),
            EventoNota("guitarra", 5, 1.0, 1.25, 3),
            EventoNota("guitarra", 5, 0.25, 1.0, 0),
            EventoNota("guitarra", 0, 0.25, 0.75, 10),
        ]
        lineas = self.generador.generar(eventos, duracion_s=1.5).splitlines()

        self.assertEqual(
            self.generador.limites_temporales(eventos, duracion_s=1.5),
            [0.0, 0.25, 0.75, 1.0, 1.25, 1.5],
        )
        self.assertEqual([linea[0] for linea in lineas], list("eBGDAE"))
        self.assertEqual(len({len(linea) for linea in lineas}), 1)
        self.assertEqual(lineas[0], "e|" + "-".join(("--", "0-", "~~", "3-", "--")) + "|")
        self.assertEqual(lineas[2], "G|" + "-".join(("--", "--", "5-", "~~", "--")) + "|")
        self.assertEqual(lineas[5], "E|" + "-".join(("--", "10", "--", "--", "--")) + "|")

    def test_csv_json_y_tablatura_conservan_las_mismas_notas(self):
        eventos = [
            EventoNota("guitarra", 5, 0.078, 0.13, 0),
            EventoNota("guitarra", 0, 0.002, 0.078, 19),
        ]
        tablatura = self.generador.generar(eventos, duracion_s=0.15)
        archivos = self.exportador.serializar(tablatura, eventos)
        filas = json.loads(archivos["json"])

        self.assertEqual(archivos["txt"], tablatura + "\n")
        self.assertEqual(filas, [
            {"string_index": 0, "string_conventional": 6, "fret": 19, "midi_note": 59,
             "onset_s": 0.002, "offset_s": 0.078},
            {"string_index": 5, "string_conventional": 1, "fret": 0, "midi_note": 64,
             "onset_s": 0.078, "offset_s": 0.13},
        ])
        self.assertEqual(list(csv.DictReader(io.StringIO(archivos["csv"]))), [
            {clave: str(valor) for clave, valor in fila.items()} for fila in filas
        ])

    def test_audio_silencioso_genera_seis_lineas_y_exportaciones_vacias(self):
        silencio = [EventoNota("guitarra", 0, 0.25, 0.75, None)]
        tablatura = self.generador.generar(silencio, duracion_s=1)
        archivos = self.exportador.serializar(tablatura, silencio)
        self.assertEqual(self.generador.limites_temporales(silencio, duracion_s=1), [0.0, 1])
        self.assertEqual(tablatura.splitlines(), [f"{cuerda}|--|" for cuerda in "eBGDAE"])
        self.assertEqual(json.loads(archivos["json"]), [])
        self.assertEqual(list(csv.DictReader(io.StringIO(archivos["csv"]))), [])

    def test_rechaza_eventos_solapados_o_fuera_de_la_grabacion(self):
        nota = EventoNota("guitarra", 1, 0, 0.5, 0)
        with self.assertRaisesRegex(ValueError, "solapadas"):
            self.generador.generar([nota, EventoNota("guitarra", 1, 0.3, 0.7, 2)], duracion_s=1)
        with self.assertRaisesRegex(ValueError, "después del final"):
            self.generador.generar([nota], duracion_s=0.4)
