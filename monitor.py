import argparse
import csv
import math
import sys
import unicodedata
from datetime import datetime
from pathlib import Path


LIMIT = 25.0
ZONES = ("Recepción", "Almacenamiento", "Despacho")
PROJECT_DIR = Path(__file__).resolve().parent
MODEL_PATH = PROJECT_DIR / "modelo.tflite"
HISTORY_PATH = PROJECT_DIR / "historial_modelo.csv"
TEST_TEMPERATURES = (23.0, 24.9, 25.0, 25.1, 25.3)
CSV_FIELDS = (
    "Fecha y hora",
    "Zona",
    "Temperatura (°C)",
    "Estado esperado",
    "Puntaje del modelo",
    "Estado del modelo",
    "Coincide",
)


def predict(interpreter, temperature):
    import numpy as np

    input_details = interpreter.get_input_details()[0]
    output_details = interpreter.get_output_details()[0]
    normalized = np.array(
        [[(temperature - LIMIT) / 10.0]], dtype=input_details["dtype"]
    )
    interpreter.set_tensor(input_details["index"], normalized)
    interpreter.invoke()
    return float(interpreter.get_tensor(output_details["index"]).reshape(-1)[0])


def expected_state(temperature):
    return "ALERTA" if temperature >= LIMIT else "NORMAL"


def model_state(score):
    return "ALERTA" if score >= 0.5 else "NORMAL"


def validate_temperature(temperature):
    if not math.isfinite(temperature) or not -50.0 <= temperature <= 100.0:
        raise ValueError("La temperatura debe estar entre -50 y 100 °C.")


def record_reading(zone, temperature, score):
    expected = expected_state(temperature)
    shown = model_state(score)
    write_header = not HISTORY_PATH.exists() or HISTORY_PATH.stat().st_size == 0
    with HISTORY_PATH.open("a", newline="", encoding="utf-8") as history:
        writer = csv.writer(history, delimiter=";")
        if write_header:
            writer.writerow(CSV_FIELDS)
        writer.writerow((
            datetime.now().astimezone().isoformat(timespec="microseconds"),
            zone,
            f"{temperature:.1f}",
            expected,
            f"{score:.4f}",
            shown,
            "SI" if expected == shown else "NO",
        ))
    return expected, shown


def read_history():
    if not HISTORY_PATH.is_file() or HISTORY_PATH.stat().st_size == 0:
        return []

    required_fields = (
        "Fecha y hora",
        "Zona",
        "Temperatura (°C)",
        "Estado del modelo",
    )
    readings = []
    with HISTORY_PATH.open("r", newline="", encoding="utf-8-sig") as history:
        reader = csv.DictReader(history, delimiter=";")
        if reader.fieldnames is None:
            return []
        missing_fields = [
            field for field in required_fields if field not in reader.fieldnames
        ]
        if missing_fields:
            raise ValueError("Faltan columnas requeridas: " + ", ".join(missing_fields))

        for line_number, row in enumerate(reader, start=2):
            if not any(
                isinstance(value, str) and value.strip()
                for value in row.values()
            ):
                continue
            try:
                zone = (row.get("Zona") or "").strip()
                if zone not in ZONES:
                    raise ValueError(f"zona desconocida: {zone or '(vacía)'}")
                raw_temperature = (row.get("Temperatura (°C)") or "").strip()
                temperature = float(raw_temperature.replace(",", "."))
                validate_temperature(temperature)
                timestamp = datetime.fromisoformat(
                    (row.get("Fecha y hora") or "").strip()
                )
                model = (row.get("Estado del modelo") or "").strip().upper()
                if model not in ("NORMAL", "ALERTA"):
                    raise ValueError(
                        f"estado del modelo no válido: {model or '(vacío)'}"
                    )
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Fila {line_number} del historial inválida: {error}"
                ) from error

            readings.append({
                "at": timestamp.astimezone(),
                "zone": zone,
                "temperature": temperature,
                "model_state": model,
            })
    return readings


def print_history_summary(limit=10):
    if limit < 1:
        raise ValueError("La cantidad de lecturas debe ser mayor que cero.")
    readings = read_history()
    if not readings:
        print("El historial aún no contiene lecturas.")
        return

    alerts = sum(
        expected_state(reading["temperature"]) == "ALERTA"
        for reading in readings
    )
    normal = len(readings) - alerts
    differences = sum(
        expected_state(reading["temperature"]) != reading["model_state"]
        for reading in readings
    )
    print("RESUMEN DEL HISTORIAL DE TEMPERATURA")
    print(
        f"Lecturas: {len(readings)} | Normales: {normal} | Alertas: {alerts} | "
        f"Diferencias modelo/regla: {differences}"
    )
    print("Última lectura por zona:")
    for zone in ZONES:
        zone_readings = [reading for reading in readings if reading["zone"] == zone]
        if not zone_readings:
            print(f"  {zone}: sin lecturas")
            continue
        latest = max(zone_readings, key=lambda reading: reading["at"])
        print(
            f"  {zone}: {latest['temperature']:.1f} °C | "
            f"{expected_state(latest['temperature'])} | "
            f"{latest['at'].astimezone().strftime('%d/%m/%Y %H:%M:%S')}"
        )

    print(f"Últimas {min(limit, len(readings))} lecturas:")
    recent = sorted(readings, key=lambda reading: reading["at"], reverse=True)[:limit]
    for reading in recent:
        expected = expected_state(reading["temperature"])
        comparison = "COINCIDE" if expected == reading["model_state"] else "DIFIERE"
        print(
            f"  {reading['at'].astimezone().strftime('%d/%m/%Y %H:%M:%S')} | "
            f"{reading['zone']} | {reading['temperature']:.1f} °C | "
            f"{expected} | modelo: {reading['model_state']} ({comparison})"
        )


def configure_console_encoding():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def draw_panel(zone, temperature, score):
    import cv2
    import numpy as np

    expected = expected_state(temperature)
    shown = model_state(score)
    state_color = (67, 83, 211) if shown == "ALERTA" else (62, 145, 105)
    match = expected == shown
    match_color = (62, 145, 105) if match else (45, 155, 218)
    background = (246, 249, 252)
    white = (255, 255, 255)
    ink = (32, 48, 67)
    muted = (111, 126, 145)
    line = (226, 233, 241)
    panel = np.full((720, 1120, 3), background, dtype=np.uint8)

    gradient = np.linspace(0, 1, 1120, dtype=np.float32)
    start_color = np.array((49, 39, 20), dtype=np.float32)
    end_color = np.array((220, 115, 39), dtype=np.float32)
    header = (
        start_color[None, :] * (1 - gradient[:, None])
        + end_color[None, :] * gradient[:, None]
    ).astype(np.uint8)
    panel[:132] = header[None, :, :]
    cv2.rectangle(panel, (0, 0), (1119, 7), (83, 190, 250), -1)
    cv2.putText(
        panel, "MONITOR DE TEMPERATURA", (48, 62),
        cv2.FONT_HERSHEY_SIMPLEX, 1.1, white, 2, cv2.LINE_AA,
    )
    cv2.putText(
        panel, "SENATI  |  CONTROL TERMICO DEL ALMACEN", (50, 99),
        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (224, 237, 248), 1, cv2.LINE_AA,
    )
    cv2.putText(
        panel, "MONITOREO ACTIVO", (854, 71),
        cv2.FONT_HERSHEY_SIMPLEX, 0.58, white, 2, cv2.LINE_AA,
    )
    cv2.circle(panel, (832, 66), 6, (105, 226, 160), -1, cv2.LINE_AA)

    cards = ((40, 153, 540, 514), (560, 153, 1080, 514))
    for x1, y1, x2, y2 in cards:
        cv2.rectangle(panel, (x1, y1), (x2, y2), white, -1, cv2.LINE_AA)
        cv2.rectangle(panel, (x1, y1), (x2, y2), line, 1, cv2.LINE_AA)

    zone_display = (
        unicodedata.normalize("NFKD", zone)
        .encode("ascii", "ignore")
        .decode("ascii")
        .upper()
    )
    cv2.putText(
        panel, "ZONA ACTIVA", (72, 196),
        cv2.FONT_HERSHEY_SIMPLEX, 0.48, muted, 1, cv2.LINE_AA,
    )
    cv2.putText(
        panel, zone_display, (72, 236),
        cv2.FONT_HERSHEY_SIMPLEX, 0.83, ink, 2, cv2.LINE_AA,
    )
    cv2.putText(
        panel, "TEMPERATURA ACTUAL", (72, 287),
        cv2.FONT_HERSHEY_SIMPLEX, 0.48, muted, 1, cv2.LINE_AA,
    )
    cv2.putText(
        panel, f"{temperature:.1f} C", (68, 367),
        cv2.FONT_HERSHEY_SIMPLEX, 2.25, ink, 4, cv2.LINE_AA,
    )

    cv2.rectangle(panel, (72, 389), (508, 433), (243, 246, 250), -1)
    cv2.rectangle(panel, (72, 389), (508, 433), line, 1, cv2.LINE_AA)
    cv2.rectangle(panel, (72, 389), (508, 433), state_color, 4, cv2.LINE_AA)
    cv2.putText(
        panel, f"ESTADO: {shown}", (88, 418),
        cv2.FONT_HERSHEY_SIMPLEX, 0.7, state_color, 2, cv2.LINE_AA,
    )

    gauge_x1, gauge_x2, gauge_y = 76, 504, 472
    gauge_width = gauge_x2 - gauge_x1
    cv2.rectangle(
        panel, (gauge_x1, gauge_y), (gauge_x2, gauge_y + 12),
        (229, 235, 242), -1, cv2.LINE_AA,
    )
    fraction = min(max(temperature / 40.0, 0.0), 1.0)
    gauge_x = gauge_x1 + int(fraction * gauge_width)
    if gauge_x > gauge_x1:
        cv2.rectangle(
            panel, (gauge_x1, gauge_y), (gauge_x, gauge_y + 12),
            state_color, -1, cv2.LINE_AA,
        )
    threshold_x = gauge_x1 + int((LIMIT / 40.0) * gauge_width)
    cv2.line(panel, (threshold_x, gauge_y - 8), (threshold_x, gauge_y + 20), ink, 2)
    cv2.putText(
        panel, "0 C", (gauge_x1, 500),
        cv2.FONT_HERSHEY_SIMPLEX, 0.43, muted, 1, cv2.LINE_AA,
    )
    cv2.putText(
        panel, "UMBRAL 25 C", (threshold_x - 52, 500),
        cv2.FONT_HERSHEY_SIMPLEX, 0.43, ink, 1, cv2.LINE_AA,
    )
    cv2.putText(
        panel, "40 C", (gauge_x2 - 38, 500),
        cv2.FONT_HERSHEY_SIMPLEX, 0.43, muted, 1, cv2.LINE_AA,
    )

    cv2.putText(
        panel, "EVALUACION DEL MODELO", (592, 196),
        cv2.FONT_HERSHEY_SIMPLEX, 0.5, muted, 1, cv2.LINE_AA,
    )
    cv2.rectangle(panel, (592, 217), (1048, 310), state_color, -1, cv2.LINE_AA)
    cv2.putText(
        panel, shown, (620, 280),
        cv2.FONT_HERSHEY_SIMPLEX, 1.55, white, 3, cv2.LINE_AA,
    )
    cv2.putText(
        panel, f"Regla fija: {expected_state(temperature)}", (592, 348),
        cv2.FONT_HERSHEY_SIMPLEX, 0.62, ink, 2, cv2.LINE_AA,
    )
    cv2.putText(
        panel, f"Confianza del modelo: {score * 100:.1f}%", (592, 390),
        cv2.FONT_HERSHEY_SIMPLEX, 0.58, muted, 1, cv2.LINE_AA,
    )
    score_x1, score_x2, score_y = 592, 1048, 408
    cv2.rectangle(panel, (score_x1, score_y), (score_x2, score_y + 14), line, -1)
    score_x = score_x1 + int(min(max(score, 0.0), 1.0) * (score_x2 - score_x1))
    if score_x > score_x1:
        cv2.rectangle(
            panel, (score_x1, score_y), (score_x, score_y + 14),
            state_color, -1, cv2.LINE_AA,
        )
    cv2.line(panel, (score_x1 + (score_x2 - score_x1) // 2, score_y - 5),
             (score_x1 + (score_x2 - score_x1) // 2, score_y + 20),
             (72, 79, 91), 1)
    cv2.putText(
        panel, "0%", (score_x1, 446),
        cv2.FONT_HERSHEY_SIMPLEX, 0.42, muted, 1, cv2.LINE_AA,
    )
    cv2.putText(
        panel, "50% UMBRAL", (score_x1 + 190, 446),
        cv2.FONT_HERSHEY_SIMPLEX, 0.42, muted, 1, cv2.LINE_AA,
    )
    cv2.putText(
        panel, "100%", (score_x2 - 43, 446),
        cv2.FONT_HERSHEY_SIMPLEX, 0.42, muted, 1, cv2.LINE_AA,
    )
    comparison = "COINCIDE CON LA REGLA" if match else "DIFIERE DE LA REGLA"
    cv2.rectangle(panel, (592, 463), (1048, 493), (235, 247, 241) if match else (246, 237, 225), -1)
    cv2.putText(
        panel, comparison, (607, 484),
        cv2.FONT_HERSHEY_SIMPLEX, 0.49, match_color, 1, cv2.LINE_AA,
    )

    footer_y1, footer_y2 = 540, 650
    footer_cards = ((40, 370), (395, 725), (750, 1080))
    footer_values = (
        ("UMBRAL DE ALERTA", f"{LIMIT:.1f} C", (212, 244, 255)),
        ("PUNTAJE TFLITE", f"{score:.4f}", (238, 232, 255)),
        ("COMPARACION", "COINCIDE" if match else "REVISAR", (225, 246, 235) if match else (246, 234, 224)),
    )
    for (x1, x2), (label, value, tint) in zip(footer_cards, footer_values):
        cv2.rectangle(panel, (x1, footer_y1), (x2, footer_y2), white, -1, cv2.LINE_AA)
        cv2.rectangle(panel, (x1, footer_y1), (x2, footer_y2), line, 1, cv2.LINE_AA)
        cv2.rectangle(panel, (x1, footer_y1), (x1 + 7, footer_y2), tint, -1)
        cv2.putText(
            panel, label, (x1 + 24, 579),
            cv2.FONT_HERSHEY_SIMPLEX, 0.43, muted, 1, cv2.LINE_AA,
        )
        cv2.putText(
            panel, value, (x1 + 24, 622),
            cv2.FONT_HERSHEY_SIMPLEX, 0.78, ink, 2, cv2.LINE_AA,
        )
    cv2.putText(
        panel, datetime.now().strftime("LECTURA SIMULADA  |  %d/%m/%Y  %H:%M:%S"),
        (40, 692), cv2.FONT_HERSHEY_SIMPLEX, 0.43, muted, 1, cv2.LINE_AA,
    )
    return panel


def load_interpreter():
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"No existe {MODEL_PATH.name}. Ejecuta primero el entrenamiento."
        )
    import tensorflow as tf

    interpreter = tf.lite.Interpreter(model_path=str(MODEL_PATH))
    interpreter.allocate_tensors()
    return interpreter


def show_panel(zone, temperature, score, evidence_name):
    import cv2

    panel = draw_panel(zone, temperature, score)
    evidence_path = PROJECT_DIR / evidence_name
    if not cv2.imwrite(str(evidence_path), panel):
        raise OSError(f"No se pudo guardar la evidencia: {evidence_path}")
    cv2.imshow("Monitor de Temperatura", panel)
    print("Panel abierto. Presiona cualquier tecla para continuar o cerrar.")
    key = cv2.waitKey(0) & 0xFF
    cv2.destroyAllWindows()
    return key


def run_batch(interpreter, zone):
    print("Temperatura | Esperado | Puntaje | Estado modelo | Comparación")
    for temperature in TEST_TEMPERATURES:
        score = predict(interpreter, temperature)
        expected, shown = record_reading(zone, temperature, score)
        comparison = "COINCIDE" if expected == shown else "DIFIERE"
        print(
            f"{temperature:5.1f} °C | {expected:7} | {score:.4f} | "
            f"{shown:7} | {comparison}"
        )
    print(f"Historial de inferencias guardado en: {HISTORY_PATH.name}")


def run_demo(interpreter, zone):
    for temperature in TEST_TEMPERATURES:
        validate_temperature(temperature)
        score = predict(interpreter, temperature)
        record_reading(zone, temperature, score)
        key = show_panel(
            zone, temperature, score, f"evidencia_{temperature:.1f}C.png"
        )
        if key in (27, ord("q")):
            break
    print(f"Historial de inferencias guardado en: {HISTORY_PATH.name}")


def run_interactive(interpreter):
    print("Lecturas simuladas: escribe q en cualquier pregunta para salir.")
    while True:
        print("Zonas: 1) Recepción  2) Almacenamiento  3) Despacho")
        zone_choice = input("Selecciona zona [1-3]: ").strip()
        if zone_choice.lower() == "q":
            break
        if zone_choice not in ("1", "2", "3"):
            print("Selecciona 1, 2 o 3.")
            continue

        raw_temperature = input("Temperatura en °C: ").strip().replace(",", ".")
        if raw_temperature.lower() == "q":
            break
        try:
            temperature = float(raw_temperature)
            validate_temperature(temperature)
        except ValueError as error:
            print(f"Entrada no válida: {error}")
            continue

        zone = ZONES[int(zone_choice) - 1]
        score = predict(interpreter, temperature)
        expected, shown = record_reading(zone, temperature, score)
        print(
            f"{zone}: {temperature:.1f} °C | Puntaje {score:.4f} | "
            f"Esperado: {expected} | Modelo: {shown}"
        )
        key = show_panel(zone, temperature, score, "evidencia_panel.png")
        if key in (27, ord("q")):
            break


def main():
    configure_console_encoding()
    parser = argparse.ArgumentParser(
        description="Monitor de temperatura simulado con OpenCV y TensorFlow Lite"
    )
    parser.add_argument(
        "temperatura",
        nargs="?",
        type=float,
        help="Temperatura simulada para mostrar una lectura",
    )
    parser.add_argument(
        "--zona", choices=ZONES, default="Almacenamiento",
        help="Zona del almacén para una lectura o las pruebas",
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--batch", action="store_true",
        help="Ejecuta y registra las cinco pruebas sin abrir ventanas",
    )
    modes.add_argument(
        "--demo", action="store_true",
        help="Muestra en OpenCV las cinco lecturas de prueba, una por una",
    )
    modes.add_argument(
        "--interactivo", action="store_true",
        help="Solicita zona y temperatura por terminal y actualiza el panel",
    )
    modes.add_argument(
        "--resumen", action="store_true",
        help="Muestra estadísticas y lecturas recientes del historial CSV",
    )
    parser.add_argument(
        "--ultimas", type=int, default=None,
        help="Cantidad de lecturas recientes en el resumen (predeterminado: 10)",
    )
    args = parser.parse_args()

    if args.temperatura is not None:
        try:
            validate_temperature(args.temperatura)
        except ValueError as error:
            parser.error(str(error))
    if args.interactivo and args.temperatura is not None:
        parser.error("No combines --interactivo con una temperatura posicional.")
    if (args.batch or args.demo or args.resumen) and args.temperatura is not None:
        parser.error("No combines --batch, --demo o --resumen con una temperatura posicional.")
    if args.ultimas is not None and args.ultimas < 1:
        parser.error("--ultimas debe ser mayor que cero.")
    if args.ultimas is not None and not args.resumen:
        parser.error("--ultimas solo se puede usar junto con --resumen.")

    if args.resumen:
        try:
            print_history_summary(args.ultimas or 10)
        except (OSError, ValueError) as error:
            parser.error(f"No se pudo leer el historial: {error}")
        return

    interpreter = load_interpreter()
    if args.batch:
        run_batch(interpreter, args.zona)
    elif args.demo:
        run_demo(interpreter, args.zona)
    elif args.interactivo:
        run_interactive(interpreter)
    else:
        temperature = args.temperatura if args.temperatura is not None else 24.9
        score = predict(interpreter, temperature)
        expected, shown = record_reading(args.zona, temperature, score)
        print(
            f"{args.zona}: {temperature:.1f} °C | Puntaje: {score:.4f} | "
            f"Esperado: {expected} | Modelo: {shown}"
        )
        show_panel(args.zona, temperature, score, "evidencia_panel.png")


if __name__ == "__main__":
    main()
