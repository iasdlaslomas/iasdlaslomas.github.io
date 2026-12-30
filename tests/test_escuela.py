"""Pruebas del cambio de trimestre y tolerancia a fallos de medios."""
import importlib.util
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("escuela", Path(__file__).resolve().parents[1] / ".github" / "escuela.py")
escuela = importlib.util.module_from_spec(spec)
spec.loader.exec_module(escuela)

Q = "2027-01"
ROOT = f"quarterlies/{Q}/"
HOY = date(2026, 12, 29)
DIA = {"id": "01", "date": "26/12/2026", "title": "La Lección"}
L = {"id": "01", "title": "Lección", "start_date": "26/12/2026", "end_date": "01/01/2027"}
QUARTERS = [
    {"id": "2026-04", "start_date": "26/09/2026", "end_date": "25/12/2026"},
    {"id": "2027-01", "start_date": "26/12/2026", "end_date": "26/03/2027"},
]
AUDIO = "https://sabbath-school-media.adventech.io/audio/test.mp3"
VIDEO = {"autor": "Prueba", "src": "https://sabbath-school-media.adventech.io/video/test.mp4", "miniatura": None}
RESPONSES = {
    "quarterlies/index.json": QUARTERS,
    ROOT+"index.json": {"quarterly": {"title": "Trimestre", "human_date": "Enero-Marzo"}, "lessons": [L]},
    ROOT+"audio.json": [{"target": f"es/{Q}/01/01", "src": AUDIO}],
    ROOT+"video.json": [{"artist": VIDEO["autor"], "clips": [{"target": f"es/{Q}/01", "src": VIDEO["src"]}]}],
    ROOT+"lessons/01/index.json": {"days": [DIA]},
    ROOT+"lessons/01/days/01/read/index.json": {"content": ""},
}


class EscuelaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dest = Path(self.tmp.name)/"escuela.json"

    def run_generator(self, overrides=None):
        responses = {**RESPONSES, **(overrides or {})}
        def get(route):
            item = responses[route]
            if isinstance(item, Exception):
                raise item
            return item
        with patch.object(escuela, "get", side_effect=get):
            escuela.main(HOY, self.dest)
        return json.loads(self.dest.read_text())

    def test_rollover(self):
        with patch.object(escuela, "get", return_value=QUARTERS):
            self.assertEqual(escuela.trimestre_actual(date(2026,12,26)), "2026-04")
            self.assertEqual(escuela.trimestre_actual(date(2026,12,27)), Q)
            with self.assertRaises(RuntimeError):
                escuela.trimestre_actual(date(2027,4,10))

    def test_video_invalid_preserves_lesson_and_audio(self):
        self.dest.write_text(json.dumps({"trimestre":{"id":"2026-04"},"lecciones":[{"n":1,"videos":[VIDEO]}]}))
        result = self.run_generator({ROOT+"video.json": RuntimeError("HTML, no JSON")})
        self.assertEqual(result["trimestre"]["id"], Q)
        lesson = result["lecciones"][0]
        self.assertEqual(lesson["clase"],"2027-01-02")
        self.assertEqual(lesson["dias"][0]["audio"], AUDIO)
        self.assertEqual(lesson["videos"], [])

    def test_audio_invalid_preserves_video(self):
        lesson = self.run_generator({ROOT+"audio.json": RuntimeError("timeout")})["lecciones"][0]
        self.assertIsNone(lesson["dias"][0]["audio"])
        self.assertEqual(lesson["videos"], [VIDEO])

    def test_same_quarter_media_cache_and_recovery(self):
        self.run_generator()
        lesson = self.run_generator({ROOT+"video.json": {}, ROOT+"audio.json": RuntimeError("timeout")})["lecciones"][0]
        self.assertEqual(lesson["videos"],[VIDEO])
        self.assertEqual(lesson["dias"][0]["audio"],AUDIO)
        lesson = self.run_generator({ROOT+"video.json": [], ROOT+"audio.json": []})["lecciones"][0]
        self.assertEqual(lesson["videos"],[])
        self.assertIsNone(lesson["dias"][0]["audio"])

    def test_core_failure_leaves_previous_file(self):
        self.dest.write_text("contenido anterior")
        with self.assertRaises(RuntimeError):
            self.run_generator({ROOT+"lessons/01/index.json": RuntimeError("error de datos")})
        self.assertEqual(self.dest.read_text(), "contenido anterior")

    def test_empty_core_does_not_publish(self):
        self.dest.write_text("contenido anterior")
        with self.assertRaises(RuntimeError):
            self.run_generator({ROOT+"index.json": {"quarterly":{"title":"Trimestre"},"lessons":[]}})
        self.assertEqual(self.dest.read_text(),"contenido anterior")


if __name__ == "__main__":
    unittest.main()
