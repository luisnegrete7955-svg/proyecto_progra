"""Generador de Señales Biomédicas Sintéticas — Módulo 19.

Genera señales ECG, EEG, EMG y signos vitales en formato CSV.

Uso:
    python generador_señales.py --help
    python generador_señales.py ecg --fc 72 --dur 30 --salida datos/ecg_normal.csv
    python generador_señales.py ecg --fc 130 --ruido 0.05 --salida datos/ecg_taqui.csv
    python generador_señales.py eeg --estado relajado --dur 60
    python generador_señales.py vitales --n 50 --salida datos/vitales.csv
"""

import argparse
import csv
import math
import random
import os
from datetime import datetime


# ---- Funciones generadoras ----

def gaussiana(t, A, mu, sigma):
    """Función gaussiana para modelar ondas cardíacas."""
    return A * math.exp(-((t - mu) ** 2) / (2 * sigma ** 2))


def ecg_sintetico(t, fc=72, ruido=0.02):
    """Genera un valor de ECG sintético (ritmo sinusal).

    Args:
        t (float): tiempo en segundos
        fc (float): frecuencia cardíaca [lpm]
        ruido (float): nivel de ruido gaussiano [mV]

    Returns:
        float: voltaje ECG en mV
    """
    periodo = 60.0 / fc
    tc = (t % periodo) / periodo
    s = (gaussiana(tc, 0.15, 0.18, 0.025)
         - gaussiana(tc, 0.10, 0.42, 0.010)
         + gaussiana(tc, 1.00, 0.46, 0.008)
         - gaussiana(tc, 0.22, 0.50, 0.008)
         + gaussiana(tc, 0.30, 0.68, 0.035))
    return s + random.gauss(0, ruido)


def eeg_sintetico(t, estado="relajado", ruido=0.05):
    """Genera un valor de EEG sintético según el estado cognitivo.

    Args:
        t (float): tiempo en segundos
        estado (str): 'sueño', 'relajado', 'alerta', 'concentrado'
        ruido (float): nivel de ruido

    Returns:
        float: voltaje EEG en μV
    """
    pi2 = 2 * math.pi
    amp = {
        "sueño":       (1.5, 0.5, 0.2, 0.05),
        "relajado":    (0.3, 0.4, 1.0, 0.30),
        "alerta":      (0.1, 0.2, 0.3, 0.80),
        "concentrado": (0.1, 0.1, 0.1, 1.20),
    }.get(estado, (0.3, 0.4, 1.0, 0.30))

    s = (amp[0] * math.sin(pi2 * 2 * t)
         + amp[1] * math.sin(pi2 * 6 * t)
         + amp[2] * math.sin(pi2 * 10 * t)
         + amp[3] * math.sin(pi2 * 20 * t))
    return (s + random.gauss(0, ruido)) * 50


def emg_sintetico(t, contraccion=0.5):
    """Genera un valor de EMG sintético.

    Args:
        t (float): tiempo en segundos
        contraccion (float): nivel de contracción [0-1]

    Returns:
        float: voltaje EMG en mV
    """
    amplitud = contraccion * 2.0
    return random.gauss(0, amplitud) + 0.05 * math.sin(2 * math.pi * 3 * t)


# ---- Funciones de escritura CSV ----

def guardar_csv(ruta, encabezados, filas, metadatos=None):
    """Guarda datos en CSV con metadatos opcionales.

    Args:
        ruta (str): ruta del archivo
        encabezados (list): nombres de columnas
        filas (list): lista de listas con datos
        metadatos (dict): metadatos a incluir como comentarios
    """
    os.makedirs(os.path.dirname(ruta) if os.path.dirname(ruta) else ".", exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        if metadatos:
            for k, v in metadatos.items():
                escritor.writerow([f"# {k}: {v}"])
        escritor.writerow(encabezados)
        escritor.writerows(filas)
    print(f"Archivo guardado: {ruta}  ({len(filas)} filas)")


# ---- Subcomandos ----

def cmd_ecg(args):
    """Genera señal ECG."""
    random.seed(args.seed)
    fs, dur, fc = args.fs, args.dur, args.fc
    n = fs * dur
    filas = [[round(i / fs, 5), round(ecg_sintetico(i / fs, fc, args.ruido), 6)]
             for i in range(n)]
    guardar_csv(args.salida, ["tiempo_s", "ecg_mV"], filas, {
        "Tipo": "ECG", "FC": f"{fc} lpm", "fs": f"{fs} Hz",
        "Duración": f"{dur} s", "Generado": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })


def cmd_eeg(args):
    """Genera señal EEG."""
    random.seed(args.seed)
    fs, dur = args.fs, args.dur
    n = fs * dur
    filas = [[round(i / fs, 5), round(eeg_sintetico(i / fs, args.estado), 4)]
             for i in range(n)]
    guardar_csv(args.salida, ["tiempo_s", "eeg_uV"], filas, {
        "Tipo": "EEG", "Estado": args.estado, "fs": f"{fs} Hz",
        "Duración": f"{dur} s", "Generado": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })


def cmd_emg(args):
    """Genera señal EMG."""
    random.seed(args.seed)
    fs, dur = 2000, args.dur
    n = fs * dur
    filas = [[round(i / fs, 5), round(emg_sintetico(i / fs, args.contraccion), 5)]
             for i in range(n)]
    guardar_csv(args.salida, ["tiempo_s", "emg_mV"], filas, {
        "Tipo": "EMG", "Contracción": args.contraccion,
        "fs": f"{fs} Hz", "Generado": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })


def cmd_vitales(args):
    """Genera base de datos de signos vitales de múltiples pacientes."""
    random.seed(args.seed)
    grupos = ["control", "hipertensión", "diabetes", "ICC"]
    filas = []

    for i in range(1, args.n + 1):
        grupo = random.choice(grupos)
        if grupo == "control":
            fc = random.gauss(70, 8)
            pa_sis, pa_dia = random.gauss(115, 10), random.gauss(75, 8)
            sdnn = random.gauss(90, 20)
        elif grupo == "hipertensión":
            fc = random.gauss(78, 12)
            pa_sis, pa_dia = random.gauss(152, 15), random.gauss(96, 10)
            sdnn = random.gauss(55, 18)
        elif grupo == "diabetes":
            fc = random.gauss(80, 10)
            pa_sis, pa_dia = random.gauss(130, 18), random.gauss(85, 10)
            sdnn = random.gauss(48, 15)
        else:  # ICC
            fc = random.gauss(92, 18)
            pa_sis, pa_dia = random.gauss(105, 20), random.gauss(70, 12)
            sdnn = random.gauss(30, 10)

        spo2 = random.gauss(97.5 if grupo != "ICC" else 94.0, 1.2)
        temp = random.gauss(36.6, 0.3)
        filas.append([
            f"P{i:03d}", random.randint(30, 80), random.choice(["M", "F"]), grupo,
            round(max(40, fc), 1), round(min(100, max(80, spo2)), 1),
            round(max(80, pa_sis), 1), round(max(50, pa_dia), 1),
            round(temp, 1), round(max(10, sdnn), 1),
        ])

    guardar_csv(args.salida,
                ["id", "edad", "sexo", "grupo", "fc", "spo2",
                 "pa_sistolica", "pa_diastolica", "temperatura", "sdnn_ms"],
                filas, {"Tipo": "Signos Vitales", "N": args.n,
                        "Generado": datetime.now().strftime("%Y-%m-%d %H:%M")})


# ---- Parser CLI ----

def main():
    """Punto de entrada del generador de señales."""
    parser = argparse.ArgumentParser(
        description="Generador de señales biomédicas sintéticas",
        epilog="Ejemplos:\n"
               "  python generador_señales.py ecg --fc 72 --dur 30\n"
               "  python generador_señales.py eeg --estado concentrado\n"
               "  python generador_señales.py vitales --n 100",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--seed", type=int, default=2024, help="Semilla aleatoria")
    sub = parser.add_subparsers(dest="señal", required=True)

    # ECG
    p_ecg = sub.add_parser("ecg", help="Electrocardiograma")
    p_ecg.add_argument("--fc", type=float, default=72, help="FC [lpm] (default: 72)")
    p_ecg.add_argument("--dur", type=int, default=10, help="Duración [s] (default: 10)")
    p_ecg.add_argument("--fs", type=int, default=500, help="fs [Hz] (default: 500)")
    p_ecg.add_argument("--ruido", type=float, default=0.02, help="Ruido [mV] (default: 0.02)")
    p_ecg.add_argument("--salida", default="datos/ecg_sintetico.csv")
    p_ecg.set_defaults(func=cmd_ecg)

    # EEG
    p_eeg = sub.add_parser("eeg", help="Electroencefalograma")
    p_eeg.add_argument("--estado", choices=["sueño", "relajado", "alerta", "concentrado"],
                       default="relajado")
    p_eeg.add_argument("--dur", type=int, default=10)
    p_eeg.add_argument("--fs", type=int, default=256)
    p_eeg.add_argument("--salida", default="datos/eeg_sintetico.csv")
    p_eeg.set_defaults(func=cmd_eeg)

    # EMG
    p_emg = sub.add_parser("emg", help="Electromiograma")
    p_emg.add_argument("--contraccion", type=float, default=0.5,
                       help="Nivel de contracción [0-1]")
    p_emg.add_argument("--dur", type=int, default=6)
    p_emg.add_argument("--salida", default="datos/emg_sintetico.csv")
    p_emg.set_defaults(func=cmd_emg)

    # Vitales
    p_vit = sub.add_parser("vitales", help="Signos vitales de múltiples pacientes")
    p_vit.add_argument("--n", type=int, default=50, help="Número de pacientes")
    p_vit.add_argument("--salida", default="datos/vitales_paciente.csv")
    p_vit.set_defaults(func=cmd_vitales)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
