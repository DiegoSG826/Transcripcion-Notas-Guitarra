function desplazarConCursor(visor, posicion) {
  // La posición viene del audio en cada cuadro. La vista avanza junto al cursor.
  const ancho = visor.clientWidth;
  const maximo = Math.max(0, visor.scrollWidth - ancho);
  const destino = Math.min(maximo, Math.max(0, posicion - ancho * 0.6));
  if (Math.abs(visor.scrollLeft - destino) >= 0.5) visor.scrollLeft = destino;
}
