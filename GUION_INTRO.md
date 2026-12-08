# Luminimals · Guion de la intro (v2)

> Basado en [HISTORIA.md](HISTORIA.md). Duración objetivo: **~65 s**, 16:9.
> Te hablan a ti (el jugador, alumno de Irene) **en cámara**: **Irene** te mete en el secreto y **Víctor** te cuenta cómo empezó todo. Frases **cortas y sencillas** para que el modelo de vídeo las pronuncie bien.

## 🎙️ La voz

- **Las voces salen del propio vídeo**, como en la intro original: cada clip se genera con audio y el personaje habla **en cámara**, con labios sincronizados.
  - Probamos antes voces sintéticas aparte (Higgsfield, Artlist): todas sonaban a inglés o robóticas. Clonar la voz de Irene no se puede con el plan Starter.
- **Nada de voz en off:** cada frase la dice alguien que **sale en el plano**. Los planos de recuerdo (montaña, dispositivo) se cuentan con imagen y sonido.
- Cómo pedirlo en el prompt de vídeo: *"speaks in Spanish with a natural Castilian Spain accent, clear lip-sync: «…»"* + la descripción de la voz:
  - **Irene:** voz de mujer adulta, serena y cálida.
  - **Víctor:** voz de chico joven (23), enérgico y cercano.
- Palabra delicada: **Luminimals** → *Lu-mi-ní-mals*. En el prompt añadir *(pronounced loo-mee-NEE-mahls)*.
- **Un clip con voz cada vez:** se genera, se escucha y, si la voz desentona con los anteriores, se repite solo ese plano.
- Los clips sin diálogo se piden con *"no dialogue"* y solo ambiente (zumbido eléctrico, calle, viento).

## 🎬 Planos

| # | Seg. | Plano | Quién habla (en cámara) |
|---|------|-------|-----------|
| 1 | 0–4 | **Ciudad de noche.** Vista aérea; las luces se apagan barrio a barrio, de lejos hacia la cámara. Zumbido eléctrico que se corta. | — *(solo sonido)* |
| 1b | 4–9 | **Aula vacía, al acabar la clase (POV).** Pizarra con fórmulas, sillas recogidas. Irene se acerca a ti con su bata y una mirada seria pero cálida. | **Irene:** *"Eres mi mejor alumno. Necesito tu ayuda… y que guardes un secreto."* |
| 1c | 9–14 | 🆕 **Laboratorio, plano medio de Víctor** hablándote a cámara, con su ropa de deporte y el logo. Entusiasmado, gesticula. | **Víctor:** *"Lo encontramos mi hermana y yo, en la montaña. Estaba roto… pero seguía brillando."* |
| 2 | 14–18 | **Recuerdo · Montaña al atardecer.** Víctor y Nora de excursión entre rocas. Un destello blanco enorme sale de una grieta en la roca; Nora lo señala, Víctor se protege los ojos. | **Nora** (en la escena): *"¡Víctor, mira!"* |
| 3 | 18–22 | **Recuerdo · Primer plano del dispositivo** en las manos de Víctor: un aparato extraño, chamuscado, con grietas que brillan y parpadean. | — *(chisporroteo)* |
| 4 | 22–27 | **Laboratorio de Irene, de noche.** Irene examina el dispositivo con herramientas y una lupa con luz; Nora, con su bata, mira subida a un taburete, alucinando. La pantalla se enciende. | **Irene** (para sí, sonriendo): *"Ya está… funciona."* |
| 5 | 27–32 | **POV.** Irene, delante de ti, te pone el visor (con el logo) en las manos. | **Irene:** *"Confío en ti. Ahora es tuyo."* |
| 6 | 32–38 | **Calle al anochecer, a oscuras por un apagón.** Víctor a tu lado, señalando: de golpe aparecen cientos de chispas de luz flotando por todas partes. | **Víctor:** *"Míralo bien. No sabemos qué son… Los llamamos Luminimals."* |
| 7 | 38–42 | **Tu primera caza (POV).** Sujetas el visor; en la pantalla, la mira se fija en **Lightdrog**, que chisporrotea en la calle, asustado y curioso. Víctor, agachado a tu lado, señala la pantalla y te explica qué hacer. | **Víctor:** *"Apúntale con el visor… ¡ahora!"* → Lightdrog se deshace en **un haz de luz** que se mete en el visor: **capturado**. |
| 8 | 42–45 | **La furgo de FujinCorp** aparcada frente al cole, a la sombra, luces rojas encendidas. La música se corta; queda un zumbido grave. | — |
| 9 | 45–48 | **Los guantes blancos** teclean en el portátil; en el mapa parpadea un punto rojo. | — |
| 10 | 48–52 | **Nora sale del cole**, feliz, sin enterarse de nada. | — |
| 11 | 52–58 | **Laboratorio.** Víctor se gira hacia la cámara con su sonrisa enorme; Nora asoma detrás de él, Irene al fondo levanta la vista. | **Víctor:** *"Si Irene confía en ti, nosotros también. Bienvenido al equipo."* |
| 12 | 58–63 | **Logo de LUMINIMALS** con un estallido de luz. | — |
| 13 | 63–65 | **Remate:** pantalla negra… el punto rojo parpadea una vez. *Bip.* Negro. | — |

### Reglas del montaje
- Los planos **8, 9 y 10 van siempre separados**: nunca en un mismo plano a Nora vigilada. El montaje (furgo → guantes → Nora) cuenta la historia solo.
- A FujinCorp **nunca se le ve la cara**.
- El plano 13 se hace en montaje (reutiliza el punto rojo del plano 9), sin generar nada.

## 🖼️ Imágenes de partida (fotograma inicial de cada clip)

| # | Imagen | Estado |
|---|--------|--------|
| 1 | Ciudad de noche | ✅ `09_p01_ciudad_apagon.png` |
| 1b | Irene en el aula vacía (POV) | ✅ `09_p01b_aula_irene.png` |
| 1c | Víctor en el laboratorio, plano medio a cámara | ✅ `09_p01c_victor_lab_camara.png` |
| 2 | Víctor y Nora en la montaña | ✅ `09_p02_montana_hallazgo.png` (Nora aún sin bata) |
| 3 | El dispositivo chamuscado | ✅ `09_p03_dispositivo.png` (diseño oficial del dispositivo) |
| 4 | Irene y Nora en el laboratorio | ✅ `09_p04_laboratorio_irene_nora.png` |
| 5 | POV: Irene te da el visor (ella en cuadro) | ✅ `09_p05_irene_te_da_visor.png` |
| 6 | Calle con chispas **y Víctor a tu lado** | ✅ `09_p06_calle_chispas_victor.png` |
| 7 | Tu primera caza: visor apuntando a Lightdrog y Víctor explicándote | ✅ `09_p07_cazando_lightdrog.png` |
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

Propuesta: **Mini** para los planos 1, 8, 9 y 12 (≈ 20 créditos) y **Fast** para 1b, 1c, 2, 3, 4, 5, 6, 7, 10 y 11 (≈ 125 créditos). Los planos con voz van en Fast, que sincroniza mejor los labios.
**Total ≈ 145 créditos** de vídeo (las 4 imágenes nuevas ya están hechas, 8 créditos), con margen para repetir algún plano con voz (quedan ~229).

**Orden de trabajo:** primero el plano **1b** (Irene) como prueba de voz. Si la voz convence, seguimos plano a plano; nunca se lanzan todos de golpe.

## 🎞️ Clips generados (2026-12-08)

En `D:\INVIZIMALS_RESURRECTION\intro_v2_personajes\clips\`. Todos con audio nativo; las frases de Irene, con su voz de la intro original como referencia (`intro_video/a1.wav`).

| # | Archivo | Modelo | Créditos |
|---|---------|--------|----------|
| 1 | `p01_ciudad_apagon.mp4` | Mini 5 s | 5 |
| 1b | `p01b_irene_aula.mp4` | Fast 6 s | 15 |
| 1c | `p01c_victor_lab.mp4` | Fast 6 s | 15 |
| 2 | `p02_montana.mp4` | Fast 5 s | 12,5 |
| 3 | `p03_dispositivo.mp4` | Mini 4 s | 4 |
| 4 | `p04_irene_repara.mp4` | Fast 5 s | 12,5 |
| 5 | `p05_irene_visor.mp4` | Fast 5 s | 12,5 |
| 6 | `p06_calle_victor.mp4` | Fast 6 s | 15 |
| 7 | `p07_caza_lightdrog.mp4` (v2: lo captura en forma de luz) | Fast 7 s | 17,5 |
| — | Repetidos: 6 (pronunciación de "Luminimals"), 7 (cambiaba de forma, "despacio" mal dicho) y 11 (v1 "Erene", v2 "Irrrene"). Las tomas malas están en `clips/descartados/` | Fast | 62,5 |
| 8 | `p08_furgo.mp4` | Mini 4 s | 4 |
| 9 | `p09_guantes.mp4` | Mini 4 s | 4 |
| 10 | `p10_nora_cole.mp4` | Fast 4 s | 10 |
| 11 | `p11_bienvenido.mp4` (v3: "Irene" con la R suave, como en "pero") | Fast 6 s | 15 |
| 12 | ❌ Logo: el generador lo rechazó por derechos de autor. Se hará en el montaje con la imagen fija del logo (zoom + destello). | — | 0 |

**Total: 157 créditos** (142 + la tercera toma del 11). Quedan ~16.

## 🔁 Rehacer la intro original de Artlist (cuando se renueven los créditos, 18-dic)
Los clips 1 y 3 de `intro_video/` tienen fallos de pronunciación. Mismo modelo (Seedance 2.0 Mini, 12 s, con audio) y misma imagen de Irene. Unos 1.440 créditos de Artlist por clip.
- **Clip 1** (dice "visar" y "Ariran Soler"): *"Si estás viendo esto, el visor ya te ha elegido. Soy la doctora Irene Soler, y llevo once años persiguiendo algo que nadie más puede ver."*
- **Clip 2** ✅ sin fallos.
- **Clip 3** (dice "evoluna"): *"Para cazarla tendrás que encontrarla con el visor, vencerla en combate y recoger cada chispa que suelte. Y cuidado: cuanto más lucha, más evoluciona. Cuento contigo."*
- Truco de pronunciación que funcionó en el plano 11: escribir la palabra normal y explicar cómo suena, sin separarla en sílabas.

## ⚠️ Pendiente

- Montaje final: ffmpeg no está instalado. Opciones: instalarlo, o montar en el editor de Higgsfield.
- Música: el tema principal (Jungle Battle) o una pista nueva para la intro.
- ¿Escena de 1859 al principio? De momento fuera; se guarda para más adelante.
