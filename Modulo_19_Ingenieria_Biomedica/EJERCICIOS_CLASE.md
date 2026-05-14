# Módulo 19 — Ejercicios de Clase: Ingeniería Biomédica

**Universidad de Guadalajara | Dr. Pierre Delice**
**Duración total:** 5 sesiones de ~90 minutos

---

## Sesión 1 — Señales Biomédicas Sintéticas

**Objetivo:** Modelar señales fisiológicas usando funciones matemáticas elementales.

### Actividad 1.1 — Calibrar la onda P del ECG (15 min)

El modelo de ECG usa cinco funciones gaussianas. La onda P (primera deflexión)
se controla con tres parámetros: amplitud A, posición mu y anchura sigma.

```python
import math

def gaussiana(t, A, mu, sigma):
    return A * math.exp(-((t - mu) ** 2) / (2 * sigma ** 2))

# Onda P actual: gaussiana(tc, 0.15, 0.18, 0.025)
# Modificar para simular una onda P prominente (hipertrofia auricular)
# Pista: aumentar A y sigma
```

**Tarea:** Ajusta A y sigma para que la onda P tenga amplitud ≥ 0.25 mV
y sea visiblemente más ancha. ¿En qué condición clínica se observa esto?

---

### Actividad 1.2 — Comparar estados EEG (20 min)

```python
import math, random

ESTADOS = {
    "sueño":       (1.5, 0.5, 0.2, 0.05),
    "relajado":    (0.3, 0.4, 1.0, 0.30),
    "alerta":      (0.1, 0.2, 0.3, 0.80),
    "concentrado": (0.1, 0.1, 0.1, 1.20),
}
# Las tuplas son (amp_delta, amp_theta, amp_alpha, amp_beta)

def eeg_sintetico(t, estado="relajado", ruido=0.05):
    pi2 = 2 * math.pi
    amp = ESTADOS.get(estado, ESTADOS["relajado"])
    s = (amp[0] * math.sin(pi2 * 2 * t)    # delta 2 Hz
       + amp[1] * math.sin(pi2 * 6 * t)    # theta 6 Hz
       + amp[2] * math.sin(pi2 * 10 * t)   # alpha 10 Hz
       + amp[3] * math.sin(pi2 * 20 * t))  # beta  20 Hz
    return (s + random.gauss(0, ruido)) * 50

# TODO: calcular la amplitud media (|señal|) para cada estado
# durante t = 0..5 s, fs = 256 Hz
# ¿Cuál estado tiene mayor potencia en banda beta?
```

**Tarea:** Calcula la amplitud RMS para cada estado. Interpreta clínicamente.

---

### Actividad 1.3 — Señal compuesta SpO₂ + Ruido (25 min)

```python
def spo2_ppg(t, fc=72, spo2_media=98.0):
    """Señal fotopletismográfica (PPG) pulsátil.
    TODO: implementar esta función usando:
    - Componente pulsátil: Gaussiana centrada en el sístole
    - Modulación respiratoria: sin(2π * 0.25 * t) × 0.3
    - Valor basal: spo2_media - 2.0
    - Ruido: gauss(0, 0.1)
    """
    pass

# Probar: generar 10 segundos de señal con fc=72 y fc=110
# Comparar visualmente el período de los pulsos
```

**Entrega:** Implementa `spo2_ppg()` y grafica dos casos: SpO₂=98% y SpO₂=88%.

---

### Actividad 1.4 — Generador CLI (30 min)

```bash
# Explorar el script del módulo
python scripts/generador_señales.py --help
python scripts/generador_señales.py ecg --fc 72 --dur 10 --salida datos/normal.csv
python scripts/generador_señales.py ecg --fc 130 --ruido 0.05 --salida datos/taqui.csv
python scripts/generador_señales.py vitales --n 20 --salida datos/vitales.csv
```

**Tarea:** Genera cuatro archivos ECG (bradicardia=45 lpm, normal=72, taquicardia=130,
taquicardia severa=160) y un CSV de signos vitales con 30 pacientes.
¿Qué diferencias observas en los archivos CSV de cada condición?

---

## Sesión 2 — Procesamiento de Señales

**Objetivo:** Aplicar filtros y detección de características sobre señales biomédicas.

### Actividad 2.1 — Efectos del Ruido (20 min)

```python
def agregar_ruido_red(señal, fs=500, amplitud=0.05, frecuencia=60):
    """Ruido de interferencia electromagnética de la red eléctrica.
    Args:
        señal: lista de muestras
        fs: frecuencia de muestreo
        amplitud: amplitud del ruido en mV
        frecuencia: 50 Hz (Europa) o 60 Hz (México)
    """
    pi2 = 2 * __import__('math').pi
    return [s + amplitud * __import__('math').sin(pi2 * frecuencia * i / fs)
            for i, s in enumerate(señal)]

# Probar con amplitudes: 0.01, 0.05, 0.15, 0.40
# ¿A qué amplitud ya no se distinguen los picos R?
```

**Tarea:** Determina el umbral de amplitud de ruido que impide la detección
correcta de picos R. Expresa como relación señal/ruido (SNR).

---

### Actividad 2.2 — Comparar Ventanas del Filtro MA (25 min)

```python
def filtro_media_movil(señal, ventana=5):
    mitad = ventana // 2
    resultado = []
    for i in range(len(señal)):
        inicio = max(0, i - mitad)
        fin = min(len(señal), i + mitad + 1)
        resultado.append(sum(señal[inicio:fin]) / (fin - inicio))
    return resultado

# Aplica el filtro con ventanas: 3, 11, 21, 51 muestras
# sobre una señal ECG con ruido de red (amplitud=0.10)
# Observa: ¿qué pasa con el pico R al aumentar la ventana?
```

**Tarea:** Encuentra la ventana óptima que elimina el ruido de 60 Hz
sin distorsionar el pico R. Justifica con el criterio de Nyquist
(fnyquist = 250 Hz, la señal ECG útil llega hasta ~150 Hz).

---

### Actividad 2.3 — Detector de Picos R (30 min)

```python
def detectar_picos_r(ecg, fs, umbral_frac=0.40, refractario_ms=200):
    """
    Algoritmo de umbral + período refractario.

    TODO: modificar para implementar una versión adaptativa:
    - El umbral se recalcula cada 5 segundos como 40% del máximo local
    - Esto permite detectar señales con ganancia variable (arritmias)

    Ventaja: funciona aunque la amplitud del ECG cambie durante el registro.
    """
    pass
```

**Tarea:** Implementa la versión con umbral adaptativo y compárala con
la versión de umbral fijo sobre una señal con amplitud decreciente
(simula electrodo que se despega). ¿Cuál tiene menos falsos negativos?

---

### Actividad 2.4 — HRV de dos pacientes (15 min)

```python
# Paciente A: control (FC ≈ 68 lpm, ritmo regular)
# Paciente B: estrés crónico (FC ≈ 88 lpm, HRV reducida)

def calcular_hrv_basico(indices_r, fs):
    rr_ms = [(indices_r[i+1] - indices_r[i]) * 1000 / fs
             for i in range(len(indices_r)-1)]

    n = len(rr_ms)
    media = sum(rr_ms) / n
    sdnn = (sum((x - media)**2 for x in rr_ms) / (n-1)) ** 0.5

    diffs = [abs(rr_ms[i+1] - rr_ms[i]) for i in range(n-1)]
    rmssd = (sum(d**2 for d in diffs) / len(diffs)) ** 0.5 if diffs else 0
    pnn50 = sum(1 for d in diffs if d > 50) / len(diffs) * 100 if diffs else 0

    return {"sdnn": round(sdnn, 1), "rmssd": round(rmssd, 1), "pnn50": round(pnn50, 1)}
```

**Preguntas:** ¿Por qué el paciente B tiene SDNN menor?
¿Qué sistema nervioso autónomo predomina en el paciente A?

---

## Sesión 3 — Visualización Clínica

**Objetivo:** Construir gráficas clínicamente informativas con matplotlib.

### Actividad 3.1 — Dashboard de un Canal (20 min)

```python
import matplotlib.pyplot as plt

def graficar_ecg_simple(tiempo, ecg, indices_r=None, titulo="ECG"):
    """
    Requisitos visuales de un ECG clínico:
    - Fondo cuadriculado (1 mm = 0.04 s = 0.1 mV → cuadro pequeño)
    - Cuadro grande = 5 mm = 0.2 s = 0.5 mV
    - Color de traza: negro sobre fondo rosa/rojo pálido
    - Picos R marcados con triángulos rojos (si se proporcionan)

    TODO: implementar con plt.subplots() y los parámetros anteriores
    """
    pass
```

**Tarea:** Implementa `graficar_ecg_simple()` y aplícala a tres ECGs:
normal (FC=72), taquicardia (FC=130) y bradicardia (FC=45).

---

### Actividad 3.2 — Tendencia de FC en 24h (25 min)

```python
import math, random

def simular_fc_24h(fc_base=70, seed=42):
    """Simula la variación circadiana de FC durante 24 horas.

    Modelo: FC(h) = fc_base + A_circadiano * sin(2π(h-10)/24) + ruido

    Valores típicos:
    - FC mínima: ~3-5 am (sueño profundo)
    - FC máxima: ~10-12 am (actividad matutina)
    - Amplitud circadiana: ±10-15 lpm
    """
    random.seed(seed)
    horas = [h * 0.5 for h in range(49)]  # cada 30 min, 24 horas
    fc = []
    for h in horas:
        circadiano = 12 * math.sin(2 * math.pi * (h - 10) / 24)
        fc.append(fc_base + circadiano + random.gauss(0, 3))
    return horas, fc

# TODO: graficar con:
# - Banda de referencia sombreada (60-100 lpm)
# - Marcadores de SUEÑO (0-7h), ACTIVIDAD (8-18h), DESCANSO (19-23h)
# - Anotaciones con flechas en el mínimo y máximo
```

**Entrega:** Gráfica con zonas sombreadas y anotaciones clínicas.

---

### Actividad 3.3 — Dashboard Multi-Canal (45 min)

```python
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec

def dashboard_uci(datos_paciente, id_paciente="P-001"):
    """
    Dashboard estilo UCI con 4 canales + panel de valores.

    Layout con GridSpec(4, 5):
    - Columnas 0-3: señales ECG, SpO2, PA, Resp (una por fila)
    - Columna 4: panel de valores numéricos con alertas

    Colores estilo monitor:
    - Fondo: #0A0A0A
    - ECG: #00FF41 (verde)
    - SpO2: #FF6B35 (naranja)
    - PA: #FF4444 (rojo)
    - Resp: #4FC3F7 (azul)

    TODO: implementar este dashboard completo
    """
    pass
```

**Tarea:** Implementa el dashboard para dos pacientes:
- Paciente A: parámetros normales
- Paciente B: SpO₂=88%, FC=125 lpm (paciente crítico)

---

## Sesión 4 — Análisis Estadístico y Procesamiento de Imágenes

**Objetivo:** Aplicar estadística descriptiva a datos clínicos y procesar imágenes médicas.

### Actividad 4.1 — Estadísticas de Grupo (25 min)

```python
# Base de datos de 60 pacientes (generada con vitales_pacientes.csv)
# Grupos: control, hipertensión, diabetes, ICC

def estadisticas_grupo(datos, variable):
    """
    Calcula estadísticas para una variable por grupo diagnóstico.

    Args:
        datos: lista de dicts con claves 'grupo' y la variable
        variable: nombre de la columna (ej. 'pa_sistolica')

    Returns:
        dict: {grupo: {media, ds, mediana, iqr, n}}

    TODO: implementar desde cero sin numpy/statistics
    """
    pass

# Probar con pa_sistolica y comparar los 4 grupos
# ¿Qué grupo tiene la PA más alta? ¿Cuál tiene mayor variabilidad?
```

**Tarea:** Calcula y presenta en tabla la media ± DS de FC, PA sistólica
y SpO₂ por grupo diagnóstico.

---

### Actividad 4.2 — Detección de Outliers Clínicos (20 min)

```python
def detectar_outliers_iqr(valores, k=1.5):
    """
    Método de Tukey: outliers fuera de [Q1 - k*IQR, Q3 + k*IQR].

    En clínica, k=1.5 detecta valores atípicos estadísticos.
    k=3.0 detecta valores extremos (probable error de medición).

    TODO: implementar y aplicar a la columna 'sdnn_ms' del CSV de vitales
    """
    pass

# Preguntas:
# - ¿Cuántos outliers hay en SDNN para el grupo ICC?
# - ¿Son todos errores de medición o algunos son clinicamente posibles?
# - ¿Cómo afectan los outliers a la media vs la mediana?
```

---

### Actividad 4.3 — Segmentación de Imagen de Microscopía (45 min)

```python
# Imagen de microscopía sintética: matriz 2D (200×200 píxeles)
# Rango de intensidad: 0.0 (negro) a 1.0 (blanco)

def generar_imagen_celulas(alto=200, ancho=200, n_celulas=8, seed=42):
    """
    Genera imagen sintética con células (blobs gaussianos claros
    sobre fondo oscuro).

    TODO: cada célula es una Gaussiana 2D centrada aleatoriamente
    con sigma entre 8 y 15 píxeles y amplitud entre 0.6 y 0.95.
    Añadir ruido gaussiano de desviación 0.05.
    """
    pass

def umbralizar(imagen, umbral=0.5):
    """Binariza la imagen: píxeles > umbral → 1.0, resto → 0.0."""
    pass

def contar_celulas_bfs(imagen_binaria):
    """
    Conectividad 4 (arriba, abajo, izq, der).
    Retorna lista de regiones con {'area', 'centroide_x', 'centroide_y'}.
    """
    pass

# Flujo completo:
# 1. Generar imagen → 2. Umbralizar → 3. Contar → 4. Reportar estadísticas
```

**Entrega:** Imagen original, imagen umbralizada y tabla con
área y centroide de cada célula detectada.

---

## Sesión 5 — CLI, Automatización y Proyecto Final

**Objetivo:** Integrar todos los componentes en herramientas de línea de comandos.

### Actividad 5.1 — Explorar el Analizador ECG (20 min)

```bash
# Ejecutar el analizador ECG en sus tres modos
python scripts/analizador_ecg_cli.py --help

# Modo generar: crea ECG sintético y lo analiza inmediatamente
python scripts/analizador_ecg_cli.py --generar --fc 72  --dur 30
python scripts/analizador_ecg_cli.py --generar --fc 130 --dur 30 --id TAQUICARDIA

# Modo archivo: analiza un CSV existente
python scripts/analizador_ecg_cli.py --archivo datos/ecg_sintetico.csv --verbose

# Guardar reporte
python scripts/analizador_ecg_cli.py --generar --fc 55 \
    --reporte reportes/bradicardia.txt \
    --csv reportes/metricas.csv
```

**Preguntas:**
1. ¿Qué parámetros HRV cambian más entre FC=55, FC=72 y FC=130?
2. ¿Por qué el umbral por defecto (0.40) podría fallar con señales ruidosas?
3. ¿Cuándo conviene usar `--umbral 0.25`?

---

### Actividad 5.2 — Batch Processing (25 min)

```bash
# Generar un lote de señales con diferentes condiciones
python scripts/generador_señales.py ecg --fc 45  --salida datos/bradicardia.csv
python scripts/generador_señales.py ecg --fc 72  --salida datos/normal.csv
python scripts/generador_señales.py ecg --fc 100 --salida datos/limite.csv
python scripts/generador_señales.py ecg --fc 130 --ruido 0.08 --salida datos/taquicardia.csv
python scripts/generador_señales.py ecg --fc 160 --ruido 0.10 --salida datos/taqui_severa.csv

# Procesar todo el lote
python scripts/analizador_ecg_cli.py --batch datos/ \
    --reporte reportes/batch.csv --verbose
```

**Tarea:** Agrega al script `analizador_ecg_cli.py` una función que
calcule estadísticas del batch: FC media, mínima, máxima y distribución
de diagnósticos. ¿Qué porcentaje de señales muestra taquicardia?

---

### Actividad 5.3 — Monitor Virtual (20 min)

```bash
# Ejecutar el monitor en modo consola (sin necesidad de GUI)
python scripts/monitor_virtual.py --sin-grafica --duracion 20

# Presets clínicos
python scripts/monitor_virtual.py --taquicardia --sin-grafica --duracion 15
python scripts/monitor_virtual.py --hipoxia --sin-grafica --duracion 15
python scripts/monitor_virtual.py --shock --sin-grafica --duracion 15

# Guardar log de sesión
python scripts/monitor_virtual.py --hipertension \
    --sin-grafica --duracion 30 --reporte reportes/sesion_hta.txt
```

**Preguntas:**
1. En el preset `--shock`, ¿qué parámetros activan ALARMA vs PRECAUCIÓN?
2. ¿Por qué la FC real mostrada difiere ligeramente de la FC configurada?
3. ¿Qué umbrales cambiarías para un paciente pediátrico (FC normal 80-130)?

---

### Actividad 5.4 — Diseño del Proyecto Final (25 min)

En equipos de 2-3 personas, elegir una opción del `06_proyecto_final.ipynb`
y completar el documento de diseño:

```
DOCUMENTO DE DISEÑO — PROYECTO FINAL
=====================================
Equipo: _______________________________________________
Opción elegida: [ ] A  [ ] B  [ ] C  [ ] D  [ ] E

1. Problema clínico:
   ¿Qué condición médica detecta o analiza su sistema?
   _________________________________________________

2. Módulos a usar (marcar al menos 3):
   [ ] Señales biomédicas   [ ] Procesamiento
   [ ] Visualización        [ ] Estadística
   [ ] Imágenes médicas     [ ] CLI/Automatización

3. Arquitectura:
   Entrada: ____________________________________________
   Procesamiento: ______________________________________
   Salida: _____________________________________________
   CLI: python _____________.py --help

4. Valores de referencia clínicos:
   Variable 1: _____ Rango normal: [___, ___] Fuente: _____
   Variable 2: _____ Rango normal: [___, ___] Fuente: _____

5. Limitaciones conocidas:
   _________________________________________________

6. División del trabajo:
   Integrante 1 (_____): ______________________________
   Integrante 2 (_____): ______________________________
   Integrante 3 (_____): ______________________________
```

---

## Rúbrica de Ejercicios de Clase

| Sesión | Actividades | Puntos |
|--------|-------------|--------|
| Sesión 1 | Actividades 1.1–1.4 | 20 |
| Sesión 2 | Actividades 2.1–2.4 | 20 |
| Sesión 3 | Actividades 3.1–3.3 | 20 |
| Sesión 4 | Actividades 4.1–4.3 | 20 |
| Sesión 5 | Actividades 5.1–5.4 | 20 |
| **Total** | | **100** |

### Criterios por Actividad

- **Completo (100%):** código funciona, responde preguntas con justificación clínica
- **Parcial (60%):** código funciona pero falta justificación o análisis
- **Intento (30%):** código incompleto pero demuestra comprensión del concepto
- **No entregado (0%)**

### Bonificación (+5 pts por actividad)

- Código incluye manejo de errores (`try/except`) apropiado
- Agrega una prueba manual con `assert` para verificar la lógica
- Propone una mejora clínicamente justificada con referencia bibliográfica

---

## Referencias Clínicas

| Señal | Rango Normal | Patología |
|-------|-------------|-----------|
| FC | 60–100 lpm | <60 bradicardia, >100 taquicardia |
| SpO₂ | 95–100 % | <90% hipoxia severa |
| PA sistólica | 90–139 mmHg | <90 hipotensión, ≥140 hipertensión |
| PA diastólica | 60–89 mmHg | ≥90 hipertensión diastólica |
| SDNN | ≥50 ms | <20 ms disfunción autonómica severa |
| RMSSD | 20–80 ms | <15 ms predominio simpático marcado |
| Resp | 12–20 rpm | <12 bradipnea, >20 taquipnea |
| Temperatura | 36.1–37.2 °C | >38 fiebre, <35 hipotermia |

*Fuentes: AHA/ACC 2023 Guidelines; Task Force HRV (1996); WHO Vital Signs*

---

*Universidad de Guadalajara · Dr. Pierre Delice · Módulo 19: Ingeniería Biomédica*
