# Licencia de los recursos (assets)

Los recursos propios del proyecto Luminimals (fanmade de Invizimals) —modelos 3D (`criaturas/propias/*.glb`), texturas,
retratos (`retratos/`), efectos (`*.rayos.json`), sonidos de las criaturas (`*.sonidos/`),
efectos de sonido (`sfx/`) y `musica/prado.wav`— se publican bajo
**Creative Commons Atribución-NoComercial-CompartirIgual 4.0 Internacional (CC BY-NC-SA 4.0)**:
https://creativecommons.org/licenses/by-nc-sa/4.0/deed.es

Puedes copiarlos, adaptarlos y compartirlos siempre que:
- **cites** "Luminimals — https://github.com/Gattex11/luminimals" (y digas si los has cambiado),
- **no los uses con fines comerciales** (ni venderlos, ni meterlos en un juego o producto de pago),
- **compartas lo que hagas con ellos bajo esta misma licencia**.

Hasta el 12/12/2026 estos recursos se publicaban bajo CC BY 4.0: las copias obtenidas antes de esa fecha
conservan aquella licencia; todo lo publicado desde entonces es CC BY-NC-SA 4.0.

Notas:
- Los modelos base se generaron con IA (Tripo) y después se reelaboraron (simetría, rig,
  animaciones, texturas) con los scripts de `herramientas/blender/`.
- Algunos sonidos parten de clips CC0 de Freesound, transformados.
- El código (GDScript y Python) tiene licencia **GNU GPL v3 o posterior** (ver `LICENSE`).
- El mapa de tierra/mar del planeta (`mapa/tierra.png`) se genera con `herramientas/mapa_tierra.py`
  a partir de **Natural Earth** (ne_50m_land, dominio público, https://www.naturalearthdata.com).
- Los efectos `sfx/aro.wav`, `sfx/fallo.wav` y `sfx/submarino.wav` se sintetizan con
  `herramientas/audio/sinte_agua.py`.
- La fuente **Exo 2** (`fuentes/Exo2-Italic.ttf`) es de The Exo 2 Project Authors, con licencia
  **SIL Open Font License 1.1** (ver `fuentes/OFL.txt`); se descargó de Google Fonts.

## Medios generados con herramientas de IA

La música (`musica/*.mp3`), la voz "You won!", el vídeo (`intro/intro.ogv`), el
fondo del menú (`intro/fondo_menu.jpg`) y algún sonido puntual se crearon con herramientas de
IA generativa (Artlist / Seedance y similares). Se incluyen para que el juego funcione completo;
quedan **fuera de la licencia CC BY-NC-SA 4.0** y su uso está sujeto a las condiciones de esas
herramientas. Si los reutilizas fuera de este proyecto, revisa esas condiciones o sustitúyelos.
