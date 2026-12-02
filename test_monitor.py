import csv
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import numpy as np

from monitor import (
    CSV_FIELDS,
    draw_panel,
    expected_state,
    model_state,
    print_history_summary,
    read_history,
    validate_temperature,
)


class MonitorTemperatureTests(unittest.TestCase):
    def test_alert_threshold_is_inclusive(self):
        self.assertEqual(expected_state(24.9), "NORMAL")
        self.assertEqual(expected_state(25.0), "ALERTA")

    def test_model_threshold_is_inclusive(self):
        self.assertEqual(model_state(0.4999), "NORMAL")
        self.assertEqual(model_state(0.5), "ALERTA")

    def test_temperature_range_includes_endpoints(self):
        validate_temperature(-50.0)
        validate_temperature(100.0)

    def test_temperature_outside_supported_range_is_rejected(self):
        for temperature in (-50.1, 100.1, float("nan"), float("inf")):
            with self.subTest(temperature=temperature):
                with self.assertRaises(ValueError):
                    validate_temperature(temperature)

    def test_history_summary_reads_mixed_timestamp_formats(self):
        with tempfile.TemporaryDirectory() as directory:
            history_path = Path(directory) / "history.csv"
            with history_path.open("w", newline="", encoding="utf-8") as history:
                writer = csv.writer(history, delimiter=";")
                writer.writerow(CSV_FIELDS)
                writer.writerow((
                    "2026-12-01T10:00:00", "Recepción", "24.9",
                    "NORMAL", "0.55", "ALERTA", "NO",
                ))
                writer.writerow((
                    "2026-12-01T16:00:00+00:00", "Almacenamiento", "25.0",
                    "ALERTA", "0.50", "ALERTA", "SI",
                ))

            output = StringIO()
            with patch("monitor.HISTORY_PATH", history_path):
                with redirect_stdout(output):
                    print_history_summary(limit=1)

            summary = output.getvalue()
            self.assertIn("Lecturas: 2 | Normales: 1 | Alertas: 1", summary)
            self.assertIn("Diferencias modelo/regla: 1", summary)
            self.assertIn("Almacenamiento: 25.0 °C | ALERTA", summary)
            self.assertIn("Últimas 1 lecturas:", summary)
            self.assertIn("Recepción", summary)

    def test_invalid_history_row_reports_its_line(self):
        with tempfile.TemporaryDirectory() as directory:
            history_path = Path(directory) / "history.csv"
            with history_path.open("w", newline="", encoding="utf-8") as history:
                writer = csv.writer(history, delimiter=";")
                writer.writerow(CSV_FIELDS)
                writer.writerow((
                    "invalid-date", "Recepción", "invalid",
                    "NORMAL", "0.1", "NORMAL", "SI",
                ))

            with patch("monitor.HISTORY_PATH", history_path):
                with self.assertRaisesRegex(ValueError, "Fila 2 del historial inválida"):
                    read_history()

    def test_visual_panel_has_color_and_alert_state(self):
        panel = draw_panel("Recepción", 25.0, 0.5)

        self.assertEqual(panel.shape, (720, 1120, 3))
        self.assertEqual(tuple(panel[250, 600]), (67, 83, 211))
        self.assertGreater(
            len(np.unique(panel[:132].reshape(-1, 3), axis=0)),
            10,
        )


if __name__ == "__main__":
    unittest.main()
