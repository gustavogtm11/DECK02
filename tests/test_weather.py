import pathlib
import sys
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pc"))
import weather

class WeatherTests(unittest.TestCase):
    def test_short_city_query_returns_empty_without_network(self):
        with patch.object(weather, "get") as call:
            self.assertEqual(weather.cities(" "), [])
            self.assertEqual(weather.cities("A"), [])
            call.assert_not_called()

    def test_city_results_are_normalized_and_invalid_rows_skipped(self):
        payload = {"results": [
            {"name": "Garanhuns", "admin1": "Pernambuco", "country": "Brasil", "latitude": -8.89, "longitude": -36.49},
            {"name": "Inválida"}
        ]}
        with patch.object(weather, "get", return_value=payload):
            result = weather.cities(" Garanhuns ")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["label"], "Garanhuns, Pernambuco, Brasil")
        self.assertAlmostEqual(result[0]["lat"], -8.89)

    def test_invalid_coordinates_are_rejected(self):
        with self.assertRaises(ValueError):
            weather.choose({"name": "Lugar", "lat": 200, "lon": 0})

if __name__ == "__main__":
    unittest.main()
