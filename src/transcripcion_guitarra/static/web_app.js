const formulario = document.querySelector("#carga");
const entrada = document.querySelector("#wav");
const transcribir = document.querySelector("#transcribir");
const estado = document.querySelector("#estado");
const reproductor = document.querySelector("#reproductor");
const controlesAudio = document.querySelector("#controles-audio");
const botonAudio = document.querySelector("#reproducir-audio");
const velocidadAudio = document.querySelector("#velocidad-audio");
const ondaAudio = document.querySelector("#onda-audio");
const progresoAudio = document.querySelector("#progreso-audio");
const tiempoAudio = document.querySelector("#tiempo-audio");
const totalAudio = document.querySelector("#total-audio");
const ajustesVolumen = document.querySelector("#ajustes-volumen");
const volumenAudio = document.querySelector("#volumen-audio");
const nombreArchivo = document.querySelector("#nombre-archivo");
const duracionArchivo = document.querySelector("#duracion-archivo");
const fichaArchivo = document.querySelector("#archivo");
const resultados = document.querySelector("#resultados");
const sinResultado = document.querySelector("#sin-resultado");
const errorTranscripcion = document.querySelector("#error-transcripcion");
const errorReproduccion = document.querySelector("#error-reproduccion");
const verEjemplo = document.querySelector("#ver-ejemplo");
const formatoDuracion = new Intl.NumberFormat("es-ES", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 3,
});
let urlAudio;
let seguimiento;
let pentagrama;
let archivosResultado;
let animacion = 0;

function relojAudio(segundos) {
  const enteros = Math.floor(segundos);
  return `${Math.floor(enteros / 60)}:${String(enteros % 60).padStart(2, "0")}`;
}

function actualizarProgresoAudio() {
  const duracion = Number(progresoAudio.max);
  const tiempo = Math.min(reproductor.currentTime, duracion);
  const transcurrido = relojAudio(tiempo);
  const total = relojAudio(duracion);
  const avance = duracion ? tiempo / duracion : 0;
  progresoAudio.value = tiempo;
  progresoAudio.style.setProperty("--progreso", `${avance * 100}%`);
  const barras = ondaAudio.children;
  const reproducidas = Math.floor(avance * barras.length);
  for (let i = 0; i < barras.length; i++) {
    barras[i].classList.toggle("reproducida", i < reproducidas);
  }
  if (tiempoAudio.textContent !== transcurrido) tiempoAudio.textContent = transcurrido;
  if (totalAudio.textContent !== total) totalAudio.textContent = total;
  const valor = `${transcurrido} de ${total}`;
  if (progresoAudio.getAttribute("aria-valuetext") !== valor) progresoAudio.setAttribute("aria-valuetext", valor);
}

async function dibujarOnda(archivo, fuente) {
  if (typeof OfflineAudioContext !== "function" || archivo.size >= 64 * 1024 * 1024) return;

  let audio;
  try {
    const muestras = await archivo.arrayBuffer();
    if (fuente !== urlAudio) return;
    const contexto = new OfflineAudioContext(1, 1, 22050);
    audio = await contexto.decodeAudioData(muestras);
  } catch {
    // La vista de la onda es opcional. El reproductor gestiona sus propios errores.
    return;
  }
  if (fuente !== urlAudio) return;

  const canales = Array.from({ length: audio.numberOfChannels }, (_, i) => audio.getChannelData(i));
  const cantidad = 49;
  const picos = [];
  for (let i = 0; i < cantidad; i++) {
    const inicio = Math.floor(i * audio.length / cantidad);
    const fin = Math.floor((i + 1) * audio.length / cantidad);
    const paso = Math.max(1, Math.ceil((fin - inicio) / 512));
    let pico = 0;
    for (const canal of canales) {
      for (let muestra = inicio; muestra < fin; muestra += paso) {
        pico = Math.max(pico, Math.abs(canal[muestra]));
      }
    }
    picos.push(pico);
  }
  const maximo = Math.max(...picos) || 1;
  ondaAudio.replaceChildren(...picos.map((pico) => {
    const barra = document.createElement("span");
    barra.style.setProperty("--amplitud", `${Math.max(10, pico * 100 / maximo)}%`);
    return barra;
  }));
  ondaAudio.hidden = false;
  actualizarProgresoAudio();
}

function actualizarBotonAudio() {
  const sonando = !reproductor.paused && !reproductor.ended;
  botonAudio.classList.toggle("reproduciendo", sonando);
  botonAudio.setAttribute("aria-label", sonando ? "Pausar" : "Reproducir");
}

function actualizarCursor(tiempoAudio) {
  const { visor, pista, cursor, tiempos } = seguimiento;
  const cantidadColumnas = tiempos.length - 1;
  const tiempo = Math.min(tiempoAudio, tiempos[cantidadColumnas]);
  let columna = 0;
  let derecha = cantidadColumnas;
  while (derecha - columna > 1) {
    const mitad = Math.floor((columna + derecha) / 2);
    if (tiempos[mitad] <= tiempo) columna = mitad;
    else derecha = mitad;
  }

  const avance = (tiempo - tiempos[columna]) / (tiempos[columna + 1] - tiempos[columna]);
  // La cuerda ocupa dos caracteres. Cada celda ocupa dos más un separador, excepto la última.
  const anchoCelda = columna === cantidadColumnas - 1 ? 2 : 3;
  const posicion = 2 + columna * 3 + avance * anchoCelda;
  const anchoLinea = cantidadColumnas * 3 + 2;
  const x = pista.offsetLeft + posicion * pista.offsetWidth / anchoLinea;
  cursor.style.transform = `translateX(calc(${posicion}ch - 50%))`;
  desplazarConCursor(visor, x);
}

function animarCursor() {
  actualizarProgresoAudio();
  actualizarReproduccion();
  animacion = !reproductor.paused && !reproductor.ended
    ? requestAnimationFrame(animarCursor)
    : 0;
}

function actualizarReproduccion() {
  if (!seguimiento || seguimiento.cursor.hidden) return;
  const tiempo = reproductor.currentTime;
  actualizarCursor(tiempo);
  pentagrama?.mostrarTiempo(tiempo);
}

function mostrarCursor() {
  if (seguimiento) seguimiento.cursor.hidden = false;
  if (!animacion) animarCursor();
}

function detenerCursor() {
  cancelAnimationFrame(animacion);
  animacion = 0;
  actualizarBotonAudio();
  actualizarProgresoAudio();
  actualizarReproduccion();
}

function prepararSeguimiento() {
  const descargas = resultados.querySelector("#descargas");
  if (!descargas) return;
  archivosResultado = JSON.parse(descargas.textContent);
  pentagrama = new Pentagrama(
    resultados.querySelector("#visor-pentagrama"), JSON.parse(archivosResultado.json.contenido),
  );

  const datos = resultados.querySelector("#tiempos-tablatura");
  if (!datos) return;

  seguimiento = {
    visor: resultados.querySelector(".visor-tablatura"),
    pista: resultados.querySelector(".pista-tablatura"),
    cursor: resultados.querySelector(".cursor-tablatura"),
    tiempos: JSON.parse(datos.textContent),
  };
  if (!reproductor.paused) mostrarCursor();
}

function limpiarSeguimiento() {
  seguimiento = undefined;
  archivosResultado = undefined;
  pentagrama?.cerrar();
  pentagrama = undefined;
}

entrada.addEventListener("change", () => {
  const archivo = entrada.files[0];
  limpiarSeguimiento();
  ondaAudio.replaceChildren();
  ondaAudio.hidden = true;
  reproductor.pause();
  detenerCursor();
  if (urlAudio) URL.revokeObjectURL(urlAudio);
  urlAudio = archivo ? URL.createObjectURL(archivo) : undefined;
  controlesAudio.hidden = !archivo;
  botonAudio.disabled = true;
  velocidadAudio.disabled = true;
  progresoAudio.disabled = true;
  progresoAudio.max = 0;
  ajustesVolumen.open = false;
  actualizarProgresoAudio();
  errorReproduccion.hidden = true;
  if (urlAudio) {
    reproductor.src = urlAudio;
    dibujarOnda(archivo, urlAudio);
  } else {
    reproductor.removeAttribute("src");
    reproductor.load();
  }

  nombreArchivo.textContent = archivo ? archivo.name : "";
  duracionArchivo.textContent = "";
  fichaArchivo.hidden = !archivo;
  resultados.hidden = true;
  sinResultado.hidden = false;
  errorTranscripcion.hidden = true;
  estado.hidden = true;
});

reproductor.addEventListener("loadedmetadata", () => {
  if (Number.isFinite(reproductor.duration) && reproductor.duration > 0) {
    duracionArchivo.textContent = `${formatoDuracion.format(reproductor.duration)} s`;
    progresoAudio.max = reproductor.duration;
    progresoAudio.disabled = false;
    botonAudio.disabled = false;
    velocidadAudio.disabled = false;
    actualizarProgresoAudio();
  }
});

reproductor.addEventListener("error", () => {
  if (urlAudio) {
    controlesAudio.hidden = true;
    errorReproduccion.hidden = false;
  }
});

botonAudio.addEventListener("click", async () => {
  if (!reproductor.paused) {
    reproductor.pause();
    return;
  }

  errorReproduccion.hidden = true;
  try {
    await reproductor.play();
  } catch (error) {
    if (error.name !== "AbortError") errorReproduccion.hidden = false;
  }
});

velocidadAudio.addEventListener("change", () => {
  const velocidad = Number(velocidadAudio.value);
  reproductor.defaultPlaybackRate = velocidad;
  reproductor.playbackRate = velocidad;
});

progresoAudio.addEventListener("input", () => {
  reproductor.currentTime = progresoAudio.valueAsNumber;
  actualizarProgresoAudio();
  actualizarReproduccion();
});

volumenAudio.addEventListener("input", () => {
  reproductor.volume = volumenAudio.valueAsNumber;
});

reproductor.addEventListener("play", () => {
  actualizarBotonAudio();
  mostrarCursor();
});
reproductor.addEventListener("pause", detenerCursor);
reproductor.addEventListener("ended", detenerCursor);
reproductor.addEventListener("timeupdate", actualizarProgresoAudio);
reproductor.addEventListener("seeking", actualizarReproduccion);
reproductor.addEventListener("seeked", actualizarReproduccion);

formulario.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  if (transcribir.disabled) return;

  const datos = new FormData(formulario);
  limpiarSeguimiento();
  entrada.disabled = true;
  transcribir.disabled = true;
  resultados.hidden = true;
  sinResultado.hidden = false;
  errorTranscripcion.hidden = true;
  estado.textContent = "Procesando WAV…";
  estado.classList.add("procesando");
  estado.hidden = false;

  try {
    const respuesta = await fetch(formulario.action, { method: formulario.method, body: datos });
    const pagina = new DOMParser().parseFromString(await respuesta.text(), "text/html");
    const nuevosResultados = pagina.querySelector("#resultados");
    const nuevoEstado = pagina.querySelector("#estado");
    const nuevoError = pagina.querySelector("#error-transcripcion");
    if (!nuevosResultados || !nuevoEstado || !nuevoError) {
      throw new Error("Respuesta de transcripción inválida.");
    }

    resultados.replaceChildren(...nuevosResultados.childNodes);
    resultados.hidden = nuevosResultados.hidden;
    sinResultado.hidden = !resultados.hidden;
    estado.textContent = nuevoEstado.textContent.trim();
    estado.hidden = nuevoEstado.hidden;
    errorTranscripcion.textContent = nuevoError.textContent.trim();
    errorTranscripcion.hidden = nuevoError.hidden;
    const duracion = pagina.querySelector("#duracion-archivo").textContent;
    if (duracion) duracionArchivo.textContent = duracion;
    if (verEjemplo) verEjemplo.hidden = pagina.querySelector("#ver-ejemplo").hidden;
    prepararSeguimiento();
  } catch {
    errorTranscripcion.textContent = "No se pudo completar la transcripción. Inténtalo de nuevo.";
    errorTranscripcion.hidden = false;
    estado.hidden = true;
  } finally {
    estado.classList.remove("procesando");
    entrada.disabled = false;
    transcribir.disabled = false;
  }
});

resultados.addEventListener("click", (evento) => {
  const boton = evento.target.closest("button[data-formato]");
  if (!boton) return;

  const archivo = archivosResultado[boton.dataset.formato];
  const blob = new Blob([archivo.contenido], { type: `${archivo.tipo};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = archivo.nombre;
  document.body.append(enlace);
  enlace.click();
  enlace.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

prepararSeguimiento();
