# Marca de las entidades (iconos y colores)

Material aportado por el usuario el 8/12/2026 para uso personal.

## Qué hay aquí

- `entidades_marca.json`: nombre visible, abreviatura, forma (escudo o círculo), colores y URLs de los escudos oficiales de cada entidad. El Alavés se muestra como «Alavés».
- `svg/`: insignias propias en SVG (monogramas con los colores de cada entidad). Funcionan sin conexión y son el respaldo si un escudo no se puede descargar.

## Reglas para la app (fase 4)

1. **Escudos oficiales (Real Madrid, Alavés, Baskonia):** no se guardan en este repositorio, que es público. La app los descarga en el móvil la primera vez, desde `escudo_urls` en orden, y los guarda en caché en `filesDir`. Si ninguna URL responde, usa el SVG de `svg/` (convertido a VectorDrawable en `res/drawable`).
2. **Carlos Alcaraz:** siempre su monograma `svg/carlos_alcaraz.svg`, sin fotografía.
3. **Presentación:** los escudos van en un contenedor cuadrado (40 dp en listas, 56 dp en cabeceras) con el margen interno de `margen` y sin recortar. La insignia de Alcaraz es circular, con anillo de `color_anillo`.
4. **Colores:** `colores.primary` es el acento de la entidad en su chip de filtro y en el borde de «Ahora»; `colores.surface_dark` es el tinte sutil de la tarjeta en modo oscuro. El resto del tema sale de la semilla general de la app.
5. Junto al icono aparece siempre el nombre visible de `nombre`.
