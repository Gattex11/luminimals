# 🤝 Cómo contribuir a Luminimals (Invizimals Fanmade)

¡Gracias por pasarte! Este es un proyecto pequeño y abierto: no hace falta ser experto para ayudar.

## Formas de ayudar

- 🐛 **Avisar de errores**: abre un *issue* con qué pasó, qué esperabas y, si puedes, una captura.
- 💡 **Proponer ideas**: mecánicas, criaturas, zonas de caza… abre un *issue* con la etiqueta de idea.
- 🎮 **Jugar y opinar**: sobre todo del equilibrio del combate (energía, costes, daño). Todo está en `scripts/datos_combate.gd` y `NOTAS_DISENO.md`.
- 🐉 **Crear criaturas**: modelo + animaciones + efectos + sonidos (ver abajo).
- 🎵 **Música y sonidos con licencia abierta** (CC0 / CC BY): nos faltan pistas propias.
- 🌍 **Traducciones**: el juego está en español; el inglés sería el siguiente.

## Pasos para un Pull Request

1. Haz un **fork** y crea una rama: `git checkout -b mi-mejora`.
2. Abre el proyecto con **Godot 4.7** y comprueba que el juego arranca y que lo que tocas funciona.
3. Haz *commits* pequeños con mensajes claros.
4. Abre el **Pull Request** explicando qué cambia y por qué (con capturas si es algo visual).

## Estilo

- Código y comentarios en **español** (de momento), nombres descriptivos.
- Si cambias una regla de juego, apúntala en `NOTAS_DISENO.md` explicando el porqué.
- Los números de equilibrio van en `scripts/datos_combate.gd` (o como constantes con comentario).

## Añadir tu propia criatura

Mira `criaturas/propias/LEEME.txt`: un `.glb` con sus *Actions* exportadas, un `.rayos.json` opcional para los efectos y una carpeta `.sonidos/` con `eventos.json`. Las herramientas de `herramientas/blender/` ayudan a rigear y animar cuadrúpedos.

## Muy importante: solo contenido propio o con licencia abierta

No subas modelos, texturas, sonidos ni música **extraídos de los juegos de Invizimals ni de ningún otro juego comercial** ni nada cuya licencia no permita compartirlo. Todo lo que aportes se publicará bajo las licencias del proyecto (**GPL v3 o posterior** para código, **CC BY-NC-SA 4.0** para recursos). Al abrir un Pull Request aceptas publicar tu aporte con esas licencias y que el autor del proyecto pueda publicarlo también con versiones posteriores de ellas.

¡Gracias! ⚡
