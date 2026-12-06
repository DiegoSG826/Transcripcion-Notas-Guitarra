# Contratos de integración y flujo del sistema

**Tarea:** E01-T02 - Definir alcance, flujo e interfaces de módulos  
**Versión del contrato:** 1.2
**Fecha:** 17 de noviembre de 2026
**Estado de implementación:** el flujo integrado de E08 se verificó con dos WAV reales. [Evidencia de E08-T04](../reports/e08_t04/verificacion.md)

La implementación se organiza con programación orientada a objetos. Las entidades, servicios y adaptadores se describen en [arquitectura_poo.md](arquitectura_poo.md); los contratos de esta página indican qué información intercambian sus clases.

## 1. Alcance acordado

El sistema procesa un archivo WAV de guitarra y produce estados por cuerda, eventos musicales y tablatura ASCII. Durante entrenamiento usa pares WAV/JAMS de GuitarSet; en inferencia no requiere un archivo JAMS. Una demostración web local permite cargar un solo WAV, consultar la tablatura y el pentagrama sincronizados y descargar los resultados generados.

Dentro del alcance:

- entrada WAV mono o estéreo y representaciones temporales/CQT calculadas sobre una señal mono;
- seis cuerdas de guitarra estándar;
- clases de silencio y trastes 0 a 19;
- modelo CNN/CRNN, eventos CSV/JSON y tablatura ASCII.
- interfaz web local para una transcripción por solicitud.

Fuera del alcance de esta versión: reconocimiento de nombres de acordes, MusicXML, procesamiento en tiempo real, otros instrumentos, estimación de trastes fuera de 0-19, despliegue público, cuentas de usuario, persistencia de resultados y procesamiento concurrente de varias cargas. Un evento fuera del rango no se recorta silenciosamente: E02 lo registra como incidencia y aplica la política documentada para excluirlo o conservarlo fuera de la etiqueta de entrenamiento.

## 2. Flujo y responsables

```mermaid
flowchart LR
    WAV[WAV mono o estéreo] --> E03[E03: preprocesamiento]
    JAMS[JAMS GuitarSet] --> E02[E02: carga y etiquetas]
    E02 --> M[Manifiesto, eventos y particiones]
    E03 --> A[Audio y tiempos]
    A --> E04[E04: CQT y alineación]
    M --> E04
    E04 --> B[Lotes CQT, etiquetas y máscara]
    B --> E05[E05: CNN / CRNN]
    E05 --> E06[E06: entrenamiento]
    E06 --> C[Checkpoint y configuración congelada]
    C --> E07[E07: evaluación]
    C --> E08[E08: inferencia y tablatura]
    WAV --> E08
    E08 --> D[Eventos CSV/JSON y tablatura ASCII]
    D --> WEB[Demo web local: ver y descargar]
```

E01 define estas interfaces. E02, E03 y E04 no pueden cambiar una dimensión, código de clase o convención temporal sin actualizar este documento, la configuración afectada y los consumidores. E07 solo usa el conjunto de prueba después de congelar modelo, preprocesamiento y parámetros de suavizado de E08.

## 3. Convenciones comunes

### 3.1 Identificadores y particiones

- `track_id` es el nombre base compartido por `<track_id>_mic.wav` y `<track_id>.jams`.
- Un manifiesto conserva las rutas relativas, el estado de inclusión y la razón de toda exclusión.
- La partición (`train`, `validation` o `test`) se asigna antes de generar ventanas. Un `track_id` pertenece a una sola partición y las tres listas son disjuntas.

### 3.2 Orden de cuerdas

El eje de cuerdas siempre es de grave a aguda. Su índice 0 no es la primera cuerda convencional: es la sexta cuerda (Mi grave).

| Índice de tensor | Cuerda convencional | Nota al aire | MIDI al aire | `data_source` JAMS esperado |
|---:|---:|---|---:|---:|
| 0 | 6 | E2 | 40 | `0` |
| 1 | 5 | A2 | 45 | `1` |
| 2 | 4 | D3 | 50 | `2` |
| 3 | 3 | G3 | 55 | `3` |
| 4 | 2 | B3 | 59 | `4` |
| 5 | 1 | E4 | 64 | `5` |

La conversión preliminar de una altura MIDI a traste es `traste = midi - midi_al_aire`. Antes de volverla una etiqueta discreta, E02 debe registrar desviaciones de semitono, bends y valores fuera de rango. Un valor MIDI continuo no se redondea automáticamente sin una política de etiquetas aprobada y reproducible.

### 3.3 Clases, silencio y relleno

Cada cuerda tiene 21 clases:

| Código de clase | Significado |
|---:|---|
| 0 | Sin nota o cuerda no activa |
| 1 a 20 | Traste 0 a 19, mediante `traste = clase - 1` |

Por tanto, **traste 0 es la clase 1 y no el silencio**. El relleno de una secuencia no es una clase: se representa con `label = -1` y `valid_mask = False`. Un intervalo ambiguo usa `label = -1` y `label_valid_mask = False` solo en la cuerda afectada; su audio real conserva `valid_mask = True`. La pérdida y las métricas seleccionan con `supervision_mask = valid_mask[..., None] & label_valid_mask` y excluyen los -1 antes del cálculo. Los excluidos no son silencios.

La fuente única, tratamiento de incidencias y comandos reproducibles están en [politica_etiquetas_e02.md](politica_etiquetas_e02.md). Los umbrales no se ajustan con resultados del conjunto de prueba.

### 3.4 Tiempo

- Todos los tiempos se expresan en segundos desde el inicio del WAV original.
- Los eventos usan intervalos semiabiertos `[onset_s, offset_s)` y requieren `duration_s > 0`.
- Las representaciones por frame publican `frame_center_s`, de longitud `T`, y los parámetros que lo reproducen (`sample_rate`, `hop_length` y, cuando aplique, `center` y tamaño de ventana). No se infiere el instante de un frame por su índice.
- Al alinear, un evento está activo si contiene el centro del frame. E04 debe comprobar inicio, zona media y final de una grabación contra esta regla.

## 4. Contratos por módulo

### E02 - `data_loader.py`

**Entrada:** WAV/JAMS emparejados, directorio de datos y configuración de etiquetas.

**Salida mínima:**

- manifiesto con `track_id`, rutas relativas, duración, intérprete/grupo usado para la partición, estado de inclusión y razón de exclusión;
- eventos normalizados con `track_id`, `string_index`, `string_conventional`, `onset_s`, `duration_s`, `offset_s`, `midi_value`, `raw_fret_estimate`, `label_class` (cuando sea aplicable) y motivo de incidencia;
- archivos de partición disjuntos por `track_id`.

`configs/etiquetas.json` selecciona las fuentes normalizadas de T02. `CatalogoEtiquetas` verifica su coherencia con manifiesto, incidencias, resumen y particiones, conserva todos los eventos y registra SHA-256 de las entradas. Solo `MIDI_AMBIGUO` con intervalo localizable se trata automáticamente mediante máscara; otras incidencias bloquean la preparación. T03 conserva sus asignaciones por intérprete, y el catálogo comprueba la cobertura de todas las pistas incluidas.

**Garantías:** seis fuentes de cuerda reconocidas; metadatos y valores finitos validados; sin pares ambiguos. Las incidencias se reportan, no se corrigen de forma silenciosa.

**Diseño POO:** `GuitarSetLoader` coordina la carga, `ValidadorEtiquetas` verifica eventos y `GeneradorParticiones` crea listas disjuntas. Los eventos se representan con `EventoNota`, no con diccionarios sin validación.

### E03 - `preprocessing.py`

**Entrada.** Ruta del WAV y configuración de audio. Para un WAV estéreo se promedian las muestras izquierda y derecha de cada instante.

**Salida mínima:** `samples` mono en punto flotante, `sample_rate`, duración original, y la transformación aplicada. Si segmenta, cada segmento incluye `start_s`, `end_s` y su relación con el WAV original.

**Garantías:** no introduce NaN/inf; silencio, audio corto y última ventana son válidos; cualquier normalización se ajusta solo con entrenamiento cuando tenga parámetros aprendidos.

**Diseño POO:** `AudioPreprocessor` transforma el WAV y `SegmentadorAudio` crea ventanas. Ambos reciben una configuración inmutable y devuelven datos con metadatos temporales.

### E04 - `cqt_extraction.py`

**Entrada:** salida de E03, eventos normalizados y configuración CQT.

**Salida mínima:**

```text
cqt:        float32 [T, F]          # tiempo, frecuencia; valores finitos
labels:     int16   [T, 6]           # -1 excluido (relleno/ambigüedad/conflicto) o 0..20
valid_mask: bool    [T]              # False exclusivamente para relleno
label_valid_mask: bool [T, 6]        # False si falta objetivo fiable en esa cuerda
supervision_mask: bool [T, 6]        # valid_mask[:, None] & label_valid_mask
frame_center_s: float64 [T]
metadata: sample_rate, hop_length, n_bins, bins_per_octave, fmin, center
```

Al formar lotes, E04 añade los ejes `B` y el canal de entrada: `x [B, T, F, 1]`, `y [B, T, 6]`, `valid_mask [B, T]`, `label_valid_mask [B, T, 6]`, `supervision_mask [B, T, 6]`. Un consumidor no debe asumir que `T` es igual para todas las grabaciones fuera de un lote ya rellenado. `EtiquetasAlineadas` transporta las dos máscaras base y `ConstructorLotes` calcula la combinada; para un ejemplo aislado se obtiene con `mascara_supervision` de `supervision.py`.

La entrada recomendada es `CatalogoEtiquetas.alinear_pista`, que incluye los eventos ambiguos. Para ventanas, `inicio_s` añade el desplazamiento al tiempo local CQT y `fin_valido_s` excluye el relleno. Al exportar tiempos de segmentos se suma también ese desplazamiento a `frame_center_s`.

**Diseño POO:** `CQTExtractor`, `AlineadorEtiquetas` y `ConstructorLotes` separan extracción, alineación y relleno.

### E05 - `model_crnn.py`

**Entrada:** `x [B, T, F, 1]`, máscara temporal, máscara por cuerda y configuración del modelo.

**Salida:** probabilidades `float32 [B, T, 6, 21]`; el último eje suma aproximadamente 1 para cada combinación válida de lote, tiempo y cuerda. El modelo conserva `T`.

**Pérdida:** entropía cruzada por cuerda sobre etiquetas 0..20, seleccionando posiciones con `supervision_mask` ANTES de calcularla y promediando solo entre objetivos supervisados. `supervision.entropia_cruzada_enmascarada` proporciona la implementación TensorFlow diferenciable. Un lote sin supervisión devuelve cero y el entrenador omite su paso de optimización. Nunca interpreta `-1` como una clase ni sustituye una ambigüedad por silencio.

**Diseño POO:** `ModelFactory` crea las variantes y `CRNNTranscriptor` encapsula predicción, guardado y carga.

### E06 - `train.py`

**Entrada:** constructor de E05, lotes/particiones de E04, configuración, semilla y rutas de salida.

**Salida:** checkpoint recuperable, configuración exacta, versión de código, semilla, registro de épocas y métricas de entrenamiento/validación. El conjunto de prueba no interviene en selección de checkpoint ni ajuste de hiperparámetros.

**Diseño POO:** `Entrenador` coordina el caso de uso, `ExperimentTracker` registra evidencias y `CheckpointRepository` persiste los estados del modelo.

### E07 - `scripts/evaluar_crnn_test.py`

**Entrada:** checkpoint y configuración congelados, lote de prueba, `valid_mask` y `label_valid_mask`.

**Salida:** métricas por cuerda/clase, matrices de confusión y resultados con la ruta del archivo fuente. Selecciona con la misma `supervision_mask` que la pérdida; excluye relleno, ambigüedades y conflictos, y reporta su cantidad y el soporte de clases activas además de accuracy global. Los contadores de `supervision.contar_aciertos_enmascarados` se acumulan entre lotes; una cuerda sin soporte no tiene exactitud definida.

La implementación acumula las matrices y calcula las métricas en el script, que reutiliza `entropia_cruzada_enmascarada` para la pérdida y guarda un informe JSON. [Protocolo de evaluación](evaluacion_e07.md)

### E08 - `inference.py` y `tablature_generator.py`

**Entrada:** WAV externo, checkpoint, configuración de E03/E04/E05 y parámetros de suavizado elegidos con validación.

**Salida:**

- estados por frame `class [T, 6]` y sus tiempos;
- eventos CSV/JSON con `string_index`, `string_conventional`, `fret`, `midi_note`, `onset_s` y `offset_s`;
- tablatura ASCII con seis líneas, de cuerda 1 (E4) a cuerda 6 (E2), rotuladas de modo explícito para no confundir el orden de presentación con el eje del tensor.

La inferencia no carga ni exige un JAMS. Silencio, traste 0, audio corto y final incompleto deben conservar su significado definido arriba.

**Diseño POO:** `ServicioInferencia` coordina el caso de uso y recibe por constructor los objetos `AudioPreprocessor`, `CQTExtractor`, `CRNNTranscriptor`, `SuavizadorPredicciones` y `GeneradorTablatura`. Devuelve un único `ResultadoInferencia`.

### Demo web local - `web_app.py` (integración de E08)

`GET /` muestra el formulario. `POST /transcribir` usa `ServicioInferencia.transcribir`, igual que `scripts/transcribir_wav.py`. Flask carga la configuración y el checkpoint en la primera transcripción válida y conserva el servicio para las siguientes solicitudes.

**Entrada.** El formulario envía un único WAV mono o estéreo en el campo `wav`. La solicitud admite hasta 64 MiB, incluido el contenido del formulario. La página informa si el WAV no es válido, si falta la configuración o el checkpoint o si falla la inferencia.

**Salida visible.** Jinja entrega la tablatura ASCII, los límites temporales de sus columnas, la tabla de eventos y los datos de descarga. El navegador usa las alturas MIDI y los límites de los eventos para dibujar el pentagrama con un eje en segundos. Ambos cursores siguen el tiempo del WAV original y desplazan su panel cuando rebasan el 60 % del ancho visible y queda contenido por recorrer.

**Velocidad de reproducción.** El selector aplica 1×, 0,75× o 0,5× al audio del navegador. Ambos cursores leen el tiempo del mismo reproductor y los datos exportados conservan los tiempos del WAV original.

**Descargas.** El navegador genera TXT, CSV y JSON con los contenidos serializados por `ExportadorResultados` en esa misma solicitud.

**Ejecución local.** El comando del manual inicia Flask en `127.0.0.1:5000`. Flask guarda el WAV en un directorio temporal durante el procesamiento de la solicitud. El reproductor usa el archivo seleccionado en el navegador. [Manual de E08](manual_e08.md)

## 5. Casos de aceptación para la integración

Antes de conectar módulos completos, cada autor debe aportar una muestra pequeña con:

1. forma, tipo y rango de cada salida del contrato;
2. un ejemplo por cada extremo del eje temporal (inicio, medio y final);
3. una confirmación explícita del orden de seis cuerdas;
4. una prueba donde silencio (clase 0) y cuerda al aire (clase 1) sean distintos;
5. una comprobación de que no hay NaN/inf, y de que el relleno no contribuye a pérdida ni métricas cuando exista.

Estas son pruebas de interfaz. No sustituyen las validaciones propias de E02-E08 ni constituyen resultados del modelo.

