const formulario = document.querySelector("#carga");
const entrada = document.querySelector("#wav");
const transcribir = document.querySelector("#transcribir");
const estado = document.querySelector("#estado");
const reproductor = document.querySelector("#reproductor");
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

entrada.addEventListener("change", () => {
  const archivo = entrada.files[0];
  if (urlAudio) URL.revokeObjectURL(urlAudio);
  urlAudio = archivo ? URL.createObjectURL(archivo) : undefined;
  reproductor.hidden = !archivo;
  errorReproduccion.hidden = true;
  if (urlAudio) {
    reproductor.src = urlAudio;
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
  if (Number.isFinite(reproductor.duration)) {
    duracionArchivo.textContent = `${formatoDuracion.format(reproductor.duration)} s`;
  }
});

reproductor.addEventListener("error", () => {
  if (urlAudio) {
    reproductor.hidden = true;
    errorReproduccion.hidden = false;
  }
});

formulario.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  if (transcribir.disabled) return;

  const datos = new FormData(formulario);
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

  const archivos = JSON.parse(resultados.querySelector("#descargas").textContent);
  const archivo = archivos[boton.dataset.formato];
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
