const ALTO_PENTAGRAMA = 220;
const LINEA_INFERIOR = 134;
const ESPACIO_PENTAGRAMA = 13;
const ORIGEN_TIEMPO = 64;
const MARGEN_FINAL = 24;
const GRADO_DIATONICO = [0, 0, 1, 1, 2, 3, 3, 4, 4, 5, 5, 6];
const SOSTENIDOS = [1, 3, 6, 8, 10];
const SEGUNDOS_PENTAGRAMA = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 1 });

function alturaEscrita(midi) {
  // La guitarra suena una octava por debajo de la nota escrita. La línea inferior es Mi4 escrito.
  const escrito = midi + 12;
  return Math.floor(escrito / 12) * 7 + GRADO_DIATONICO[escrito % 12] - 37;
}

class Pentagrama {
  constructor(visor, eventos) {
    this.visor = visor;
    this.pista = visor.querySelector(".pista-pentagrama");
    this.canvas = visor.querySelector("canvas");
    this.ctx = this.canvas.getContext("2d");
    const estilos = getComputedStyle(visor);
    this.colores = {
      lineas: estilos.getPropertyValue("--lineas-pentagrama").trim(),
      principal: estilos.getPropertyValue("--primary").trim(),
      nota: estilos.getPropertyValue("--nota-pentagrama").trim(),
      secundario: estilos.getPropertyValue("--text-muted").trim(),
      cursor: estilos.getPropertyValue("--accent").trim(),
    };
    this.fuenteNumeros = estilos.getPropertyValue("--font-mono").trim();
    this.duracion = Number(visor.dataset.duracion);
    this.eventos = eventos.map(({ midi_note, onset_s, offset_s }) => ({
      inicio: onset_s,
      fin: offset_s,
      altura: alturaEscrita(midi_note),
      sostenido: SOSTENIDOS.includes(midi_note % 12),
    }));
    this.tiempo = null;
    this.alDesplazar = () => {
      if (this.visor.scrollLeft !== this.desplazamientoDibujado) this.dibujar();
    };
    this.observador = new ResizeObserver(() => this.ajustarTamano());
    this.observador.observe(visor);
    this.visor.addEventListener("scroll", this.alDesplazar, { passive: true });
    this.ajustarTamano();
  }

  cerrar() {
    this.observador.disconnect();
    this.visor.removeEventListener("scroll", this.alDesplazar);
  }

  ajustarTamano() {
    this.ancho = this.visor.clientWidth;
    if (!this.ancho) return;

    const anchoDisponible = this.ancho - ORIGEN_TIEMPO - MARGEN_FINAL;
    this.escala = Math.max(250, anchoDisponible / this.duracion);
    this.pista.style.width = `${Math.ceil(ORIGEN_TIEMPO + this.escala * this.duracion + MARGEN_FINAL)}px`;
    const densidad = window.devicePixelRatio || 1;
    this.canvas.width = Math.round(this.ancho * densidad);
    this.canvas.height = Math.round(ALTO_PENTAGRAMA * densidad);
    this.canvas.style.width = `${this.ancho}px`;
    this.canvas.style.height = `${ALTO_PENTAGRAMA}px`;
    this.ctx.setTransform(densidad, 0, 0, densidad, 0, 0);
    this.dibujar();
  }

  mostrarTiempo(tiempo) {
    if (!this.ancho) return;
    this.tiempo = Math.min(tiempo, this.duracion);
    desplazarConCursor(this.visor, this.xEnPantalla(this.tiempo) + this.visor.scrollLeft);
    this.dibujar();
  }

  xEnPantalla(segundos) {
    return ORIGEN_TIEMPO + segundos * this.escala - this.visor.scrollLeft;
  }

  trazar(x1, y1, x2, y2) {
    this.ctx.beginPath();
    this.ctx.moveTo(x1, y1);
    this.ctx.lineTo(x2, y2);
    this.ctx.stroke();
  }

  dibujar() {
    if (!this.ancho) return;

    this.desplazamientoDibujado = this.visor.scrollLeft;
    const ctx = this.ctx;
    ctx.clearRect(0, 0, this.ancho, ALTO_PENTAGRAMA);
    ctx.lineWidth = 1;
    ctx.strokeStyle = this.colores.lineas;
    for (let linea = 0; linea < 5; linea++) {
      const y = LINEA_INFERIOR - linea * ESPACIO_PENTAGRAMA;
      this.trazar(14, y, this.ancho - 14, y);
    }

    ctx.fillStyle = this.colores.nota;
    ctx.font = "55px 'Segoe UI Symbol', 'Noto Music', 'Apple Symbols', serif";
    ctx.fillText("𝄞", 14, LINEA_INFERIOR - 2);
    ctx.font = `600 11px ${this.fuenteNumeros}`;
    ctx.fillText("8", 25, LINEA_INFERIOR + 25);

    const bordePista = ORIGEN_TIEMPO - 20;
    const inicio = (this.visor.scrollLeft - 20) / this.escala;
    const fin = (this.visor.scrollLeft + this.ancho - ORIGEN_TIEMPO + 13) / this.escala;
    ctx.save();
    ctx.beginPath();
    ctx.rect(bordePista, 0, this.ancho - bordePista, ALTO_PENTAGRAMA);
    ctx.clip();
    this.dibujarEscala(Math.max(0, inicio), Math.min(this.duracion, fin));
    if (this.tiempo !== null) {
      const x = this.xEnPantalla(this.tiempo);
      ctx.strokeStyle = this.colores.cursor;
      ctx.lineWidth = 2;
      this.trazar(x, 12, x, 191);
    }
    for (const nota of this.eventos) {
      if (nota.inicio > fin) break;
      if (nota.fin >= inicio) this.dibujarNota(nota);
    }
    ctx.restore();
  }

  dibujarEscala(inicio, fin) {
    const ctx = this.ctx;
    ctx.strokeStyle = this.colores.lineas;
    ctx.lineWidth = 1;
    ctx.fillStyle = this.colores.secundario;
    ctx.font = `12px ${this.fuenteNumeros}`;
    for (let segundo = Math.ceil(inicio * 2) / 2; segundo <= fin; segundo += 0.5) {
      const x = this.xEnPantalla(segundo);
      this.trazar(x, 194, x, 199);
      ctx.fillText(`${SEGUNDOS_PENTAGRAMA.format(segundo)} s`, x, 212);
    }
  }

  dibujarNota(nota) {
    const ctx = this.ctx;
    const x = this.xEnPantalla(nota.inicio);
    const y = LINEA_INFERIOR - nota.altura * ESPACIO_PENTAGRAMA / 2;
    const activa = this.tiempo !== null && nota.inicio <= this.tiempo && this.tiempo < nota.fin;
    ctx.lineWidth = 2;
    ctx.strokeStyle = activa ? this.colores.principal : this.colores.secundario;
    this.trazar(x, y, this.xEnPantalla(nota.fin), y);

    ctx.lineWidth = 1;
    ctx.strokeStyle = this.colores.secundario;
    for (let grado = -2; grado >= nota.altura; grado -= 2) {
      const auxiliar = LINEA_INFERIOR - grado * ESPACIO_PENTAGRAMA / 2;
      this.trazar(x - 9, auxiliar, x + 9, auxiliar);
    }
    for (let grado = 10; grado <= nota.altura; grado += 2) {
      const auxiliar = LINEA_INFERIOR - grado * ESPACIO_PENTAGRAMA / 2;
      this.trazar(x - 9, auxiliar, x + 9, auxiliar);
    }

    ctx.fillStyle = this.colores.nota;
    ctx.beginPath();
    ctx.ellipse(x, y, 6.4, 4.4, -0.35, 0, 2 * Math.PI);
    ctx.fill();
    if (nota.sostenido) {
      ctx.font = "17px 'Segoe UI Symbol', system-ui";
      ctx.fillText("♯", x - 17, y + 6);
    }
  }
}
