const formulario = document.querySelector("#carga");
const entrada = document.querySelector("#wav");
const transcribir = document.querySelector("#transcribir");
const estado = document.querySelector("#estado");

entrada.addEventListener("change", () => {
  const archivo = entrada.files[0];
  if (!archivo) return;

  document.querySelector("#nombre-archivo").textContent = archivo.name;
  document.querySelector("#duracion-archivo").textContent = "";
  document.querySelector("#archivo").hidden = false;
  document.querySelector("#resultados").hidden = true;
  document.querySelector("#sin-resultado").hidden = false;
  const error = document.querySelector(".error");
  if (error) error.hidden = true;
  estado.hidden = true;
});

formulario.addEventListener("submit", () => {
  transcribir.disabled = true;
  estado.textContent = "Procesando WAV…";
  estado.classList.add("procesando");
  estado.hidden = false;
});

window.addEventListener("pageshow", (evento) => {
  if (evento.persisted && transcribir.disabled) {
    transcribir.disabled = false;
    estado.hidden = true;
  }
});

const datosDescargas = document.querySelector("#descargas");
if (datosDescargas) {
  const archivos = JSON.parse(datosDescargas.textContent);
  document.querySelectorAll("[data-formato]").forEach((boton) => {
    boton.addEventListener("click", () => {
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
  });
}
