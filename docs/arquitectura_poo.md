# Arquitectura orientada a objetos

El proyecto se implementa con programación orientada a objetos (POO). Cada clase tiene una responsabilidad concreta, intercambia entidades de dominio tipadas y evita que la interfaz web, los scripts y el entrenamiento dupliquen reglas de negocio.

## 1. Capas y dependencias

```mermaid
flowchart LR
    CLI[Scripts / CLI] --> APP[Servicios de aplicación]
    WEB[Demo web local] --> APP
    APP --> DOMAIN[Entidades de dominio]
    APP --> INFRA[Lectores, archivos y persistencia]
    APP --> ML[Preprocesamiento, CQT y modelo]
    ML --> DOMAIN
    INFRA --> DOMAIN
```

- **Dominio:** entidades sin interfaz de usuario: eventos, configuración temporal, resultados de inferencia y reglas de clases.
- **Servicios de aplicación:** coordinan un caso de uso completo, por ejemplo entrenar, evaluar o transcribir un WAV. No conocen HTML ni argumentos de consola.
- **Infraestructura:** lectura de WAV/JAMS, archivos de partición, checkpoints y exportadores CSV/JSON/TXT.
- **Modelo y procesamiento:** clases que encapsulan preprocesamiento, CQT, etiquetas, red neuronal, entrenamiento, evaluación y tablatura.
- **Presentación:** scripts de línea de comandos y `web_app.py`. Ambos llaman al mismo servicio de inferencia.

Las dependencias apuntan hacia el dominio. Ninguna entidad de dominio importa TensorFlow, Flask, una biblioteca web ni argumentos de consola.

## 2. Entidades compartidas

El paquete `src/transcripcion_guitarra` centraliza estas entidades:

| Entidad | Responsabilidad |
|---|---|
| `ConfiguracionAudio` | Parámetros con los que se representa un WAV. |
| `MetadatosFrame` | Tiempos centrales y máscara de frames válidos. |
| `EventoNota` | Cuerda, intervalo temporal y traste de un evento normalizado. |
| `ResultadoInferencia` | Tablatura, eventos, WAV fuente, configuración y checkpoint usados. |

Las constantes del dominio mantienen seis cuerdas, 21 clases por cuerda, clase 0 para silencio y trastes 0 a 19. La entidad `EventoNota` valida índice de cuerda, duración positiva y rango de traste.

## 3. Componentes implementados por etapa

| Etapa | Componentes principales | Responsabilidad |
|---|---|---|
| E02 | `GuitarSetLoader`, `ValidadorEtiquetas`, `GeneradorParticiones`, `CatalogoEtiquetas` | Leer pares WAV/JAMS, crear eventos normalizados, registrar incidencias, crear particiones y validar la fuente completa de etiquetas con su política de máscaras. |
| E03 | `AudioPreprocessor`, `SegmentadorAudio` | Cargar, normalizar y segmentar audio conservando sus tiempos. |
| E04 | `CQTExtractor`, `AlineadorEtiquetas`, `ConstructorLotes` | Crear CQT, alinear eventos a frames y formar lotes con máscara. |
| E05 | `ConfiguracionCRNN`, `CRNNTranscriptor` | Construir, guardar y cargar la red CRNN. |
| E06 | `ProveedorLotesGuitarSet`, `EntrenadorCRNN` | Preparar lotes, entrenar con máscaras, registrar el historial y guardar el checkpoint. |
| E07 | `scripts/evaluar_crnn_test.py`, `supervision.py` | Calcular métricas y matrices de confusión por cuerda y exportar el informe de prueba. |
| E08 | `ServicioInferencia`, `SuavizadorPredicciones`, `GeneradorTablatura`, `ExportadorResultados` | Convertir un WAV en estados, eventos y tablatura. |
| Demo local | Flask, Jinja, `web_app.js`, `Pentagrama` | Recibir un WAV, mostrar tablatura y pentagrama sincronizados con el reproductor y ofrecer las descargas. |

Las clases y funciones compartidas viven en `src/transcripcion_guitarra/`. Los scripts de `scripts/` exponen los casos de uso desde la terminal. La evaluación de E07 acumula sus matrices desde `scripts/evaluar_crnn_test.py` y reutiliza la supervisión enmascarada del paquete.

`supervision.py` centraliza la combinación de máscaras, la pérdida diferenciable de TensorFlow y los contadores para entrenamiento. E04 transporta la máscara por cuerda y E06–E07 aplican la misma selección de posiciones antes de calcular pérdidas y métricas. [Política de etiquetas de E02](politica_etiquetas_e02.md)

## 4. Reglas de diseño

1. Una clase representa una responsabilidad estable. No mezcla lectura de archivos, cálculo, presentación y persistencia.
2. Los constructores reciben dependencias explícitas. Por ejemplo, `ServicioInferencia` recibe preprocesador, segmentador, extractor CQT y modelo, y permite inyectar el suavizador y el generador de tablatura.
3. Las configuraciones se agrupan en dataclasses inmutables y se guardan junto al experimento o checkpoint.
4. Las reglas de etiquetas, orden de cuerdas, clases y tiempo viven en entidades o servicios de dominio, no se repiten en scripts o HTML.
5. La interfaz web no llama TensorFlow ni procesa archivos directamente. Invoca al mismo `ServicioInferencia` de E08 que usa la CLI.
6. Los errores se representan con excepciones específicas y se traducen a mensajes de consola o web en la capa de presentación.
7. Las pruebas se enfocan en cada clase y en un caso de uso completo. Los dobles de prueba sustituyen lectores, repositorios o modelo cuando sea necesario.

## 5. Flujo de inferencia

```text
ServicioInferencia.transcribir(wav)
  -> predecir_frames(wav)
       -> AudioPreprocessor, SegmentadorAudio, CQTExtractor y CRNNTranscriptor
  -> SuavizadorPredicciones.aplicar(probabilidades, valid_mask)
  -> convertir_estados_en_eventos(estados, metadatos)
  -> GeneradorTablatura.generar(eventos, duracion_s)
  -> ResultadoInferencia
```

La CLI y la demo local usan `ExportadorResultados` para generar los mismos formatos. Flask recibe el WAV, reutiliza el modelo tras la primera carga y renderiza con Jinja los resultados de la solicitud.

En el navegador, `web_app.js` reproduce el WAV seleccionado y aplica la velocidad elegida a `playbackRate`. En cada cuadro de animación lee `currentTime`, sitúa el cursor de la tablatura dentro de la columna correspondiente e informa el mismo tiempo a `pentagrama.js`. Este dibuja las alturas MIDI y las duraciones de los eventos sobre un `canvas`. `seguimiento.js` calcula el desplazamiento de cada panel según la posición de su cursor y el ancho disponible. [Contratos de módulos](contratos_modulos.md)
