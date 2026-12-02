# Monitor de temperatura - PIAD 530

Proyecto de lecturas simuladas para Recepción, Almacenamiento y Despacho. La regla de referencia es **ALERTA desde 25,0 °C** (incluido).

## Preparación en VS Code

Clona el repositorio y abre su carpeta como espacio de trabajo. En VS Code, usa **Ctrl+Shift+P → Tasks: Run Task** para entrenar el modelo, abrir el panel, ejecutar las cinco pruebas, iniciar el modo interactivo, consultar el resumen o abrir el tablero web.

En una terminal de PowerShell:

```powershell
cd .\monitor-temperatura-piad-530
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "import cv2, numpy, pandas, tensorflow; print('Entorno listo')"
```

## Entrenar y ejecutar

Genera `modelo.tflite` y luego abre el panel OpenCV con una lectura fija:

```powershell
.\.venv\Scripts\python.exe entrenar.py
.\.venv\Scripts\python.exe monitor.py
```

El panel muestra la temperatura, zona, puntaje de TensorFlow Lite, estado esperado por regla y si ambos estados coinciden. Pulsa una tecla para cerrarlo.

Modos adicionales:

```powershell
# Cinco lecturas, resultados en terminal y en historial_modelo.csv
.\.venv\Scripts\python.exe monitor.py --batch

# Cinco paneles OpenCV, uno por lectura; pulsa una tecla para avanzar
.\.venv\Scripts\python.exe monitor.py --demo --zona Almacenamiento

# Registrar varias lecturas eligiendo zona y temperatura en terminal
.\.venv\Scripts\python.exe monitor.py --interactivo

# Una lectura explícita
.\.venv\Scripts\python.exe monitor.py 25.1 --zona Despacho

# Resumen por zona y las últimas 8 lecturas (no requiere cargar el modelo)
.\.venv\Scripts\python.exe monitor.py --resumen --ultimas 8
```

El resumen informa lecturas normales y alertas según el umbral, diferencias entre la regla y el modelo, la última lectura por zona y las más recientes del CSV. Las temperaturas aceptadas por el monitor están entre −50 y 100 °C. El historial de inferencias de Python se guarda en `historial_modelo.csv`; las capturas del panel se guardan como `evidencia_*.png`.

## Tablero HTML de la práctica

Abre `tablero.html` en Chrome o Edge. El tablero incluye resumen de lecturas, alertas y estado actual por zona; registro con fecha/hora y observación; vista previa NORMAL/ALERTA; botones de temperaturas rápidas; lecturas simuladas aleatorias; y carga de las cinco pruebas. Si el historial está vacío, **Cargar demo visual** añade 15 registros de ejemplo distribuidos entre las tres zonas. El panel **Análisis por zona** calcula promedio, mínima, máxima y porcentaje de alertas para las últimas 24 horas, los últimos 7 días o todo el historial. El gráfico se filtra por zona.

En el historial puedes buscar por zona, temperatura, estado u observación; ordenar ascendente o descendentemente por fecha, zona, temperatura, estado u observación; filtrar por zona, intervalo de fechas y alertas; e importar o exportar archivos. **Importar CSV** incorpora `historial_modelo.csv`; el tablero recalcula el estado con la regla de referencia y omite filas repetidas o inválidas. **Excel (.xlsx)** genera un informe con portada gráfica, indicadores, análisis por zona, barras de riesgo y detalle filtrado; las hojas están preparadas para imprimir en horizontal y las lecturas conservan encabezados y filtros. **CSV** conserva una alternativa sencilla con fecha ISO. El navegador conserva las lecturas localmente.

Para validar el campo obligatorio, borra la temperatura e intenta registrar: el navegador impide el envío. El botón **Cargar cinco pruebas** introduce 23,0; 24,9; 25,0; 25,1 y 25,3 °C.

## Diseño y criterio del modelo

`monitor.py` muestra un panel OpenCV a color de 1120 × 720 con encabezado degradado, tarjetas por estado, medidor visual de temperatura, confianza del modelo y comparación con la regla. El modo interactivo simula la entrada de zona y temperatura desde la terminal; cada lectura se presenta en el panel y se añade al CSV del modelo.

`entrenar.py` genera 5 000 temperaturas simuladas, etiqueta NORMAL como 0 y ALERTA como 1, separa 80% para entrenamiento y 20% para evaluación, entrena un clasificador sigmoide y lo convierte a TensorFlow Lite. La entrada se centra en el umbral: en 25,0 °C el puntaje queda en 0,5; por tanto, con la regla `puntaje >= 0.5`, 25,0 °C es ALERTA y 24,9 °C es NORMAL. La precisión de evaluación se calcula con datos simulados que siguen esa misma regla.

El tamaño del archivo se muestra al entrenar. Para comprobarlo manualmente:

```powershell
(Get-Item .\modelo.tflite).Length
```

Un modelo pequeño reduce el espacio Flash requerido; la memoria RAM para tensores y el intérprete también debe estar disponible en un dispositivo TinyML.
