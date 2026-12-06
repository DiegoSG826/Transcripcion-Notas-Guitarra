# Sistema inteligente para la transcripción de audio de guitarra

**Instituto Politécnico Nacional · Escuela Superior de Cómputo (ESCOM)**  
**Unidad de aprendizaje:** Redes Neuronales y Aprendizaje Profundo · **Grupo:** 6BV1

**Título:** Sistema inteligente para la transcripción de audio de guitarra mediante redes neuronales convolucionales y recurrentes.

## Integrantes

- Alba Olarra Luis Angel.
- Del Castillo Aguirre Nancy Ashanti.
- García Mendoza Diego.
- Guerra Ruiz Gabriel.

## Descripción

El sistema procesa grabaciones WAV de guitarra y estima el traste activo por cuerda a lo largo del audio. Usa una representación CQT y una red convolucional recurrente (CRNN) entrenada con GuitarSet. El código separa las entidades de dominio, el procesamiento de audio, el modelo y las interfaces de usuario.

El sistema procesa WAV de guitarra y produce tablatura ASCII y eventos exportables a CSV/JSON. La demo web local muestra la tablatura y un pentagrama sincronizados con la reproducción del audio.

## Ejecutar la demo web local

Abre PowerShell en la raíz del repositorio. Si es tu primera vez ejecutando el proyecto, crea el entorno virtual con Python 3.12 e instala las dependencias.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Inicia el servidor Flask desde la misma carpeta.

```powershell
.\.venv\Scripts\python.exe -m flask --app src/transcripcion_guitarra/web_app.py run --host 127.0.0.1 --port 5000
```

1. Deja abierta la terminal y entra en [http://127.0.0.1:5000/](http://127.0.0.1:5000/).
2. Pulsa **Seleccionar WAV**, elige una grabación de guitarra en mono o estéreo y pulsa **Transcribir**. La demo usa el [modelo CRNN incluido en el repositorio](reports/e06_entrenamiento/mejor_crnn.keras).
3. Pulsa **Reproducir** para seguir el audio con el cursor ámbar. El selector **1×**, junto al botón, permite bajar la velocidad a **0,75×** o **0,5×**. La tablatura y el pentagrama siguen la posición del audio a la velocidad elegida. Puedes revisar los eventos detectados y descargar la tablatura en TXT o los eventos en CSV y JSON.
4. Pulsa `Ctrl+C` en la terminal para detener el servidor.

Para obtener los mismos archivos desde la terminal, reemplaza `ruta/al/audio.wav` con la ruta a tu grabación.

```powershell
.\.venv\Scripts\python.exe scripts/transcribir_wav.py ruta/al/audio.wav --salida outputs/mi_transcripcion
```

Consulta el [manual de E08](docs/manual_e08.md) para interpretar las salidas y repetir la demostración con los WAV de verificación.

## Fuente de planificación

El archivo Planner es la referencia principal del calendario, las tareas, responsables, revisores, dependencias, entregables y criterios de aceptación. El proyecto se organiza en ocho etapas durante el periodo del **26 de octubre al 28 de noviembre de 2026**, que contiene cinco semanas laborables.

El detalle de etapas y criterios está en [`docs/planificacion.md`](docs/planificacion.md). Se conserva ese nombre de archivo para no romper referencias existentes; su contenido corresponde al calendario vigente del Planner.

El flujo técnico y los contratos de entrada/salida entre E02 y E08 están definidos en [`docs/contratos_modulos.md`](docs/contratos_modulos.md). El documento fija la codificación de etiquetas, el orden de cuerdas y la convención temporal antes de implementar los módulos consumidores.

El bloque inicial del reporte, con planteamiento, objetivos, justificación, alcance y metodología prevista, está en [`docs/reporte_inicial_e01.md`](docs/reporte_inicial_e01.md). Los conceptos y el glosario de apoyo están en [`docs/fundamentos_musicales_01.md`](docs/fundamentos_musicales_01.md).

La distribución de clases, responsabilidades y dependencias está definida en [`docs/arquitectura_poo.md`](docs/arquitectura_poo.md). Las entidades compartidas residen en [`src/transcripcion_guitarra`](src/transcripcion_guitarra).

### Responsables por etapa

| Etapa | Nombre | Responsable |
|---|---|---|
| E01 | Planeación, fundamentos y entorno | García Mendoza Diego |
| E02 | Datos, anotaciones y particiones | Del Castillo Aguirre Nancy Ashanti |
| E03 | Preprocesamiento de audio | Del Castillo Aguirre Nancy Ashanti |
| E04 | Extracción CQT y alineación temporal | Alba Olarra Luis Angel |
| E05 | Modelo CNN de referencia y CRNN | Alba Olarra Luis Angel |
| E06 | Entrenamiento y aumento de datos | Guerra Ruiz Gabriel |
| E07 | Evaluación y análisis de errores | Guerra Ruiz Gabriel |
| E08 | Inferencia, suavizado y tablatura | García Mendoza Diego |

Cada integrante es responsable de dos etapas. Los revisores y las fechas por tarea se consultan en el Planner.

## Estado actual

El tratamiento de incidencias de E02 usa la política de [enmascaramiento por cuerda](docs/politica_etiquetas_e02.md), configurada en [`configs/etiquetas.json`](configs/etiquetas.json). Se conservan 360 pistas y 62 476 eventos; los 74 intervalos MIDI ambiguos de 55 pistas se excluyen de la supervisión solo en su cuerda. Las 3311 advertencias mantienen su etiqueta y las particiones siguen en 240/60/60. Los datos originales y los informes históricos se conservan.

[`CatalogoEtiquetas`](src/transcripcion_guitarra/label_policy.py) comprueba la cobertura de las incidencias y selecciona los eventos completos. La alineación y los lotes transportan máscaras temporales y por cuerda. El [entrenador de la CRNN](src/transcripcion_guitarra/train.py) y la [evaluación de prueba](scripts/evaluar_crnn_test.py) excluyen esas posiciones al calcular pérdidas y métricas.

Para reproducir la verificación de las 360 pistas sobre tiempos del manifiesto:

```powershell
.\.venv\Scripts\python.exe scripts/preparar_mascaras_etiquetas.py
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

La evidencia está en [`reports/e02_mascaras/e02_mascaras_verificacion.json`](reports/e02_mascaras/e02_mascaras_verificacion.json) y la lista de casos en [`reports/e02_mascaras/e02_intervalos_enmascarados.csv`](reports/e02_mascaras/e02_intervalos_enmascarados.csv). Esto comprueba el tratamiento de etiquetas; no certifica la corrección musical ni equivale a un modelo entrenado.

La auditoría preliminar ejecutada en el entorno virtual de Windows con Python 3.12.4 encontró 360 WAV, 360 archivos JAMS y 360 pares únicos. La salida fue `sin_incidencias_preliminares`. El informe generado por esa ejecución es:

```text
reports/auditoria_datos_20261026T055130_817529Z.json
```

También se verificó la instalación de `requirements.txt`, `pip check` no detectó requisitos incumplidos y las nueve bibliotecas principales pudieron importarse correctamente. El detalle de estas pruebas está en [`docs/validacion_paquete.md`](docs/validacion_paquete.md).

El [historial de E06](reports/e06_entrenamiento/historial_e06.json) registra 15 épocas y selecciona el checkpoint de la época 12 por menor pérdida en validación. En las 60 pistas de prueba, E07 obtuvo 73,59 % de exactitud micro y 36,74 % de macro-F1 medio por cuerda para clases activas. El [informe de E07](docs/evaluacion_e07.md) documenta el protocolo, el entorno y los errores observados.

E08 implementa la inferencia por bloques, la extracción de eventos, la tablatura y la demo web local. La [verificación de E08-T04](reports/e08_t04/verificacion.md) registra la igualdad de las exportaciones web y CLI para dos WAV reales y la comprobación del seguimiento durante la reproducción. El cierre académico se rige por los criterios del Planner y la revisión asignada.

El reporte LaTeX vigente está en `docs/reporte_proyecto/main.tex`. Para recompilarlo con Tectonic, ejecuta `tectonic main.tex` desde `docs/reporte_proyecto/`. La copia local del PDF se guarda en `output/pdf/reporte_proyecto_redes_neuronales_actualizado.pdf` y el paquete con fuentes y figuras en `output/ReporteProyecto_RedesNeuronales_actualizado.zip`. El borrador de `docs/reporte_latex/` y el entregable inicial de E01 documentan el planteamiento del proyecto.

## 1. Requisitos

- Windows 10/11.
- Python 3.12.x; se recomienda 3.12.4 para reproducir el entorno inicial.
- Git.
- Conexión estable a Internet.
- Espacio libre para descargar y extraer GuitarSet y guardar datos derivados.

En Windows puede haber varias instalaciones de Python. En el equipo de referencia, `python --version` mostró Python 3.13.9 y `py -3.12 --version` mostró Python 3.12.4. Usa `py -3.12` para seleccionar explícitamente la versión prevista.

```bat
py -0p
py -3.12 --version
git --version
```

## 2. Crear y activar el entorno virtual

### CMD

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python --version
python -c "import sys; print(sys.executable)"
```

La ruta del intérprete debe apuntar a `.venv\Scripts\python.exe`.

### PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -c "import sys; print(sys.executable)"
```

No ejecutes `Activate.ps1` desde CMD. En CMD usa `activate.bat`. Si no quieres activar el entorno, invoca directamente `.venv\Scripts\python.exe`.

## 3. Instalar las dependencias

Con el entorno virtual activado:

```bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

`requirements.txt` instala las bibliotecas Python; no descarga GuitarSet. Las dependencias deben probarse con Python 3.12 y mantenerse actualizadas conforme se implementen los módulos.

### Comprobaciones del entorno

Con el entorno virtual activo, ejecuta:

```bat
.venv\\Scripts\\python.exe --version
.venv\\Scripts\\python.exe -m pip check
.venv\\Scripts\\python.exe -c "import numpy, scipy, pandas, matplotlib, sklearn, librosa, soundfile, jams, tensorflow; print('Importaciones correctas')"
```

La ejecución documentada en `docs/validacion_paquete.md` obtuvo Python 3.12.4, `No broken requirements found.` y `Importaciones correctas`.

## 4. Descargar y organizar GuitarSet

Fuentes oficiales:

- Anotaciones: [annotation.zip](https://zenodo.org/records/3371780/files/annotation.zip?download=1)
- Audio mono de micrófono: [audio_mono-mic.zip](https://zenodo.org/records/3371780/files/audio_mono-mic.zip?download=1)
- Registro del conjunto de datos: [Zenodo — GuitarSet](https://doi.org/10.5281/zenodo.3371780)

Ejecuta el script de preparación desde la raíz del repositorio.

```bat
python scripts\preparar_datos.py
```

El script descarga los ZIP, verifica sus sumas MD5 y extrae sus contenidos. Si prefieres preparar el conjunto manualmente, coloca los archivos en estas rutas.

```text
data/
├── downloads/
│   ├── annotation.zip
│   └── audio_mono-mic.zip
└── raw/
    └── guitarset/
        ├── annotation/
        │   └── *.jams
        └── audio_mono-mic/
            └── *.wav
```

Conserva los nombres originales y evita mantener varias copias de una misma extracción.

## 5. Auditar los datos

```bat
python scripts\auditar_datos.py
```

O, sin activar el entorno:

```bat
.venv\Scripts\python.exe scripts\auditar_datos.py
```

Resultado de referencia obtenido con Python 3.12.4:

```text
Estado: sin_incidencias_preliminares
WAV: 360 | JAMS: 360 | Pares únicos: 360
Python: 3.12.4
```

El auditor comprueba inventario, pares por nombre, archivos faltantes o duplicados, cabeceras WAV y lectura estructural de JAMS. El estado preliminar no certifica la corrección musical ni la alineación temporal.

## 6. Estructura del repositorio

```text
Transcripcion-Notas-Guitarra/
├── configs/                  # Configuraciones de experimentos
├── data/
│   ├── downloads/            # ZIP descargados localmente
│   ├── processed/            # Datos derivados
│   └── raw/guitarset/
│       ├── annotation/       # Anotaciones JAMS
│       └── audio_mono-mic/   # Audio WAV
├── docs/
│   ├── planificacion.md       # Calendario vigente de cinco semanas
│   ├── validacion_paquete.md  # Evidencias de validación del entorno
│   └── ...
├── models/                   # Destino local de nuevos checkpoints
├── notebooks/                # Exploración y alternativa Colab
├── outputs/                  # Notas y tablaturas
├── reports/                  # Auditorías, métricas, checkpoint de E06 y figuras
├── scripts/
│   ├── auditar_datos.py
│   └── preparar_datos.py
├── splits/                   # Particiones reproducibles
├── src/
│   └── transcripcion_guitarra/ # Entidades y servicios orientados a objetos
├── .gitignore
├── README.md
└── requirements.txt
```

Las carpetas destinadas a datos descargados, resultados locales y nuevos modelos se crean conforme se ejecutan los comandos.

## 7. Flujo de trabajo

El orden de implementación sigue las dependencias del Planner:

1. E01: alcance, repositorio, entorno, contratos y arquitectura POO.
2. E02: pares WAV/JAMS, etiquetas y particiones sin fuga de datos.
3. E03: preprocesamiento y trazabilidad temporal.
4. E04: CQT y alineación de etiquetas.
5. E05: CNN de referencia, CRNN y pruebas de dimensiones.
6. E06: entrenamiento, experimentos y selección de checkpoint por validación.
7. E07: métricas, matrices de confusión y análisis de errores.
8. E08: inferencia sobre WAV externo, suavizado, eventos, tablatura ASCII y demo web local.

El protocolo E07, la configuración congelada y el comando para evaluar test están documentados en [docs/evaluacion_e07.md](docs/evaluacion_e07.md). La evaluación de test requiere los WAV locales de GuitarSet; no se deben confundir las métricas de validación con las de prueba.

Las etapas pueden solaparse en fechas, pero el solapamiento no elimina las dependencias ni los criterios de aceptación. No se debe usar el conjunto de prueba para ajustar parámetros.

### E08-T01 · Probar la inferencia por bloques

Desde la raíz del repositorio, con el checkpoint de E06 y las dependencias instaladas, ejecuta:

```powershell
.\.venv\Scripts\python.exe scripts/probar_inferencia.py "C:\ruta\grabacion.wav"
```

Un WAV de unos 3,5 segundos permite comprobar el solapamiento y el relleno final en la misma ejecución. El comando informa duración, forma `[T,6,21]`, número de bloques y centros válidos en segundos del WAV original. `--salida outputs/prediccion.npz` permite guardar tiempos, probabilidades, estados crudos y configuración en un NPZ nuevo.

El comando usa [`configs/inferencia_e08.json`](configs/inferencia_e08.json), basada en los parámetros de audio y CQT del script de E06, y `reports/e06_entrenamiento/mejor_crnn.keras`. Puedes indicar otros archivos con `--config` y `--checkpoint`. En el solapamiento, el servicio interpola las probabilidades de centros válidos sobre la rejilla común y promedia los aportes de cada bloque. El relleno queda fuera de la salida. Esta prueba entrega predicciones crudas para E08-T02.

### E08-T02 · Suavizar y extraer eventos

El comando aplica la configuración elegida a las probabilidades guardadas en un NPZ de E08-T01.

```powershell
.\.venv\Scripts\python.exe scripts/probar_eventos.py outputs/prediccion.npz --salida outputs/eventos.json
```

El filtro promedia las probabilidades en el tiempo dentro de cada tramo válido y elige la clase más probable de cada cuerda. Los frames consecutivos con la misma clase activa se agrupan. Cada evento empieza en el centro de su primer frame y termina en el siguiente cambio de clase, el primer frame excluido o el final del WAV. La clase 0 representa silencio y la clase 1 genera un evento de traste 0. Dos ataques seguidos en la misma cuerda y traste forman un solo evento si los estados no cambian entre ellos.

La ventana se eligió con el F1 micro por frame de las clases activas en las 60 pistas de `validation`. La métrica cuenta las falsas activaciones durante silencio y excluye las posiciones enmascaradas por E02. Una ventana de un frame es la referencia sin suavizado. Para reproducir la selección y consultar los resultados, ejecuta el script de validación y revisa el [reporte](reports/e08_t02/validacion_suavizado.json).

```powershell
.\.venv\Scripts\python.exe scripts/validar_suavizado.py --salida outputs/validacion_suavizado.json
```

La ventana de un frame obtuvo el mejor F1 y quedó fijada en [`configs/suavizado_e08.json`](configs/suavizado_e08.json). En el JSON de eventos, `string_index` va de 0 (sexta cuerda) a 5 (primera cuerda).

### E08-T03 · Generar tablatura y exportar

El comando consume los eventos de E08-T02 y guarda `tablatura.txt`, `eventos.csv` y `eventos.json` en una carpeta nueva.

```powershell
.\.venv\Scripts\python.exe scripts/generar_tablatura.py outputs/eventos.json --salida outputs/e08_t03/resultado
```

Las seis líneas se imprimen de aguda a grave (`e`, `B`, `G`, `D`, `A`, `E`). El número marca el traste al inicio de una nota, incluido `0` para una cuerda al aire. `~~` indica que la nota sigue sonando y `--` marca una cuerda sin nota activa. Hay una columna por intervalo entre cambios de notas, de modo que se alinean los ataques simultáneos. Las columnas pueden representar intervalos de distinta duración. Los tiempos exactos en segundos del WAV y la nota MIDI se conservan en CSV y JSON.

### E08-T04 · Probar la transcripción integrada

Ejecuta la [demo web local](#ejecutar-la-demo-web-local) y sigue la [comprobación con Freesound y GuitarSet](reports/e08_t04/verificacion.md) para comparar las descargas con las de `scripts/transcribir_wav.py`. Ambas interfaces usan el mismo servicio de inferencia y exportador. La demo usa el estilo Estudio e incluye un reproductor con forma de onda, una tablatura y un pentagrama temporal sincronizados con el WAV.

## 8. Git y archivos que no deben subirse

No se recomienda versionar el entorno virtual, ZIP, audio original, datos procesados voluminosos ni checkpoints grandes. Comprueba que `.gitignore` excluya al menos:

```gitignore
.venv/
data/downloads/
data/raw/guitarset/
data/processed/
models/
```

Revisa los informes JSON antes de publicarlos, porque pueden contener rutas locales. Los scripts, `requirements.txt`, los archivos Markdown y las capturas de verificación se versionan junto al código. Las carpetas LaTeX y los archivos de entrega de `output/` se manejan localmente según `.gitignore`.

## 9. Criterio para declarar una etapa terminada

No marques una etapa como completada hasta que:
1. Exista el entregable indicado en el Planner.
2. Se haya comprobado el criterio de aceptación.
3. La evidencia esté disponible y los resultados sean reproducibles.
4. El revisor asignado haya aceptado el entregable.

## 10. Fuentes

- Xi, Q., Bittner, R. M., Pauwels, J., Ye, X., & Bello, J. P. (2018). *GuitarSet: A dataset for guitar transcription*. Proceedings of the 19th International Society for Music Information Retrieval Conference, 453–460. https://archives.ismir.net/ismir2018/paper/000188.pdf
- TensorFlow. (s. f.). *Install TensorFlow with pip*. https://www.tensorflow.org/install/pip
