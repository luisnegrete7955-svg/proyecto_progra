# Módulo 19: Programación para Ingeniería Biomédica

## 🎯 Objetivos de Aprendizaje
- Generar y visualizar señales biomédicas sintéticas (ECG, EEG, EMG, presión arterial)
- Aplicar técnicas básicas de procesamiento de señales (filtrado, FFT, detección de picos)
- Crear dashboards clínicos con múltiples canales y alertas
- Analizar estadísticamente datos de signos vitales de pacientes
- Procesar imágenes médicas como matrices numéricas
- Construir herramientas de línea de comandos (CLI) para procesamiento médico

## 📚 Orden Recomendado

1. **00_señales_biomedicas.ipynb** – Fundamentos y generación de señales
2. **01_procesamiento_señales.ipynb** – Filtrado, ruido y FFT
3. **02_visualizacion_clinica.ipynb** – Dashboards y monitores multi-canal
4. **03_analisis_estadistico.ipynb** – Estadística de signos vitales y HRV
5. **04_imagenes_medicas.ipynb** – Procesamiento de imágenes como matrices
6. **05_cli_herramientas_medicas.ipynb** – CLI para análisis médico automatizado
7. **06_proyecto_final.ipynb** – Proyecto integrador

## 💡 Conceptos Clave

### Señales Biomédicas
- **ECG (Electrocardiograma):** actividad eléctrica del corazón — ondas P, Q, R, S, T
- **EEG (Electroencefalograma):** actividad cerebral — bandas delta, theta, alfa, beta
- **EMG (Electromiograma):** actividad muscular — amplitud y frecuencia de disparos
- **SpO₂:** saturación de oxígeno — señal PPG (fotopletismografía)

### Procesamiento de Señales
- Frecuencia de muestreo (`fs`): muestras por segundo [Hz]
- Teorema de Nyquist: `fs ≥ 2 × f_max`
- Filtro promedio móvil (media móvil): reduce ruido de alta frecuencia
- Transformada de Fourier (FFT): descompone señal en sus frecuencias

### Análisis Clínico
- Valores de referencia (rangos normales)
- Detección de anomalías por umbrales
- Variabilidad de frecuencia cardíaca (HRV)
- Índice de perfusión

## 📁 Datos del Módulo

```
datos/
├── señales_ecg_sintetico.csv   # ECG de 10 segundos, 500 Hz, generado sintéticamente
└── vitales_paciente.csv        # 24 horas de signos vitales (FC, PA, SpO₂, Temp)
```

## 🛠️ Dependencias

| Biblioteca | Propósito | Instalación |
|-----------|-----------|-------------|
| `math` | Funciones matemáticas | Estándar — sin instalación |
| `random` | Generación de ruido | Estándar — sin instalación |
| `csv` | Lectura/escritura de datos | Estándar — sin instalación |
| `argparse` | CLI tools | Estándar — sin instalación |
| `matplotlib` | Visualización y gráficas | `pip install matplotlib` |
| `numpy` | Operaciones numéricas rápidas | `pip install numpy` |

```bash
# Instalar dependencias externas
pip install matplotlib numpy
```

## 📝 Sesiones Sugeridas

- **Sesión 1:** Señales biomédicas — fundamentos y generación (notebook 0)
- **Sesión 2:** Procesamiento — filtrado y análisis frecuencial (notebook 1)
- **Sesión 3:** Visualización clínica multi-canal (notebook 2)
- **Sesión 4:** Estadística de signos vitales (notebook 3)
- **Sesión 5:** Imágenes médicas como matrices (notebook 4)
- **Sesión 6:** CLI para automatización médica (notebook 5)
- **Sesión 7-8:** Proyecto final — presentaciones

## ✅ Al completar este módulo podrás:
- Modelar matemáticamente señales fisiológicas reales
- Implementar filtros digitales básicos desde cero
- Construir un dashboard de monitorización de pacientes
- Calcular métricas clínicas como HRV y SpO₂
- Procesar imágenes médicas sin bibliotecas especializadas
- Crear herramientas CLI para análisis médico automatizado

## ➡️ Prerrequisitos
**Módulos 1–13** (especialmente funciones M11-12 y listas M7)
Recomendado: **Módulo 15** (análisis de texto) y **Módulo 16** (imágenes)

---
*Universidad de Guadalajara | Dr. Pierre Delice*
