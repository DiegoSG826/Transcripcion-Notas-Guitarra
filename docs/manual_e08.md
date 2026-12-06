# Manual de transcripción de guitarra

La aplicación recibe un WAV de guitarra y estima los trastes activos de sus seis cuerdas. La demo web y el comando de terminal invocan `ServicioInferencia.transcribir` y exportan el resultado con `ExportadorResultados`.

## Preparación

Usa Python 3.12 y sigue la [preparación de la demo local](../README.md#ejecutar-la-demo-web-local) para crear el entorno virtual e instalar las dependencias. Ejecuta los comandos de esta guía desde la raíz del repositorio. El sistema lee estos archivos de forma predeterminada:

- [Configuración de audio y CQT](../configs/inferencia_e08.json).
- [Configuración de suavizado](../configs/suavizado_e08.json), con la ventana de un frame elegida en validación.
- [Checkpoint CRNN de E06](../reports/e06_entrenamiento/mejor_crnn.keras).

Prepara una grabación WAV completa de guitarra en afinación estándar. Puedes cargarla en mono o estéreo. Para la inferencia, el servicio promedia los dos canales de un WAV estéreo, remuestrea la señal a 22 050 Hz y forma bloques solapados de dos segundos. El reproductor del navegador usa el WAV original.

## Demostración en el navegador

Inicia el servidor Flask y deja abierta la terminal mientras usas la demo.

```powershell
.\.venv\Scripts\python.exe -m flask --app src/transcripcion_guitarra/web_app.py run --host 127.0.0.1 --port 5000
```

1. Abre [la demo local](http://127.0.0.1:5000/) y pulsa **Seleccionar WAV**. La página acepta un archivo por carga y limita la solicitud a 64 MiB.
2. Usa el botón circular de la franja de audio para reproducir o pausar. El selector **1×** permite elegir la velocidad original, **0,75×** o **0,5×**, incluso durante la reproducción. La forma de onda representa la amplitud del WAV y puedes pulsar o arrastrar el control ámbar para ir a otro punto. El icono de altavoz abre el control de volumen.
3. Pulsa **Transcribir** y revisa la tablatura, el pentagrama que aparece debajo y la tabla de eventos. La primera transcripción incluye la lectura del modelo.
4. Pulsa **Reproducir**. Una línea ámbar sigue la posición del audio en ambas vistas. Cuando llega aproximadamente al 60 % del ancho de un panel desplazable, ese panel avanza al ritmo del cursor hasta su límite. Las notas activas se resaltan en el pentagrama. Al pausar, ambas líneas se detienen. Si adelantas o retrocedes, ambas se mueven al punto elegido.
5. Junto a la tabla de eventos, pulsa **TXT**, **CSV** o **JSON** para descargar los archivos de la transcripción que estás viendo. Los tiempos de los eventos corresponden al WAV original a cualquier velocidad de escucha.

Si aparece un error de lectura, selecciona un WAV válido con al menos una muestra. Si falta el modelo o una configuración, comprueba las tres rutas indicadas en la preparación. Detén el servidor con `Ctrl+C`.

## Uso desde la terminal

```powershell
.\.venv\Scripts\python.exe scripts/transcribir_wav.py ruta/al/audio.wav --salida outputs/mi_transcripcion
```

El comando crea la carpeta de salida y escribe `tablatura.txt`, `eventos.csv` y `eventos.json`. Elige un nombre nuevo para cada ejecución. Usa `--config`, `--suavizado` o `--checkpoint` para seleccionar otra configuración o modelo.

## Interpretar las salidas

- La tablatura empieza con la primera cuerda (`e`, la más aguda) y termina con la sexta (`E`, la más grave). Un `0` indica cuerda al aire, `~~` prolongación de una nota y `--` silencio. Cada columna corresponde a un intervalo entre cambios de nota, con duración variable.
- El pentagrama usa la clave de sol para guitarra y coloca las alturas una octava por encima de su sonido. La cabeza marca el inicio de la nota y la línea horizontal indica su duración en segundos. Las notas simultáneas comparten la posición horizontal. Esta vista temporal no estima el tempo, el compás ni las figuras rítmicas. [Convención de escritura para guitarra](https://lilypond.org/doc/v2.25/Documentation/notation/common-notation-for-fretted-strings)
- El CSV y el JSON entregan el índice interno de cuerda (`string_index`, de 0 a 5, grave a aguda), el número convencional de cuerda (`string_conventional`, de 1 a 6), el traste, la nota MIDI y los tiempos de inicio y final en segundos.
- El modelo puede omitir notas cortas o estimar otra cuerda que produce la misma altura. Dos ataques consecutivos en el mismo traste pueden quedar como un solo evento si el estado estimado se mantiene. La salida de un WAV externo sin anotaciones sirve como demostración cualitativa.

## Evidencia de la demostración

Consulta la [verificación de E08-T04](../reports/e08_t04/verificacion.md) para repetir el recorrido con los mismos audios y comparar las descargas con los archivos de la terminal.
