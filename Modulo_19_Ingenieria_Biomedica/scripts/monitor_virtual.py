"""Monitor de Paciente Virtual — Módulo 19.

Simula un monitor de UCI con cuatro canales (ECG, SpO₂, Presión Arterial,
Respiración) actualizados en tiempo real usando matplotlib.animation.
Incluye sistema de alertas con umbrales configurables.

Uso:
    python monitor_virtual.py
    python monitor_virtual.py --id P-001 --fc 88 --spo2 94 --pa-sis 155
    python monitor_virtual.py --taquicardia
    python monitor_virtual.py --hipoxia
    python monitor_virtual.py --duracion 60 --sin-grafica --reporte reportes/sesion.txt
"""

import argparse
import math
import random
import time
import os
from datetime import datetime

try:
    import matplotlib.pyplot as plt
    import matplotlib.gridspec as gridspec
    from matplotlib.animation import FuncAnimation
    MATPLOTLIB_DISPONIBLE = True
except ImportError:
    MATPLOTLIB_DISPONIBLE = False


# ================================================================
# Constantes clínicas
# ================================================================

RANGOS_NORMALES = {
    "fc":           (60,   100),
    "spo2":         (95,   100),
    "pa_sistolica": (90,   139),
    "pa_diastolica":(60,    89),
    "resp_rpm":     (12,    20),
}

# Colores por canal (estilo monitor de UCI)
COLOR_ECG    = "#00FF41"   # verde fosforescente
COLOR_SPO2   = "#FF6B35"   # naranja
COLOR_PA     = "#FF4444"   # rojo
COLOR_RESP   = "#4FC3F7"   # azul claro
COLOR_FONDO  = "#0A0A0A"   # negro casi puro
COLOR_PANEL  = "#111111"
COLOR_ALERTA = "#FF0000"
COLOR_NORMAL = "#00FF41"
COLOR_PRECAU = "#FFAA00"

VENTANA_S = 8      # segundos mostrados en pantalla
FS = 100           # frecuencia de muestreo de la simulación (Hz)


# ================================================================
# Generadores de señal
# ================================================================

def _gaussiana(t, A, mu, sigma):
    return A * math.exp(-((t - mu) ** 2) / (2 * sigma ** 2))


def ecg_muestra(tc, ruido=0.02):
    """Genera un valor ECG para la fase cardíaca tc ∈ [0, 1]."""
    s = (_gaussiana(tc, 0.15, 0.18, 0.025)
         - _gaussiana(tc, 0.10, 0.42, 0.010)
         + _gaussiana(tc, 1.00, 0.46, 0.008)
         - _gaussiana(tc, 0.22, 0.50, 0.008)
         + _gaussiana(tc, 0.30, 0.68, 0.035))
    return s + random.gauss(0, ruido)


def spo2_muestra(t, fc, spo2_media=98.0):
    """Genera una muestra de SpO₂/PPG pulsátil."""
    periodo = 60.0 / fc
    tc = (t % periodo) / periodo
    base = spo2_media - 2.0
    pulsatil = 2.0 * math.exp(-((tc - 0.25) ** 2) / (2 * 0.06 ** 2))
    respiratorio = 0.3 * math.sin(2 * math.pi * 0.25 * t)
    return base + pulsatil + respiratorio + random.gauss(0, 0.1)


def pa_muestra(t, fc, sistolica=120.0, diastolica=80.0):
    """Genera una muestra de onda de presión arterial."""
    periodo = 60.0 / fc
    tc = (t % periodo) / periodo
    amplitud = sistolica - diastolica
    pico = diastolica + amplitud * _gaussiana(tc, 1.0, 0.25, 0.08)
    notch = -amplitud * 0.08 * _gaussiana(tc, 1.0, 0.45, 0.03)
    return pico + notch + random.gauss(0, 0.5)


def resp_muestra(t, freq_resp=15.0, amplitud=1.0):
    """Genera una muestra de señal respiratoria."""
    s = amplitud * math.sin(2 * math.pi * (freq_resp / 60.0) * t)
    return s + random.gauss(0, 0.05)


# ================================================================
# Sistema de alertas
# ================================================================

def evaluar_alertas(fc, spo2, pa_sis, pa_dia, resp_rpm):
    """Evalúa los parámetros vitales y retorna alertas.

    Args:
        fc (float): frecuencia cardíaca en lpm
        spo2 (float): saturación de oxígeno en %
        pa_sis (float): presión arterial sistólica en mmHg
        pa_dia (float): presión arterial diastólica en mmHg
        resp_rpm (float): frecuencia respiratoria en rpm

    Returns:
        dict: {parametro: (nivel, mensaje)} con niveles NORMAL/PRECAUCIÓN/ALARMA
    """
    alertas = {}

    def _evaluar(nombre, valor, rmin, rmax, umbral_severo=0.15):
        margen = (rmax - rmin) * umbral_severo
        if valor < rmin - margen or valor > rmax + margen:
            return "ALARMA", f"{nombre}: {valor:.1f} ← CRÍTICO"
        elif valor < rmin or valor > rmax:
            return "PRECAUCIÓN", f"{nombre}: {valor:.1f} ← fuera de rango"
        else:
            return "NORMAL", f"{nombre}: {valor:.1f}"

    alertas["FC"]       = _evaluar("FC",     fc,       60,  100)
    alertas["SpO₂"]     = _evaluar("SpO₂",   spo2,     95,  100, 0.05)
    alertas["PA Sis"]   = _evaluar("PA Sis", pa_sis,   90,  139, 0.12)
    alertas["PA Dia"]   = _evaluar("PA Dia", pa_dia,   60,   89, 0.12)
    alertas["Resp"]     = _evaluar("Resp",   resp_rpm, 12,   20, 0.25)

    return alertas


def hay_alarma(alertas):
    """Retorna True si algún parámetro está en nivel ALARMA."""
    return any(nivel == "ALARMA" for nivel, _ in alertas.values())


def hay_precaucion(alertas):
    """Retorna True si algún parámetro está en nivel PRECAUCIÓN."""
    return any(nivel == "PRECAUCIÓN" for nivel, _ in alertas.values())


# ================================================================
# Estado del monitor
# ================================================================

class EstadoMonitor:
    """Encapsula el estado mutable del monitor virtual.

    Attributes:
        id_paciente (str): identificador del paciente
        fc (float): FC objetivo en lpm
        spo2 (float): SpO₂ objetivo en %
        pa_sis (float): PA sistólica objetivo en mmHg
        pa_dia (float): PA diastólica objetivo en mmHg
        freq_resp (float): frecuencia respiratoria en rpm
        t (float): tiempo simulado en segundos
        historial (dict): buffers de señal por canal
        stats (dict): estadísticas acumuladas
    """

    def __init__(self, id_paciente="P-001", fc=72.0, spo2=98.0,
                 pa_sis=120.0, pa_dia=80.0, freq_resp=15.0, seed=2024):
        random.seed(seed)
        self.id_paciente = id_paciente
        self.fc        = fc
        self.spo2      = spo2
        self.pa_sis    = pa_sis
        self.pa_dia    = pa_dia
        self.freq_resp = freq_resp
        self.t         = 0.0
        self.inicio    = datetime.now()

        n_buffer = VENTANA_S * FS
        self.historial = {
            "t":    [0.0] * n_buffer,
            "ecg":  [0.0] * n_buffer,
            "spo2": [0.0] * n_buffer,
            "pa":   [0.0] * n_buffer,
            "resp": [0.0] * n_buffer,
        }

        # Para cálculo de FC en tiempo real
        self._ultimo_r = -2.0
        self._fc_actual = fc
        self._alertas = {}

    def avanzar(self):
        """Avanza el estado un paso de tiempo (1/FS segundos)."""
        dt = 1.0 / FS
        self.t += dt

        periodo = 60.0 / self.fc
        tc = (self.t % periodo) / periodo

        val_ecg  = ecg_muestra(tc, ruido=0.018)
        val_spo2 = spo2_muestra(self.t, self.fc, self.spo2)
        val_pa   = pa_muestra(self.t, self.fc, self.pa_sis, self.pa_dia)
        val_resp = resp_muestra(self.t, self.freq_resp)

        # Rotar buffers (eliminar muestra más antigua)
        for key in self.historial:
            self.historial[key].pop(0)
        self.historial["t"].append(self.t)
        self.historial["ecg"].append(val_ecg)
        self.historial["spo2"].append(val_spo2)
        self.historial["pa"].append(val_pa)
        self.historial["resp"].append(val_resp)

        # Detectar pico R para FC en tiempo real
        if val_ecg > 0.6 and (self.t - self._ultimo_r) > 0.3:
            if self._ultimo_r > 0:
                rr = self.t - self._ultimo_r
                self._fc_actual = 60.0 / rr
            self._ultimo_r = self.t

        # Evaluar alertas cada segundo (cada FS pasos)
        if abs(self.t % 1.0) < dt:
            self._alertas = evaluar_alertas(
                self._fc_actual, self.spo2,
                self.pa_sis, self.pa_dia, self.freq_resp
            )

    @property
    def alertas(self):
        return self._alertas

    @property
    def fc_actual(self):
        return self._fc_actual

    def tiempo_transcurrido(self):
        return (datetime.now() - self.inicio).total_seconds()


# ================================================================
# Visualización
# ================================================================

def crear_figura(id_paciente):
    """Crea y configura la figura del monitor UCI.

    Args:
        id_paciente (str): identificador del paciente

    Returns:
        tuple: (fig, axes_dict, textos_dict)
    """
    plt.rcParams.update({
        "figure.facecolor": COLOR_FONDO,
        "axes.facecolor":   COLOR_PANEL,
        "axes.edgecolor":   "#333333",
        "text.color":       "white",
        "axes.labelcolor":  "white",
        "xtick.color":      "#555555",
        "ytick.color":      "#555555",
        "grid.color":       "#1A1A1A",
        "grid.linewidth":   0.5,
    })

    fig = plt.figure(figsize=(14, 9))
    fig.patch.set_facecolor(COLOR_FONDO)
    fig.suptitle(
        f"Monitor de Paciente Virtual — {id_paciente}",
        color="white", fontsize=14, fontweight="bold", y=0.98,
    )

    gs = gridspec.GridSpec(4, 5, figure=fig,
                           left=0.05, right=0.97,
                           top=0.93, bottom=0.05,
                           hspace=0.4, wspace=0.3)

    # Canales de señal (columnas 0-3)
    ax_ecg   = fig.add_subplot(gs[0, :4])
    ax_spo2  = fig.add_subplot(gs[1, :4])
    ax_pa    = fig.add_subplot(gs[2, :4])
    ax_resp  = fig.add_subplot(gs[3, :4])

    # Panel de valores numéricos (columna 4)
    ax_panel = fig.add_subplot(gs[:, 4])
    ax_panel.set_facecolor("#050505")
    ax_panel.set_xticks([])
    ax_panel.set_yticks([])
    for spine in ax_panel.spines.values():
        spine.set_edgecolor("#222222")

    # Configurar ejes de señal
    canales = [
        (ax_ecg,  "ECG",   "mV",  COLOR_ECG,   (-0.5, 1.5)),
        (ax_spo2, "SpO₂",  "%",   COLOR_SPO2,  (88, 102)),
        (ax_pa,   "PA",    "mmHg",COLOR_PA,    (40, 200)),
        (ax_resp, "Resp",  "u.a.",COLOR_RESP,  (-1.8, 1.8)),
    ]
    lineas = {}
    for ax, nombre, unidad, color, ylim in canales:
        ax.set_ylabel(f"{nombre}\n({unidad})", color=color,
                      fontsize=8, labelpad=2)
        ax.set_ylim(*ylim)
        ax.set_xlim(0, VENTANA_S)
        ax.grid(True, alpha=0.3)
        ax.tick_params(labelsize=7)
        (linea,) = ax.plot([], [], color=color, linewidth=1.2, animated=True)
        lineas[nombre.lower().replace("₂", "2").replace(" ", "")] = linea

    ax_ecg.set_title("", color=COLOR_ECG, fontsize=8, pad=2)
    ax_resp.set_xlabel("Tiempo (s)", color="#888888", fontsize=8)

    # Textos en el panel lateral
    y_pos = 0.95
    textos = {}
    etiquetas = [
        ("fc_label", "FC", COLOR_ECG, 0.90, 18),
        ("fc_val",   "-- lpm", COLOR_ECG, 0.78, 28),
        ("spo2_label","SpO₂", COLOR_SPO2, 0.68, 18),
        ("spo2_val", "-- %", COLOR_SPO2, 0.56, 28),
        ("pa_label", "PA", COLOR_PA, 0.46, 18),
        ("pa_val",   "--/-- mmHg", COLOR_PA, 0.34, 22),
        ("resp_label","Resp", COLOR_RESP, 0.24, 18),
        ("resp_val", "-- rpm", COLOR_RESP, 0.13, 26),
        ("alerta",   "", COLOR_ALERTA, 0.04, 11),
    ]
    for clave, texto, color, y, tam in etiquetas:
        textos[clave] = ax_panel.text(
            0.5, y, texto,
            ha="center", va="center",
            transform=ax_panel.transAxes,
            color=color, fontsize=tam, fontweight="bold",
            animated=True,
        )

    return fig, {"ecg": ax_ecg, "spo2": ax_spo2, "pa": ax_pa, "resp": ax_resp,
                 "panel": ax_panel}, lineas, textos


def iniciar_monitor_grafico(estado, duracion=None, pasos_por_frame=5):
    """Lanza el monitor gráfico con animación en tiempo real.

    Args:
        estado (EstadoMonitor): estado del monitor
        duracion (int | None): duración máxima en segundos (None = infinito)
        pasos_por_frame (int): muestras a avanzar por frame de animación
    """
    fig, axes, lineas, textos = crear_figura(estado.id_paciente)
    t_rel = [i / FS for i in range(VENTANA_S * FS)]

    def actualizar(frame):
        for _ in range(pasos_por_frame):
            estado.avanzar()
            if duracion and estado.tiempo_transcurrido() >= duracion:
                ani.event_source.stop()
                return list(lineas.values()) + list(textos.values())

        # Actualizar líneas
        lineas["ecg"].set_data(t_rel, estado.historial["ecg"])
        lineas["spo2"].set_data(t_rel, estado.historial["spo2"])
        lineas["pa"].set_data(t_rel, estado.historial["pa"])
        lineas["resp"].set_data(t_rel, estado.historial["resp"])

        # Actualizar panel numérico
        fc_v = estado.fc_actual
        textos["fc_val"].set_text(f"{fc_v:.0f}")
        textos["spo2_val"].set_text(f"{estado.spo2:.1f}")
        textos["pa_val"].set_text(f"{estado.pa_sis:.0f}/{estado.pa_dia:.0f}")
        textos["resp_val"].set_text(f"{estado.freq_resp:.0f}")

        # Color de alertas
        alertas = estado.alertas
        if alertas:
            if hay_alarma(alertas):
                textos["alerta"].set_text("⚠ ALARMA ⚠")
                textos["alerta"].set_color(COLOR_ALERTA)
            elif hay_precaucion(alertas):
                textos["alerta"].set_text("⚠ PRECAUCIÓN")
                textos["alerta"].set_color(COLOR_PRECAU)
            else:
                textos["alerta"].set_text("✓ NORMAL")
                textos["alerta"].set_color(COLOR_NORMAL)

        return list(lineas.values()) + list(textos.values())

    intervalo_ms = int(1000 * pasos_por_frame / FS)
    ani = FuncAnimation(fig, actualizar, interval=intervalo_ms,
                        blit=True, cache_frame_data=False)

    plt.tight_layout()
    plt.show()


# ================================================================
# Modo sin gráfica (consola)
# ================================================================

def ejecutar_consola(estado, duracion=30, intervalo=2.0, ruta_reporte=None):
    """Ejecuta el monitor en modo consola, imprimiendo vitales periódicamente.

    Args:
        estado (EstadoMonitor): estado del monitor
        duracion (int): duración total en segundos
        intervalo (float): segundos entre actualizaciones
        ruta_reporte (str | None): si se proporciona, guarda el log
    """
    print(f"\n{'='*56}")
    print(f"  MONITOR VIRTUAL — Paciente: {estado.id_paciente}")
    print(f"  Inicio: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*56}")

    lineas_reporte = [
        f"Monitor Virtual — Paciente: {estado.id_paciente}",
        f"Inicio: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "-" * 56,
        f"{'Tiempo':>6}  {'FC':>5}  {'SpO₂':>5}  {'PA':>9}  {'Resp':>5}  Estado",
        "-" * 56,
    ]

    t_ultimo_print = -intervalo
    pasos = int(duracion * FS)

    for paso in range(pasos):
        estado.avanzar()
        t_transcurrido = estado.tiempo_transcurrido()

        if t_transcurrido - t_ultimo_print >= intervalo:
            alertas = estado.alertas
            fc_v = estado.fc_actual

            if hay_alarma(alertas):
                estado_str = "ALARMA"
            elif hay_precaucion(alertas):
                estado_str = "PRECAUC"
            else:
                estado_str = "NORMAL"

            linea = (f"  {t_transcurrido:5.1f}s"
                     f"  {fc_v:5.1f}"
                     f"  {estado.spo2:5.1f}"
                     f"  {estado.pa_sis:4.0f}/{estado.pa_dia:<4.0f}"
                     f"  {estado.freq_resp:5.1f}"
                     f"  {estado_str}")
            print(linea)
            lineas_reporte.append(linea)
            t_ultimo_print = t_transcurrido

        # Respetar tiempo real aproximado
        time.sleep(1.0 / FS * 0.1)  # acelerado 10× para demo

    print(f"{'='*56}")
    print(f"  Sesión finalizada. Duración: {duracion}s")

    if ruta_reporte:
        os.makedirs(os.path.dirname(ruta_reporte) if os.path.dirname(ruta_reporte) else ".", exist_ok=True)
        with open(ruta_reporte, "w", encoding="utf-8") as f:
            f.write("\n".join(lineas_reporte))
        print(f"  Reporte guardado: {ruta_reporte}")
    print(f"{'='*56}\n")


# ================================================================
# CLI
# ================================================================

def construir_parser():
    """Construye el parser CLI del monitor virtual."""
    parser = argparse.ArgumentParser(
        description="Monitor de Paciente Virtual — Módulo 19",
        epilog=(
            "Ejemplos:\n"
            "  python monitor_virtual.py\n"
            "  python monitor_virtual.py --id UCI-03 --fc 52 --spo2 96\n"
            "  python monitor_virtual.py --taquicardia\n"
            "  python monitor_virtual.py --sin-grafica --duracion 30 --reporte sesion.txt"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Identidad del paciente
    parser.add_argument("--id", default="P-001", help="ID del paciente (default: P-001)")

    # Parámetros vitales
    vit = parser.add_argument_group("Parámetros vitales basales")
    vit.add_argument("--fc",     type=float, default=72.0,
                     help="Frecuencia cardíaca basal [lpm] (default: 72)")
    vit.add_argument("--spo2",   type=float, default=98.0,
                     help="SpO₂ [%%] (default: 98)")
    vit.add_argument("--pa-sis", type=float, default=120.0,
                     help="PA sistólica [mmHg] (default: 120)")
    vit.add_argument("--pa-dia", type=float, default=80.0,
                     help="PA diastólica [mmHg] (default: 80)")
    vit.add_argument("--resp",   type=float, default=15.0,
                     help="Frec. respiratoria [rpm] (default: 15)")

    # Presets de condición clínica
    pre = parser.add_argument_group("Presets de condición clínica")
    pre_grp = pre.add_mutually_exclusive_group()
    pre_grp.add_argument("--taquicardia",  action="store_true",
                         help="Preset: taquicardia sinusal (FC=130)")
    pre_grp.add_argument("--bradicardia",  action="store_true",
                         help="Preset: bradicardia (FC=45)")
    pre_grp.add_argument("--hipoxia",      action="store_true",
                         help="Preset: hipoxia (SpO₂=88, FC=110)")
    pre_grp.add_argument("--hipertension", action="store_true",
                         help="Preset: crisis hipertensiva (PA 180/115)")
    pre_grp.add_argument("--shock",        action="store_true",
                         help="Preset: shock (FC=125, PA 75/45, SpO₂=90)")

    # Opciones de ejecución
    eje = parser.add_argument_group("Opciones de ejecución")
    eje.add_argument("--duracion",    type=int, default=None,
                     help="Duración máxima en segundos (default: sin límite)")
    eje.add_argument("--sin-grafica", action="store_true",
                     help="Ejecutar en modo consola (sin ventana gráfica)")
    eje.add_argument("--reporte",     metavar="ARCHIVO",
                     help="Guardar log de la sesión en este archivo")
    eje.add_argument("--seed",        type=int, default=2024,
                     help="Semilla aleatoria (default: 2024)")

    return parser


def aplicar_preset(args):
    """Aplica un preset clínico a los argumentos parseados.

    Args:
        args: namespace de argparse con los argumentos
    """
    if args.taquicardia:
        args.fc, args.spo2 = 130.0, 97.0
        print("Preset: TAQUICARDIA SINUSAL (FC=130 lpm)")
    elif args.bradicardia:
        args.fc = 45.0
        print("Preset: BRADICARDIA (FC=45 lpm)")
    elif args.hipoxia:
        args.fc, args.spo2 = 110.0, 88.0
        print("Preset: HIPOXIA (SpO₂=88%, FC=110 lpm)")
    elif args.hipertension:
        args.pa_sis, args.pa_dia = 180.0, 115.0
        print("Preset: CRISIS HIPERTENSIVA (PA 180/115 mmHg)")
    elif args.shock:
        args.fc, args.pa_sis, args.pa_dia, args.spo2 = 125.0, 75.0, 45.0, 90.0
        print("Preset: SHOCK DISTRIBUTIVO (FC=125, PA=75/45, SpO₂=90%)")


def main():
    """Punto de entrada del monitor virtual."""
    parser = construir_parser()
    args = parser.parse_args()

    aplicar_preset(args)

    estado = EstadoMonitor(
        id_paciente=args.id,
        fc=args.fc,
        spo2=args.spo2,
        pa_sis=args.pa_sis,
        pa_dia=args.pa_dia,
        freq_resp=args.resp,
        seed=args.seed,
    )

    print(f"\nIniciando monitor — Paciente: {args.id}")
    print(f"  FC basal:  {args.fc:.0f} lpm")
    print(f"  SpO₂:      {args.spo2:.1f} %")
    print(f"  PA:        {args.pa_sis:.0f}/{args.pa_dia:.0f} mmHg")
    print(f"  Resp:      {args.resp:.0f} rpm")

    if args.sin_grafica or not MATPLOTLIB_DISPONIBLE:
        if not MATPLOTLIB_DISPONIBLE:
            print("matplotlib no disponible — modo consola activado automáticamente")
        duracion = args.duracion or 30
        ejecutar_consola(estado, duracion=duracion,
                         intervalo=2.0, ruta_reporte=args.reporte)
    else:
        duracion = args.duracion
        print("\nAbriendo ventana del monitor... (Cierra la ventana para terminar)\n")
        iniciar_monitor_grafico(estado, duracion=duracion)


if __name__ == "__main__":
    main()
