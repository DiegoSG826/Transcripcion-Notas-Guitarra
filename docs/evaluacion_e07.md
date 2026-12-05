# Evaluación y análisis de errores del modelo

**Proyecto:** Sistema inteligente para la transcripción de audio de guitarra mediante redes neuronales convolucionales y recurrentes  
**Etapa:** E07 — Evaluación y análisis de errores  
**Fecha de documentación:** 30 de noviembre de 2026  
**Estado:** T-01 completado; T-02 ejecutado sobre test; T-03 documenta los errores, las limitaciones y los resultados obtenidos.

## 1. Objetivo y alcance

Este documento establece un protocolo reproducible para medir el CRNN, congela el checkpoint y las decisiones de evaluación antes de acceder a test, e informa qué resultados existen y cuáles no se pueden afirmar todavía. La evaluación implementada es frame a frame, con seis clasificadores por cuerda y 21 clases (0 = ausencia de nota; 1–20 = trastes 0–19).

Los ZIP de GuitarSet se encontraron en `data/Guitarset/`. Se verificaron con sus MD5 publicados y se extrajeron bajo `data/raw/guitarset/`. La evaluación procesó las 60 pistas de test del grupo de intérprete `00`; el reporte JSON generado se conserva en `reports/e07_test/e07_test_resultados.json`.

## 2. T-01 — Preparar evaluación y métricas sobre validación

### 2.1 Particiones

La fuente es `splits/particiones.json`, generada con semilla 2026 y estrategia `group_by_performer_before_windowing`. Contiene 240 pistas de entrenamiento, 60 de validación y 60 de prueba; los grupos de intérprete son disjuntos. La validación se utilizó durante el entrenamiento para seleccionar época. El conjunto de prueba se reserva para una sola evaluación final, después de congelar modelo y protocolo.

### 2.2 Métricas definidas

| Métrica | Cálculo e interpretación |
|---|---|
| Pérdida (entropía cruzada dispersa) | Promedio sobre posiciones frame–cuerda supervisadas. Se utiliza para selección de checkpoint en validación. |
| Exactitud micro global | Total de clases correctas dividido entre todas las posiciones supervisadas de las seis cuerdas. Está dominada por las clases más frecuentes. |
| Exactitud por cuerda | Aciertos / posiciones supervisadas de cada cuerda; muestra diferencias entre registros. |
| Precisión, recall y F1 por clase y cuerda | Se calculan para las 21 clases; el soporte acompaña cada valor para hacer visible el desbalance. |
| Macro-F1 por cuerda | Media no ponderada del F1 de las clases activas con soporte en esa cuerda. Clases ausentes no se usan para inflar la media. |
| Matriz de confusión por cuerda | Matriz 21 × 21; filas = clase real y columnas = clase predicha. Permite localizar confusiones entre silencio, trastes y clases vecinas. |

El denominador excluye el relleno temporal y las etiquetas ambiguas mediante `valid_mask AND label_valid_mask`. Las posiciones ambiguas no se convierten en silencio. El macro-F1 promedia las clases de nota 1–20 con soporte; la clase 0 (ausencia de nota) se informa por separado en precisión, recall, F1 y matriz. El script informa el soporte por clase para que una métrica con pocos ejemplos no se interprete como concluyente.

La clase corresponde a `traste + 1`: clase 1 significa traste 0 (cuerda al aire) y clase 7 significa traste 6. Los índices 0–5 identifican las cuerdas E2, A2, D3, G3, B3 y E4, según las notas MIDI abiertas definidas en el dominio.

### 2.3 Evidencia de validación ya disponible

El historial `reports/e06_entrenamiento/historial_e06.json` registra 15 épocas. La época 12 tuvo la menor pérdida de validación registrada y es la época de selección:

| Indicador de validación (época 12) | Valor registrado |
|---|---:|
| Pérdida | 0.4648005753 |
| Exactitud global | 0.8484718966 (84.85 %) |
| Posiciones supervisadas | 931,187 |
| Aciertos | 790,086 |
| Exactitud por cuerda (índices 0–5) | 91.82 %, 84.77 %, 74.26 %, 76.04 %, 86.40 %, 95.79 % |
| Posiciones excluidas por cuerda | 1,402; 1,402; 1,404; 1,413; 1,396; 1,396 |

Estas cifras describen validación, no test. La pérdida de validación seleccionó el checkpoint; no se empleó test para elegir época, umbrales o suavizado. No existe implementación de suavizado en el alcance de esta medición: la configuración congelada evalúa las salidas frame a frame, sin posprocesamiento.

## 3. T-02 — Congelar configuración y evaluar conjunto de prueba

### 3.1 Congelación

La configuración se conserva en `configs/evaluacion_e07.json`. Fija el checkpoint, su SHA-256, los hashes de particiones y configuración E02, la época seleccionada, los parámetros del preprocesamiento y CQT, la arquitectura, la semilla registrada, el tamaño de lote, las métricas y la política de máscaras. El checkpoint identificado es `reports/e06_entrenamiento/mejor_crnn.keras`, con SHA-256 `6E7F13C0362977123F3F25E4B7FD029AD7B97A11EFBC85658387C6921757922F`.

La selección fue retrospectiva sobre el historial de validación: mínimo `validation.loss` entre las 15 épocas, época 12 (0.4648005753). El entrenamiento registrado usó 15 épocas, batch size 16, Adam con learning rate 0.001, clip norm 1.0 y semilla 2026. Arquitectura: filtros convolucionales 32/64/128, dos BiLSTM de 128 unidades, dropout 0.3, 84 bins CQT, seis cuerdas y 21 clases.

Parámetros de entrada congelados: audio a 22,050 Hz, ventanas de 2 s con salto de 1 s, normalización pico a 0.95, relleno de la última ventana; CQT con hop 512, 84 bins, 12 bins/octava, `fmin=32.70319566257483` Hz y centros de frame. Se usa la política E02 de enmascaramiento de intervalos MIDI ambiguos.

### 3.2 Ejecución reproducible

La ejecución se realizó en este orden para preservar la separación entre desarrollo y prueba:

1. **Verificar los archivos originales.** Se encontraron `data/Guitarset/annotation.zip` y `data/Guitarset/audio_mono-mic.zip`. Sus MD5 coincidieron con los declarados en `scripts/preparar_datos.py`: `b39b78e63d3446f2e54ddb7a54df9b10` para anotaciones y `275966d6610ac34999b58426beb119c3` para audio.
2. **Extraer los datos.** Se colocaron los 360 `.jams` en `data/raw/guitarset/annotation/` y los 360 `.wav` en `data/raw/guitarset/audio_mono-mic/`.
3. **Contrastar con el manifiesto.** Se comprobaron las 360 pistas incluidas: no faltaba ningún WAV ni JAMS. La configuración `configs/etiquetas.json`, el manifiesto y las particiones quedaron identificados mediante hashes en el reporte.
4. **Comprobar y cargar el checkpoint.** El script valida los hashes del modelo, particiones y etiquetas antes de calcular métricas; se detiene si detecta cambios.
5. **Ejecutar test una sola vez.** Desde la raíz del proyecto se ejecutó:

   ```powershell
   & 'C:\venv_rna\Scripts\python.exe' scripts/evaluar_crnn_test.py --data-root data/raw/guitarset
   ```

6. **Guardar e inspeccionar la evidencia.** El evaluador procesó únicamente la lista `test`, sin barajar ni ajustar modelo, umbrales o suavizado, y escribió `reports/e07_test/e07_test_resultados.json`. El JSON contiene las 60 IDs, métricas, matrices por cuerda, soportes, hashes y versiones de bibliotecas.

La carpeta pasada a `--data-root` debe ser la raíz que contiene `audio_mono-mic/` y `annotation/`. El script consume los eventos normalizados y las particiones desde los archivos del proyecto; no vuelve a seleccionar checkpoint ni cambia sus pesos.

### 3.3 Estado de la ejecución y resultados de test

| Control | Resultado observado al documentar |
|---|---|
| Configuración de evaluación creada | Sí: `configs/evaluacion_e07.json` |
| Checkpoint presente y hash registrado | Sí: SHA-256 registrado arriba |
| Partición test definida | Sí: 60 pistas, grupo de intérprete `00`; SHA-256 registrado en el JSON de resultados |
| Integridad de ZIP (MD5 oficial) | Coincide para ambos; 360 entradas cada uno |
| WAV y JAMS del manifiesto presentes | 360/360 en ambos formatos; 0 ausentes |
| Script de evaluación ejecutado | Sí: `scripts/evaluar_crnn_test.py` |
| Pistas test evaluadas | 60 de 60 |
| Posiciones frame–cuerda supervisadas | 930,878 |
| Pérdida (entropía cruzada) | 0.9813306796 |
| Exactitud micro global | 0.7359030936 (73.59 %) |
| Macro-F1 por cuerda, promedio | 0.3673777200 (36.74 %) |
| Reporte JSON generado | `reports/e07_test/e07_test_resultados.json` |

Resultados por cuerda:

| Índice / cuerda | Exactitud | Macro-F1 de clases de nota |
|---|---:|---:|
| 0 / E2 | 85.92 % | 39.72 % |
| 1 / A2 | 79.55 % | 47.82 % |
| 2 / D3 | 73.14 % | 39.94 % |
| 3 / G3 | 67.41 % | 39.89 % |
| 4 / B3 | 67.96 % | 33.10 % |
| 5 / E4 | 67.56 % | 19.96 % |

El JSON conserva las seis matrices 21 × 21, los soportes y las métricas detalladas por clase, además de hashes y versiones del entorno (Python 3.13.14, TensorFlow 2.21.0, NumPy 2.5.3 y librosa 1.0.1). La evaluación fue frame a frame, sin suavizado y sin ajustar parámetros con test.

## 4. T-03 — Errores, limitaciones y resultado

### 4.1 Errores observados en la evidencia disponible

En test la exactitud por cuerda varía entre 67.41 % y 85.92 %. E2 (índice 0) obtiene la mayor exactitud (85.92 %), y G3 (índice 3), la menor (67.41 %). El macro-F1 medio de 36.74 % queda muy por debajo de la exactitud micro de 73.59 %, lo que indica que el acierto global no refleja bien el bajo rendimiento en varias clases de nota.

La matriz agregada muestra una tendencia clara a predecir silencio cuando la referencia es una nota: 138,090 de 367,154 posiciones supervisadas de nota (37.61 %) se confundieron con clase 0. Entre las confusiones más frecuentes están clase 7 (traste 6) → silencio, con 18,507 casos; clase 5 (traste 4) → silencio, con 14,403; y clase 6 (traste 5) → silencio, con 14,024.

También hay clases de traste alto con soporte limitado y F1 cero: clase 16 (traste 15) tuvo 1,525 posiciones, clase 15 (traste 14) 1,156, clase 17 (traste 16) 347, clase 18 (traste 17) 39 y clase 19 (traste 18) 17. Para las clases de soporte muy bajo el F1 es inestable; no se deben interpretar esos ceros como una medida precisa del rendimiento futuro. Los soportes y matrices por cuerda están en el JSON.

### 4.2 Limitaciones

1. **Un solo grupo de intérprete en test:** las 60 pistas pertenecen al grupo `00`; estos resultados no representan toda la variabilidad de guitarristas.
2. **Desbalance de clases:** la exactitud global se puede ver favorecida por silencio y clases frecuentes. El macro-F1 y el soporte revelan el bajo rendimiento en algunas notas.
3. **Métrica frame a frame:** no mide precisión de onset/offset, fragmentación de notas, ataques repetidos ni calidad perceptual de la tablatura.
4. **Referencia de anotaciones:** se mide contra etiquetas E02 y sus máscaras; no es una revisión musical humana independiente.
5. **Sin evaluación auditiva cualitativa:** el reporte localiza confusiones numéricas, pero no contiene ejemplos de audio escuchados y juzgados por una persona.
6. **Entorno distinto del recomendado:** la corrida usó Python 3.13.14, TensorFlow 2.21.0, NumPy 2.5.3 y librosa 1.0.1. `requirements.txt` limita TensorFlow a `<2.20` y recomienda Python 3.12. TensorFlow indicó que la GPU no está disponible en Windows. La inferencia terminó, pero el entorno no cumple la restricción declarada y no se registraron aquí las versiones exactas del entrenamiento para descartar diferencias numéricas entre entornos.
7. **Tiempo y caché:** la corrida reconstruyó CQT desde audio y guardó la caché en `data/raw/cache_cqt_e06/`; futuras corridas pueden reutilizarla.

### 4.3 Resultado y criterio de cierre

T-01 documenta el protocolo, las métricas y la evidencia de validación. T-02 ejecutó la evaluación congelada sobre las 60 pistas de test. T-03 identifica como error dominante la confusión de notas con silencio, junto con diferencias entre cuerdas y clases. El resultado es reproducible con los archivos y hashes consignados, considerando la limitación del entorno descrita arriba.

La evaluación congelada está cerrada. Si se cambia el modelo o se ajusta el posprocesamiento tras consultar test, esas cifras dejan de ser una medición independiente para la nueva versión y se necesitará otra partición de prueba.

E08 usa el checkpoint seleccionado para transcribir WAV externos. La comparación entre la demo y la CLI comprueba los archivos de salida y la sincronización con el audio. Las métricas de esta sección corresponden a la evaluación por cuadro sobre test. [Verificación de E08-T04](../reports/e08_t04/verificacion.md)

## 5. Archivos de evidencia

- `configs/evaluacion_e07.json`: configuración congelada y hash del checkpoint.
- `scripts/evaluar_crnn_test.py`: evaluación de test en una pasada y exportación del reporte.
- `reports/e06_entrenamiento/historial_e06.json`: curvas y métricas de las 15 épocas de entrenamiento/validación.
- `reports/e06_entrenamiento/mejor_crnn.keras`: checkpoint de época seleccionada.
- `splits/particiones.json`: asignación de pistas y grupos.
- `configs/etiquetas.json`: fuentes del manifiesto, eventos, incidencias y particiones.

