"""Analizador de ECG por Línea de Comandos — Módulo 19.

Lee archivos CSV de señales ECG (generados por generador_señales.py o
cualquier fuente compatible), detecta picos R, calcula métricas de HRV
y genera un reporte clínico en texto plano o CSV.

Uso:
    python analizador_ecg_cli.py --archivo datos/ecg_sintetico.csv
    python analizador_ecg_cli.py --archivo datos/ecg_taqui.csv --umbral 0.35 --verbose
    python analizador_ecg_cli.py --generar --fc 55 --dur 30 --salida-ecg /tmp/ecg.csv
    python analizador_ecg_cli.py --batch datos/ --reporte reportes/resumen.csv
"""

import argparse
import csv
import math
import os
import random
from datetime import datetime


# ================================================================
# Constantes clínicas
# ================================================================

RANGOS_FC = {
    "bradicardia_severa": (0,   40),
    "bradicardia":        (40,  60),
    "normal":             (60, 100),
    "taquicardia":        (100, 150),
    "taquicardia_severa": (150, 999),
}

RANGOS_SDNN = {
    "muy_baja": (0,  20),
    "baja":     (20, 50),
    "normal":   (50, 100),
    "alta":     (100, 999),
}

UMBRAL_DEFAULT = 0.40        # fracción del máximo para detección de R
REFRACTARIO_MS = 200         # período refractario fisiológico [ms]


# ================================================================
# Módulo de generación (para --generar)
# ================================================================

def _gaussiana(t, A, mu, sigma):
    return A * math.exp(-((t - mu) ** 2) / (2 * sigma ** 2))


def _ecg_muestra(t, fc=72, ruido=0.02):
    """Genera un valor de ECG sintético en tiempo t."""
    periodo = 60.0 / fc
    tc = (t % periodo) / periodo
    s = (_gaussiana(tc, 0.15, 0.18, 0.025)
         - _gaussiana(tc, 0.10, 0.42, 0.010)
         + _gaussiana(tc, 1.00, 0.46, 0.008)
         - _gaussiana(tc, 0.22, 0.50, 0.008)
         + _gaussiana(tc, 0.30, 0.68, 0.035))
    return s + random.gauss(0, ruido)


def generar_ecg_csv(ruta, fc=72, duracion=30, fs=500, ruido=0.02, seed=2024):
    """Genera una señal ECG sintética y la guarda en CSV.

    Args:
        ruta (str): ruta de salida del archivo CSV
        fc (float): frecuencia cardíaca en lpm
        duracion (int): duración en segundos
        fs (int): frecuencia de muestreo en Hz
        ruido (float): nivel de ruido gaussiano en mV
        seed (int): semilla aleatoria para reproducibilidad
    """
    random.seed(seed)
    os.makedirs(os.path.dirname(ruta) if os.path.dirname(ruta) else ".", exist_ok=True)
    n = fs * duracion
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        escritor.writerow([f"# Tipo: ECG"])
        escritor.writerow([f"# FC: {fc} lpm"])
        escritor.writerow([f"# fs: {fs} Hz"])
        escritor.writerow([f"# Duración: {duracion} s"])
        escritor.writerow([f"# Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')}"])
        escritor.writerow(["tiempo_s", "ecg_mV"])
        for i in range(n):
            t = i / fs
            escritor.writerow([round(t, 5), round(_ecg_muestra(t, fc, ruido), 6)])
    print(f"ECG generado: {ruta}  ({n} muestras, FC={fc} lpm, {duracion}s)")


# ================================================================
# Módulo de lectura de CSV
# ================================================================

def leer_ecg_csv(ruta):
    """Lee un archivo CSV de ECG, omitiendo líneas de metadatos (#).

    Args:
        ruta (str): ruta del archivo CSV

    Returns:
        tuple: (tiempo, ecg, metadatos) donde tiempo y ecg son listas de float
               y metadatos es un dict con las claves leídas del encabezado #

    Raises:
        FileNotFoundError: si el archivo no existe
        ValueError: si el formato CSV es inválido
    """
    if not os.path.exists(ruta):
        raise FileNotFoundError(f"Archivo no encontrado: {ruta}")

    tiempo, ecg, metadatos = [], [], {}

    with open(ruta, "r", encoding="utf-8") as f:
        lector = csv.reader(f)
        for linea in lector:
            if not linea:
                continue
            celda = linea[0].strip()
            if celda.startswith("#"):
                partes = celda[1:].split(":", 1)
                if len(partes) == 2:
                    metadatos[partes[0].strip()] = partes[1].strip()
                continue
            if celda.lower() in ("tiempo_s", "tiempo", "t"):
                continue
            try:
                tiempo.append(float(linea[0]))
                ecg.append(float(linea[1]))
            except (ValueError, IndexError):
                continue

    if not tiempo:
        raise ValueError(f"No se encontraron datos numéricos en {ruta}")

    return tiempo, ecg, metadatos


# ================================================================
# Módulo de procesamiento
# ================================================================

def filtro_media_movil(señal, ventana=5):
    """Aplica filtro de media móvil centrado.

    Args:
        señal (list): señal de entrada
        ventana (int): tamaño de la ventana (debe ser impar)

    Returns:
        list: señal filtrada (mismo largo que entrada)
    """
    mitad = ventana // 2
    resultado = []
    for i in range(len(señal)):
        inicio = max(0, i - mitad)
        fin = min(len(señal), i + mitad + 1)
        resultado.append(sum(señal[inicio:fin]) / (fin - inicio))
    return resultado


def detectar_picos_r(ecg, fs, umbral_frac=0.40, refractario_ms=200):
    """Detecta picos R en la señal ECG.

    Args:
        ecg (list): señal ECG en mV
        fs (float): frecuencia de muestreo en Hz
        umbral_frac (float): fracción del valor máximo para el umbral
        refractario_ms (int): período refractario en ms (evita dobles detecciones)

    Returns:
        list: índices de los picos R detectados
    """
    if not ecg:
        return []

    maximo = max(ecg)
    if maximo <= 0:
        return []

    umbral = maximo * umbral_frac
    refractario_muestras = int(refractario_ms * fs / 1000)

    picos = []
    ultimo_pico = -refractario_muestras

    for i in range(1, len(ecg) - 1):
        if (ecg[i] > umbral
                and ecg[i] > ecg[i - 1]
                and ecg[i] > ecg[i + 1]
                and (i - ultimo_pico) > refractario_muestras):
            picos.append(i)
            ultimo_pico = i

    return picos


# ================================================================
# Módulo de métricas HRV
# ================================================================

def _media(valores):
    if not valores:
        return 0.0
    return sum(valores) / len(valores)


def _desviacion_std(valores):
    if len(valores) < 2:
        return 0.0
    m = _media(valores)
    return math.sqrt(sum((x - m) ** 2 for x in valores) / (len(valores) - 1))


def calcular_hrv(indices_r, fs):
    """Calcula métricas de variabilidad de la frecuencia cardíaca (HRV).

    Args:
        indices_r (list): índices de los picos R
        fs (float): frecuencia de muestreo en Hz

    Returns:
        dict: métricas HRV con claves:
            n_latidos, fc_media_lpm, fc_min_lpm, fc_max_lpm,
            sdnn_ms, rmssd_ms, pnn50, cv_rr
    """
    if len(indices_r) < 2:
        return {
            "n_latidos": len(indices_r),
            "fc_media_lpm": 0.0, "fc_min_lpm": 0.0, "fc_max_lpm": 0.0,
            "sdnn_ms": 0.0, "rmssd_ms": 0.0, "pnn50": 0.0, "cv_rr": 0.0,
        }

    rr_ms = [(indices_r[i + 1] - indices_r[i]) * 1000.0 / fs
             for i in range(len(indices_r) - 1)]

    fc_inst = [60000.0 / rr for rr in rr_ms if rr > 0]
    fc_media = _media(fc_inst)
    fc_min = min(fc_inst) if fc_inst else 0.0
    fc_max = max(fc_inst) if fc_inst else 0.0

    sdnn = _desviacion_std(rr_ms)

    diffs = [abs(rr_ms[i + 1] - rr_ms[i]) for i in range(len(rr_ms) - 1)]
    rmssd = math.sqrt(_media([d ** 2 for d in diffs])) if diffs else 0.0

    n50 = sum(1 for d in diffs if d > 50)
    pnn50 = (n50 / len(diffs) * 100) if diffs else 0.0

    media_rr = _media(rr_ms)
    cv_rr = (sdnn / media_rr * 100) if media_rr > 0 else 0.0

    return {
        "n_latidos": len(indices_r),
        "fc_media_lpm": round(fc_media, 1),
        "fc_min_lpm":   round(fc_min, 1),
        "fc_max_lpm":   round(fc_max, 1),
        "sdnn_ms":      round(sdnn, 2),
        "rmssd_ms":     round(rmssd, 2),
        "pnn50":        round(pnn50, 1),
        "cv_rr":        round(cv_rr, 2),
    }


# ================================================================
# Módulo de diagnóstico
# ================================================================

def clasificar_ritmo(fc_lpm):
    """Clasifica el ritmo cardíaco según la frecuencia cardíaca.

    Args:
        fc_lpm (float): frecuencia cardíaca en lpm

    Returns:
        str: clasificación del ritmo
    """
    for nombre, (minimo, maximo) in RANGOS_FC.items():
        if minimo <= fc_lpm < maximo:
            return nombre.replace("_", " ").title()
    return "Indeterminado"


def interpretar_hrv(metricas):
    """Genera interpretación clínica de las métricas HRV.

    Args:
        metricas (dict): salida de calcular_hrv()

    Returns:
        list: lista de cadenas con interpretaciones clínicas
    """
    interpretaciones = []
    fc = metricas["fc_media_lpm"]
    sdnn = metricas["sdnn_ms"]
    rmssd = metricas["rmssd_ms"]
    pnn50 = metricas["pnn50"]

    ritmo = clasificar_ritmo(fc)
    if "normal" in ritmo.lower():
        interpretaciones.append(f"Ritmo sinusal normal (FC={fc:.1f} lpm)")
    else:
        interpretaciones.append(f"ALERTA: {ritmo} (FC={fc:.1f} lpm)")

    if sdnn < 20:
        interpretaciones.append("HRV muy baja — posible disfunción autonómica severa")
    elif sdnn < 50:
        interpretaciones.append("HRV baja — reducción de la modulación autonómica")
    elif sdnn <= 100:
        interpretaciones.append("HRV normal — modulación autonómica adecuada")
    else:
        interpretaciones.append("HRV alta — excelente tono vagal")

    if rmssd < 15:
        interpretaciones.append("RMSSD bajo — predominio simpático marcado")
    elif rmssd < 40:
        interpretaciones.append("RMSSD normal-bajo")
    else:
        interpretaciones.append("RMSSD elevado — buen tono parasimpático")

    if pnn50 < 3:
        interpretaciones.append("pNN50 muy bajo — variabilidad beat-to-beat mínima")

    return interpretaciones


def analizar_ecg(tiempo, ecg, fs=None, umbral_frac=0.40, refractario_ms=200):
    """Realiza el análisis completo de una señal ECG.

    Args:
        tiempo (list): vector de tiempos en segundos
        ecg (list): señal ECG en mV
        fs (float | None): frecuencia de muestreo; si es None se estima
        umbral_frac (float): fracción del máximo para detección de R
        refractario_ms (int): período refractario en ms

    Returns:
        dict: resultados completos del análisis
    """
    if fs is None:
        if len(tiempo) > 1:
            dt = (tiempo[-1] - tiempo[0]) / (len(tiempo) - 1)
            fs = 1.0 / dt if dt > 0 else 500.0
        else:
            fs = 500.0

    duracion = tiempo[-1] - tiempo[0] if len(tiempo) > 1 else 0.0

    # Filtrado suave (ventana 5 muestras ≈ 10 ms a 500 Hz)
    ecg_filtrado = filtro_media_movil(ecg, ventana=5)

    # Detección de picos R
    indices_r = detectar_picos_r(ecg_filtrado, fs, umbral_frac, refractario_ms)
    tiempos_r = [tiempo[i] for i in indices_r]

    # Métricas HRV
    hrv = calcular_hrv(indices_r, fs)

    # Diagnóstico
    interpretaciones = interpretar_hrv(hrv)

    return {
        "duracion_s":     round(duracion, 2),
        "fs_hz":          round(fs, 1),
        "n_muestras":     len(ecg),
        "tiempos_r":      tiempos_r,
        "hrv":            hrv,
        "ritmo":          clasificar_ritmo(hrv["fc_media_lpm"]),
        "interpretacion": interpretaciones,
    }


# ================================================================
# Módulo de reportes
# ================================================================

def generar_reporte_txt(resultados, id_paciente="PACIENTE", ruta_salida=None):
    """Genera un reporte clínico en texto plano.

    Args:
        resultados (dict): salida de analizar_ecg()
        id_paciente (str): identificador del paciente
        ruta_salida (str | None): si se proporciona, guarda el archivo

    Returns:
        str: texto del reporte
    """
    hrv = resultados["hrv"]
    sep = "=" * 56
    lineas = [
        sep,
        "  REPORTE DE ANÁLISIS ECG",
        f"  Paciente : {id_paciente}",
        f"  Fecha    : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        sep,
        "",
        "  SEÑAL",
        f"    Duración        : {resultados['duracion_s']} s",
        f"    fs              : {resultados['fs_hz']} Hz",
        f"    Muestras        : {resultados['n_muestras']}",
        "",
        "  DETECCIÓN DE PICOS R",
        f"    Latidos detectados : {hrv['n_latidos']}",
        f"    Latidos/min (media): {hrv['fc_media_lpm']} lpm",
        f"    FC mínima          : {hrv['fc_min_lpm']} lpm",
        f"    FC máxima          : {hrv['fc_max_lpm']} lpm",
        "",
        "  MÉTRICAS HRV",
        f"    SDNN   : {hrv['sdnn_ms']} ms",
        f"    RMSSD  : {hrv['rmssd_ms']} ms",
        f"    pNN50  : {hrv['pnn50']} %",
        f"    CV-RR  : {hrv['cv_rr']} %",
        "",
        "  DIAGNÓSTICO",
        f"    Ritmo  : {resultados['ritmo']}",
    ]
    for interp in resultados["interpretacion"]:
        lineas.append(f"    → {interp}")
    lineas += ["", sep, "  * Análisis automático — requiere validación clínica *", sep]

    reporte = "\n".join(lineas)

    if ruta_salida:
        os.makedirs(os.path.dirname(ruta_salida) if os.path.dirname(ruta_salida) else ".", exist_ok=True)
        with open(ruta_salida, "w", encoding="utf-8") as f:
            f.write(reporte)
        print(f"Reporte guardado: {ruta_salida}")

    return reporte


def guardar_reporte_csv(resultados, id_paciente, ruta_salida):
    """Guarda las métricas HRV en formato CSV (modo append).

    Args:
        resultados (dict): salida de analizar_ecg()
        id_paciente (str): identificador del paciente
        ruta_salida (str): ruta del archivo CSV
    """
    hrv = resultados["hrv"]
    encabezados = ["id", "duracion_s", "n_latidos", "fc_media_lpm",
                   "fc_min_lpm", "fc_max_lpm", "sdnn_ms", "rmssd_ms",
                   "pnn50", "cv_rr", "ritmo", "timestamp"]

    ya_existe = os.path.exists(ruta_salida)
    os.makedirs(os.path.dirname(ruta_salida) if os.path.dirname(ruta_salida) else ".", exist_ok=True)

    with open(ruta_salida, "a", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=encabezados)
        if not ya_existe:
            escritor.writeheader()
        escritor.writerow({
            "id":           id_paciente,
            "duracion_s":   resultados["duracion_s"],
            "n_latidos":    hrv["n_latidos"],
            "fc_media_lpm": hrv["fc_media_lpm"],
            "fc_min_lpm":   hrv["fc_min_lpm"],
            "fc_max_lpm":   hrv["fc_max_lpm"],
            "sdnn_ms":      hrv["sdnn_ms"],
            "rmssd_ms":     hrv["rmssd_ms"],
            "pnn50":        hrv["pnn50"],
            "cv_rr":        hrv["cv_rr"],
            "ritmo":        resultados["ritmo"],
            "timestamp":    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })


# ================================================================
# Modo batch
# ================================================================

def procesar_batch(directorio, reporte_csv, umbral_frac=0.40,
                   refractario_ms=200, verbose=False):
    """Procesa todos los archivos ECG CSV en un directorio.

    Args:
        directorio (str): directorio con archivos .csv
        reporte_csv (str): ruta del CSV consolidado de resultados
        umbral_frac (float): umbral de detección de picos R
        refractario_ms (int): período refractario en ms
        verbose (bool): mostrar detalles de cada archivo
    """
    if not os.path.isdir(directorio):
        print(f"ERROR: '{directorio}' no es un directorio válido")
        return

    archivos = [f for f in os.listdir(directorio)
                if f.lower().endswith(".csv") and not f.startswith("_")]

    if not archivos:
        print(f"No se encontraron archivos CSV en: {directorio}")
        return

    print(f"\nProcesando {len(archivos)} archivo(s) en '{directorio}'...")
    procesados, errores = 0, 0

    for nombre in sorted(archivos):
        ruta = os.path.join(directorio, nombre)
        id_paciente = os.path.splitext(nombre)[0]
        try:
            tiempo, ecg, _ = leer_ecg_csv(ruta)
            resultados = analizar_ecg(tiempo, ecg, umbral_frac=umbral_frac,
                                      refractario_ms=refractario_ms)
            guardar_reporte_csv(resultados, id_paciente, reporte_csv)
            if verbose:
                hrv = resultados["hrv"]
                print(f"  {nombre:<35} FC={hrv['fc_media_lpm']:6.1f} lpm  "
                      f"SDNN={hrv['sdnn_ms']:5.1f} ms  [{resultados['ritmo']}]")
            else:
                print(f"  ✓ {nombre}")
            procesados += 1
        except Exception as e:
            print(f"  ✗ {nombre}: {e}")
            errores += 1

    print(f"\nResumen: {procesados} procesados, {errores} errores")
    print(f"Reporte consolidado: {reporte_csv}")


# ================================================================
# CLI
# ================================================================

def construir_parser():
    """Construye el parser de argumentos CLI."""
    parser = argparse.ArgumentParser(
        description="Analizador de ECG — Módulo 19",
        epilog=(
            "Ejemplos:\n"
            "  python analizador_ecg_cli.py --archivo datos/ecg_sintetico.csv\n"
            "  python analizador_ecg_cli.py --generar --fc 130 --dur 60\n"
            "  python analizador_ecg_cli.py --batch datos/ --reporte out/resumen.csv"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--archivo",  metavar="CSV",
                      help="Analizar un archivo ECG CSV existente")
    modo.add_argument("--generar",  action="store_true",
                      help="Generar señal sintética y analizar")
    modo.add_argument("--batch",    metavar="DIR",
                      help="Procesar todos los CSV en un directorio")

    # Parámetros de análisis
    parser.add_argument("--umbral",       type=float, default=UMBRAL_DEFAULT,
                        help=f"Fracción del máximo para detección R (default: {UMBRAL_DEFAULT})")
    parser.add_argument("--refractario",  type=int,   default=REFRACTARIO_MS,
                        help=f"Período refractario en ms (default: {REFRACTARIO_MS})")

    # Parámetros de generación
    gen = parser.add_argument_group("Opciones de generación (--generar)")
    gen.add_argument("--fc",        type=float, default=72,
                     help="Frecuencia cardíaca [lpm] (default: 72)")
    gen.add_argument("--dur",       type=int,   default=30,
                     help="Duración [s] (default: 30)")
    gen.add_argument("--fs",        type=int,   default=500,
                     help="Frecuencia de muestreo [Hz] (default: 500)")
    gen.add_argument("--ruido",     type=float, default=0.02,
                     help="Nivel de ruido [mV] (default: 0.02)")
    gen.add_argument("--seed",      type=int,   default=2024,
                     help="Semilla aleatoria (default: 2024)")
    gen.add_argument("--salida-ecg", default="datos/ecg_temp.csv",
                     help="Ruta del ECG generado (default: datos/ecg_temp.csv)")

    # Salida
    out = parser.add_argument_group("Opciones de salida")
    out.add_argument("--paciente",   default="PACIENTE",
                     help="ID del paciente (default: PACIENTE)")
    out.add_argument("--reporte",    metavar="ARCHIVO",
                     help="Guardar reporte TXT en este archivo")
    out.add_argument("--csv",        metavar="ARCHIVO",
                     help="Guardar métricas en CSV (modo append)")

    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Mostrar detalles adicionales")

    return parser


def main():
    """Punto de entrada del analizador ECG."""
    parser = construir_parser()
    args = parser.parse_args()

    # ---- Modo batch ----
    if args.batch:
        reporte_csv = args.reporte or "reportes/batch_ecg.csv"
        procesar_batch(args.batch, reporte_csv,
                       umbral_frac=args.umbral,
                       refractario_ms=args.refractario,
                       verbose=args.verbose)
        return

    # ---- Modo generar ----
    if args.generar:
        generar_ecg_csv(args.salida_ecg, fc=args.fc, duracion=args.dur,
                        fs=args.fs, ruido=args.ruido, seed=args.seed)
        ruta_csv = args.salida_ecg
        id_paciente = args.paciente if args.paciente != "PACIENTE" else f"SINTETICO_FC{int(args.fc)}"
    else:
        # ---- Modo archivo ----
        ruta_csv = args.archivo
        id_paciente = args.paciente

    # Lectura
    if args.verbose:
        print(f"\nLeyendo: {ruta_csv}")
    tiempo, ecg, metadatos = leer_ecg_csv(ruta_csv)

    if args.verbose and metadatos:
        print("Metadatos del archivo:")
        for k, v in metadatos.items():
            print(f"  {k}: {v}")

    # Estimación de fs desde metadatos si está disponible
    fs = None
    if "fs" in metadatos:
        try:
            fs = float(metadatos["fs"].replace(" Hz", ""))
        except ValueError:
            pass

    # Análisis
    if args.verbose:
        print(f"\nAnalizando {len(ecg)} muestras...")
    resultados = analizar_ecg(tiempo, ecg, fs=fs,
                               umbral_frac=args.umbral,
                               refractario_ms=args.refractario)

    # Reporte en consola
    reporte = generar_reporte_txt(resultados, id_paciente, ruta_salida=args.reporte)
    print(reporte)

    # Guardar CSV si se solicitó
    if args.csv:
        guardar_reporte_csv(resultados, id_paciente, args.csv)
        print(f"Métricas guardadas en: {args.csv}")


if __name__ == "__main__":
    main()
