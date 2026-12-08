# Luminimals · Guion de la intro (v2)

> Basado en [HISTORIA.md](HISTORIA.md). Duración objetivo: **~60 s**, 16:9.
> Narra **Víctor**, hablándote a ti (el jugador). Frases **cortas y sencillas** para que la voz las pronuncie bien.

## 🎙️ La voz

- La narración se genera **aparte** (voz sintética), no dentro de los clips de vídeo: así podemos repetir solo la frase que salga mal y controlar la pronunciación.
- Palabra delicada: **Luminimals** → pronunciación *Lu-mi-ní-mals*. Probar esa frase la primera.
- Los clips se generan **sin diálogo**; solo ambiente (zumbido eléctrico, calle, viento).

## 🎬 Planos

| # | Seg. | Plano | Narración (Víctor) |
|---|------|-------|--------------------|
| 1 | 0–4 | **Ciudad de noche.** Vista aérea; las luces se apagan barrio a barrio, de lejos hacia la cámara. Zumbido eléctrico que se corta. | *"Primero fueron los apagones."* |
| 2 | 4–9 | **Montaña al atardecer.** Víctor y Nora de excursión entre rocas. Un destello blanco enorme sale de una grieta en la roca; Nora lo señala, Víctor se protege los ojos. | *"Luego, mi hermana y yo encontramos algo en la montaña."* |
| 3 | 9–14 | **Primer plano del dispositivo** en las manos de Víctor: un aparato extraño, chamuscado, con grietas que brillan y parpadean. | *"Medio roto. Pero seguía brillando."* |
| 4 | 14–19 | **Laboratorio de noche.** Irene examina el dispositivo con herramientas y una lupa con luz; Nora, con su bata, mira subida a un taburete, alucinando. | *"Se lo llevamos a Irene. Y así nació el visor."* |
| 5 | 19–24 | **POV.** Tus manos reciben el visor (con el logo); lo levantas hacia la cara. | *"Ahora es tuyo."* |
| 6 | 24–30 | **POV a través del visor.** Una calle al anochecer, a oscuras por un apagón: de golpe aparecen cientos de chispas de luz flotando por todas partes. | *"Míralo bien. Están por todas partes."* |
| 7 | 30–35 | **Lightdrog** aparece delante de ti: pequeño, eléctrico, asustado; chisporrotea y se acerca con curiosidad. | *"Los llamamos Luminimals."* |
| 8 | 35–38 | **La furgo de FujinCorp** aparcada frente al cole, a la sombra, luces rojas encendidas. La música se corta; queda un zumbido grave. | — |
| 9 | 38–41 | **Los guantes blancos** teclean en el portátil; en el mapa parpadea un punto rojo. | — |
| 10 | 41–45 | **Nora sale del cole**, feliz, sin enterarse de nada. | — |
| 11 | 45–51 | **Laboratorio.** Víctor se gira hacia la cámara con su sonrisa enorme; Nora asoma detrás de él, Irene al fondo levanta la vista. | *"Bienvenido al equipo."* |
| 12 | 51–56 | **Logo de LUMINIMALS** con un estallido de luz. | — |
| 13 | 56–58 | **Remate:** pantalla negra… el punto rojo parpadea una vez. *Bip.* Negro. | — |

### Reglas del montaje
- Los planos **8, 9 y 10 van siempre separados**: nunca en un mismo plano a Nora vigilada. El montaje (furgo → guantes → Nora) cuenta la historia solo.
- A FujinCorp **nunca se le ve la cara**.
- El plano 13 se hace en montaje (reutiliza el punto rojo del plano 9), sin generar nada.

## 🖼️ Imágenes de partida (fotograma inicial de cada clip)

| # | Imagen | Estado |
|---|--------|--------|
| 1 | Ciudad de noche | ✅ `09_p01_ciudad_apagon.png` |
| 2 | Víctor y Nora en la montaña | ✅ `09_p02_montana_hallazgo.png` (Nora aún sin bata) |
| 3 | El dispositivo chamuscado | ✅ `09_p03_dispositivo.png` (diseño oficial del dispositivo) |
| 4 | Irene y Nora en el laboratorio | ✅ `09_p04_laboratorio_irene_nora.png` |
| 5 | POV con el visor | ✅ `04_visor_logo.png` |
| 6 | Calle con chispas | ✅ `09_p06_calle_chispas.png` |
| 7 | Lightdrog | ✅ `03_lightdrog_realista.png` |
| 8 | Furgo frente al cole | ✅ `08a_escena_furgo_cole.png` |
| 9 | Guantes y portátil | ✅ `08b_escena_guantes_portatil.png` |
| 10 | Nora sale del cole | ✅ `08c_escena_nora_sale_cole.png` |
| 11 | Víctor, Nora e Irene en el laboratorio | ✅ `09_p11_bienvenido.png` |
| 12 | Logo | ✅ `docs/logo.png` |

Imágenes en `D:\INVIZIMALS_RESURRECTION\intro_v2_personajes\`. Cada imagen nueva cuesta ~2 créditos (6 imágenes ≈ 12 créditos).

## 💰 Presupuesto (Higgsfield, plan Starter)

Precio por clip de 5 s (consultado el 2026-12-08):
- **Seedance 2.0 Mini**: 5 créditos — para planos sencillos.
- **Seedance 2.0 Fast** (720p): 12,5 créditos — para planos con personajes.
- Seedance 2.5 Flash: 25 créditos — demasiado caro para esto.

Propuesta: **Mini** para los planos 1, 8, 9 y 12 (≈ 20 créditos) y **Fast** para 2, 3, 4, 5, 6, 7, 10 y 11 (≈ 100 créditos).
**Total ≈ 120 créditos** de vídeo + ≈ 12 de imágenes, con margen para repetir algún plano (quedaban ~244).

## ⚠️ Pendiente

- Montaje final: ffmpeg no está instalado. Opciones: instalarlo, o montar en el editor de Higgsfield.
- Música: el tema principal (Jungle Battle) o una pista nueva para la intro.
- ¿Escena de 1859 al principio? De momento fuera; se guarda para más adelante.
