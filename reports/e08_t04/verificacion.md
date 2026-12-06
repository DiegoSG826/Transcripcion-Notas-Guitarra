# E08-T04 · Verificación de la transcripción local

Las verificaciones del 3, 4 y 6 de diciembre de 2026 usaron el checkpoint de E06 `mejor_crnn.keras` (SHA-256 `6e7f13c0362977123f3f25e4b7fd029ad7b97a11efbc85658387c6921757922f`) y las configuraciones de [inferencia](../../configs/inferencia_e08.json) y [suavizado](../../configs/suavizado_e08.json). Los dos WAV se procesaron directamente sin pasar anotaciones JAMS.

## Reproducir la demostración

El WAV externo es [arpeggio, de bender25](https://freesound.org/people/bender25/sounds/692041/), bajo CC0. La muestra de GuitarSet corresponde a la partición de validación. Si usas los mismos nombres y ubicaciones, ejecuta los siguientes comandos desde la raíz del repositorio.

```powershell
.\.venv\Scripts\python.exe scripts/transcribir_wav.py data/external/692041_15041642-lq.wav --salida outputs/e08_t04/cli_freesound
.\.venv\Scripts\python.exe scripts/transcribir_wav.py data/raw/guitarset/audio_mono-mic/02_BN1-129-Eb_solo_mic.wav --salida outputs/e08_t04/cli_guitarset
```

Abre la demo según el [manual](../../docs/manual_e08.md), carga cada WAV y descarga los tres formatos. Puedes comparar las huellas SHA-256 de la tablatura, el CSV y el JSON de la CLI y del navegador con `Get-FileHash`. Los nombres que propone el navegador usan el nombre base del WAV.

## Salida de la CLI

```text
WAV: data\external\692041_15041642-lq.wav
Eventos detectados: 23
Tablatura y eventos guardados en outputs\e08_t04\cli_freesound

WAV: data\raw\guitarset\audio_mono-mic\02_BN1-129-Eb_solo_mic.wav
Eventos detectados: 57
Tablatura y eventos guardados en outputs\e08_t04\cli_guitarset
```

## Resultado en el navegador

Se usó Microsoft Edge para cargar cada archivo por el formulario y pulsar los tres botones de descarga. Las dos transcripciones reales coincidieron byte a byte con la CLI en TXT, CSV y JSON. También coincidieron con los resultados obtenidos previamente mediante los tres comandos de E08-T01 a T03.

| Entrada | Duración aproximada | Eventos detectados | Comprobación |
|---|---:|---:|---|
| Freesound | 3,258 s | 23 | Web y CLI idénticas, incluido el bloque final incompleto |
| GuitarSet | 22,324 s | 57 | Web y CLI idénticas, incluido el bloque final incompleto |
| Silencio, 5513 muestras a 22 050 Hz | 0,250 s | 0 | Tablatura de seis cuerdas en silencio y exportaciones sin eventos |
| Tono sintético, 7056 muestras a 22 050 Hz | 0,320 s | 0 | Procesamiento y descarga correctos con audio más corto que un bloque |

Los eventos descargados conservaron los límites del WAV. El cliente de pruebas de Flask también procesó un WAV silencioso de una sola muestra y devolvió seis líneas en silencio.

![Captura del 3 de diciembre de la demo local con el WAV de Freesound](demo_web_freesound.png)

Las 87 pruebas de `python -m unittest discover -s tests` pasaron. La CLI rechazó una segunda ejecución con la misma carpeta de salida y conservó los tres archivos originales.

## Pentagrama sincronizado

La vista situada debajo de la tablatura usa las alturas MIDI y los tiempos del JSON de la misma ejecución. La captura muestra ambos cursores durante una pausa a 1,31 s del WAV de Freesound.

![Pentagrama y tablatura sincronizados con el WAV de Freesound](demo_web_pentagrama.png)

| Entrada | Verificación en Edge |
|---|---|
| Freesound | 23 eventos. Ambas marcas se mueven al reproducir o buscar y se conservan al pausar. En móvil, el pentagrama se desplaza y mantiene la clave visible. TXT, CSV y JSON coinciden con la CLI. |
| GuitarSet | 57 eventos. Ambos paneles se desplazan y los cursores llegan al final del WAV. |
| Silencio | El pentagrama se muestra sin cabezas de nota. |

Las 87 pruebas del repositorio también pasaron con esta ampliación.

## Diseño Estudio y seguimiento continuo

El 4 de diciembre se repitió el recorrido en Edge con la revisión `0007e7a`. En ambos WAV, la solicitud de transcripción respondió con HTTP 200 y las descargas TXT, CSV y JSON coincidieron byte a byte con las salidas de la CLI.

- **Freesound en escritorio (1440 px).** La vista mostró 23 eventos. Se comprobaron el reproductor con forma de onda y los dos cursores pausados en 1,31 s. La tablatura usa columnas de duración variable y el pentagrama una escala en segundos, así que el mismo instante puede quedar en posiciones horizontales distintas.
- **GuitarSet en vista móvil (390 px).** La vista mostró 57 eventos. Durante la reproducción, se registró la posición de ambos paneles en 45 cuadros de animación consecutivos y ambos avanzaron a medida que sonaba el WAV. Se pausó y se buscó el segundo 12 para comprobar la posición de los cursores con ambos paneles desplazados.

La suite de `python -m unittest discover -s tests` aprobó las 87 pruebas en el entorno virtual del repositorio.

## Velocidad de reproducción

El 6 de diciembre se verificó el selector en Edge con la revisión `45d6ef7`. En GuitarSet, ambos cursores siguieron la posición del reproductor al alternar entre 1×, 0,75× y 0,5× durante la escucha. Al pausar y buscar el segundo 12 a 0,5×, ambas vistas se actualizaron a ese instante. El JSON descargado conservó los tiempos generados por la transcripción.

![Diseño Estudio en escritorio con el WAV de Freesound pausado en 1,31 s y el selector en 0,75×](demo_web_estudio.png)

![Diseño Estudio a 390 px con GuitarSet en el segundo 12 y el selector en 0,5×](demo_web_estudio_movil.png)
