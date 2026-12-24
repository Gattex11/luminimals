<p align="center">
  <img src="docs/logo.png" alt="Luminimals" width="720">
</p>

# ⚡ Luminimals — Invizimals Fanmade

**Luminimals** es un **fanmade de [Invizimals](https://es.wikipedia.org/wiki/Invizimals)**, la saga de PSP/PS Vita de cazar criaturas invisibles con la cámara y combatir con ellas. Está hecho por fans, desde cero, con **Godot 4** y un *pipeline* de **Blender** escrito en Python: criaturas, historia, música y mecánicas **propias**, con el espíritu de los Invizimals de siempre.

¿Buscas un **juego fanmade de Invizimals**, un **remake/homenaje de Invizimals** o un proyecto donde **contribuir**? **Estás en el sitio correcto** 🙌

> 🇬🇧 ***Luminimals** is an **Invizimals fan game** (fanmade) — an unofficial, non-profit homage to the PSP/PS Vita creature-hunting series, built from scratch with Godot 4 and a Python-driven Blender pipeline, with original creatures, story and mechanics. Looking for an Invizimals fan project to play or contribute to? Welcome! The project is in Spanish for now — issues and PRs in English are welcome too.*

> ⚠️ **Proyecto no oficial.** Luminimals es un fanmade sin ánimo de lucro: **no está afiliado ni respaldado** por Sony Interactive Entertainment, Novarama ni por los titulares de la marca *Invizimals*, que pertenece a sus respectivos propietarios. **No incluye ni distribuye ningún contenido de los juegos originales** (modelos, texturas, sonidos, música ni código): todo lo que hay aquí está hecho para este proyecto.

Es mi **primer proyecto abierto**: si te apetece hacer un fork, proponer ideas, arreglar algo o añadir tu propia criatura, **¡bienvenidísimo!** 🙌

![Menú de inicio con el logo de Luminimals](docs/capturas/menu.jpg)

![Combate: el Lightdrog Max cae encima del rival con el Salto relámpago](docs/capturas/combate_salto_relampago.jpg)

---

## 🐉 El primer Luminimal: Lightdrog

Un dragón-perro eléctrico con **tres fases de evolución**:

| Fase | Nombre | Cómo es |
|---|---|---|
| 1 | **Lightdrog Pup** | Cachorro juguetón y algo asustadizo: a veces sus propias descargas le pillan por sorpresa. |
| 2 | **Lightdrog Colt** | Fiero y arrogante: invoca el rayo sobre sí mismo y se ríe de sus rivales. |
| 3 | **Lightdrog Max** | Una bestia colosal con una maza de pinchos en la cola y un aura de tormenta. |

Cada fase tiene su modelo 3D rigeado, **12 animaciones** (andar, 4 ataques, escudo, esquiva, victoria, derrota, *idle action*…), sonidos propios, venas que brillan con energía que fluye y escamas con relieve.

![Bestiario con la ficha de combate](docs/capturas/bestiario_ficha.jpg)

### 🐟 Skylance (tipo agua)

Un pez volador con pico de lanza y alas gigantes. El **Skylance Pup**, el **Skylance Colt** y el **Skylance Max** ya tienen *rig* con alas y aletas, sus **12 animaciones** en versión voladora (embestida con el pico, coletazo, chorro de agua, ola...) y sonidos de agua (el Colt, además, con el interior de la boca rehecho). El Pup **se captura en el capítulo 2** (Arrecife de Belice) y luego **combate** con sus propios ataques de agua.

### 🔺 Pharadrax (Tierra)

Una cría de cocodrilo del desierto con un casco dorado en forma de pirámide, y el primer Luminimal **a dos patas**. El **Pharadrax Pup** ya tiene *rig*, sus **12 animaciones** y ataques propios: Cabezazo piramidal, Tormenta de arena, Mordisco del Nilo y Peonza faraónica. Al ganar un combate evoluciona a **Pharadrax Colt**, con una pirámide de oro en cada puño, y después a **Pharadrax Max**, un gigante de hocico largo. Se captura en las **Pirámides de Guiza** (Egipto), que aparecen en el mapa **al ganar el primer torneo**, superando una prueba de memoria. Con la Runa Oscura rompe el casco y se convierte en **Pharadrax Oscuro**, un dragón de púas doradas. Los bocetos están en [`bocetos/pharadrax`](bocetos/pharadrax/).

### 🔥 Phantire (Fuego)

Un lagarto de lava con una **crin de llamas animada** que le recorre el lomo y la cola. **Phantire Pup**, **Phantire Colt** y **Phantire Max** tienen *rig*, sus **12 animaciones**, grietas de magma que se encienden al atacar y ataques propios: Zarpazo volcánico, Aliento de fuego, Mordisco ardiente y Meteoro. Se captura **dentro del volcán Erta Ale** (Etiopía), que aparece en el mapa **al capturar al Pharadrax**: con él sobre una plataforma en mitad del lago de lava, hay que esquivar tres oleadas de rocas volcánicas. Con la Runa Oscura se convierte en **Phantire Oscuro**, cubierto de cristales y con llamas moradas. Los bocetos están en [`bocetos/phantire`](bocetos/phantire/).

### 🌑 Las formas oscuras

Al ganar el **primer torneo** consigues la **Runa Oscura**. En el bestiario puedes usarla con tu **Lightdrog Max**, tu **Skylance Max**, tu **Isopod Max**, tu **Pharadrax Max** o tu **Phantire Max**: la runa baja sobre él, se clava, y la criatura se transforma en su forma oscura. **Es para siempre.** Cada vez que vuelves a ganar el torneo te llevas otra runa, así que puedes oscurecer a todos tus Max.

Los oscuros son **más fuertes** (+20 % de vida y de daño, más energía y más recarga) y tienen modelo, texturas y efectos propios:

- **Lightdrog Oscuro** (Eléctrico · Sombra): piel negra como el carbón, huesos por fuera a modo de armadura y energía azul que le brota de los ojos y le recorre el lomo.
- **Skylance Oscuro** (Agua · Sombra): un pez mecánico con armadura naranja, alas de cuchilla violetas y una cadena al cuello.
- **Isopod Oscuro** (Agua · Sombra): un escorpión-ciempiés de armadura azul con rayas de oro, dos pinzas como guadañas y un hacha doble en la punta de la cola.

![El Lightdrog Oscuro y el Skylance Oscuro en el bestiario](docs/capturas/oscuros_bestiario.jpg)

| La Runa Oscura se clava en el Lightdrog Max | Mazazo de cola del Lightdrog Oscuro |
|---|---|
| ![](docs/capturas/runa_oscura.jpg) | ![](docs/capturas/mazazo_cola.jpg) |

### 🎨 Colores propios (estilo resonante)

Cada Luminimal puede llevar **tu propio color**. En el bestiario, el panel **🎨 Color** tiene *Original*, nueve muestras rápidas (rojo, naranja, oro, lima, verde, turquesa, azul, violeta y rosa) y tres deslizadores: **tono**, **intensidad** y **brillo**. El color se elige por criatura y vale para todas sus formas (Pup, Colt, Max y la oscura). Se guarda en la partida y se ve en el pedestal, en los retratos de las fichas, en tus combates y al evolucionar.

No hacen falta máscaras ni UV nuevas: [`scripts/colores.gd`](scripts/colores.gd) busca el tono principal de la piel y, en la GPU, gira el tono de toda la textura para que ese color quede en el que elijas. Los píxeles casi grises (blancos, dientes, brillos) no se tocan, así que se conservan las sombras, los degradados y los detalles pintados.

![Skylance Max con su color propio: cuerpo rojo y aletas verdes](docs/capturas/color_skylance.jpg)

---

## 🎮 Qué se puede hacer ya

- **Menú de inicio** → *Iniciar juego*: una científica, la **Dra. Irene Soler**, te explica en vídeo cómo cazar criaturas eléctricas.
- **Mapa del mundo 3D**: la Tierra con sus continentes reales (datos de Natural Earth), con destinos de **historia** (dorados) y de **combate** (rojos) que se desbloquean al avanzar.
- **La caza del primer Lightdrog** (en primera persona, a través del *visor*):
  1. **Rastreo**: es invisible; sigue la señal y los pitidos y mantén el clic para escanearlo.
  2. **Debilitar**: dale descargas cuando brille en cian (¡CLIC AHORA!) y cúbrete cuando ataque.
  3. **Captura**: mantén el visor sobre él mientras forcejea.
  La primera caza tiene un **tutorial obligatorio** fase a fase.
- **Capítulo 2 · Arrecife de Belice**: la caza del **Skylance** bajo el agua. Lo rastreas entre las algas, sale disparado y lo persigues por un **recorrido de 12 aros de luz** (entre arcos de roca y, al final, saltando sobre las olas al atardecer). Cruza al menos 7 o se escapa; luego, captúralo.
- **Duelos** con 4 ataques por glifos, **escudo** y **esquiva perfecta** (con o sin aviso visual).
  - La **energía es un recurso precioso**: empiezas al máximo, se recarga despacio, y sin energía no puedes ni bloquear ni esquivar (la guardia se rompe).
  - *Regla de oro*: el golpeado no se recupera antes de que el atacante termine su ataque.
  - Al final: el derrotado se tambalea, cae (ragdoll), y solo entonces se celebra.
- **Chispas**: el rival las suelta al recibir golpes; se recogen pasando el ratón por encima.
- **Tienda**: las chispas compran **ataques especiales**. El primero es el **Terremoto**: sacude el ratón arriba y abajo para hacer temblar la arena mientras el rival espera.
- **Evolución**: cada victoria "algo está ocurriendo…" y tu criatura evoluciona en un prado al atardecer (Pup → Colt → Max). El Lightdrog se carga de rayos; el Skylance, de burbujas. Cada uno guarda su propia forma.
- **Bestiario**: pestañas Lightdrog / Skylance, tus criaturas en un pedestal (gíralas arrastrando), con **ficha de combate** (stats, ataques y tus especiales) y un **selector de color** para darle a cada una su propio color. Antes de cada pelea (p. ej. la Arena del mapa) pasas por aquí para **elegir con quién combatir**.

| Caza: rastreo | Caza: debilitar | Tienda |
|---|---|---|
| ![](docs/capturas/caza_rastreo.jpg) | ![](docs/capturas/caza_debilitar.jpg) | ![](docs/capturas/tienda.jpg) |

### Ataques (tabla en [`scripts/datos_combate.gd`](scripts/datos_combate.gd))

| Tecla | Lightdrog | Skylance | Energía | Daño | Idea |
|---|---|---|---|---|---|
| 1 | Mazazo de cola | Coletazo | 12 | 8 | Básico y barato |
| 2 | Latido eléctrico | Chorro a presión | 28 | 20 | Lento y telegrafiado: el que más rinde |
| 3 | Salto relámpago | Tajo de aletas | 45 | 20 | Pega como el 2 pero casi sin preparación: cuesta lo mismo que el más fuerte |
| 4 | Sobrecarga | Maremoto | 45 | 50 | Devastador, pero te deja seco |

Todas las decisiones de diseño (y por qué) están en [`NOTAS_DISENO.md`](NOTAS_DISENO.md).

---

## ▶️ Cómo jugar

1. Instala **[Godot 4.7](https://godotengine.org/)** (versión estándar, no hace falta .NET).
2. Clona el repositorio y abre la carpeta con Godot (*Import* → `project.godot`).
3. Pulsa **▶ Play**: arranca el menú de inicio.

**Controles**: ratón para todo · `1`-`4` ataques · `Espacio` escudo (tócalo justo antes del golpe para la esquiva perfecta) · `V` activa/desactiva el aviso de esquiva · `Esc` volver.

> ℹ️ La **música, la voz "You won!", el vídeo de la intro y el fondo del menú** se generaron con herramientas de IA (ver [`LICENSE-ASSETS.md`](LICENSE-ASSETS.md)).

---

## 🛠️ Cómo está hecho

```
visor_godot/
├── scripts/              # todo el juego en GDScript
│   ├── menu.gd  intro.gd  caza.gd  combate.gd  luchador.gd  evolucion.gd
│   ├── bestiario.gd  tienda.gd  datos_combate.gd  rayos.gd  ragdoll.gd …
├── criaturas/propias/    # nuestras criaturas: .glb + .rayos.json (efectos) + .sonidos/ (wav + eventos)
├── retratos/  sfx/  musica/  intro/
├── herramientas/
│   ├── blender/          # pipeline de modelado/rig/animación en Python para Blender 5
│   └── sonido/           # síntesis de voces y efectos (fuente-filtro) + preparación de sonidos CC0
└── NOTAS_DISENO.md       # reglas de diseño del juego
```

**Pipeline de una criatura** (scripts en `herramientas/blender/`):

1. **Modelo base** generado con IA (Tripo) → se prepara (escala, orientación).
2. **Simetría** de la malla (`malla_simetrica.py`), enderezado de cola (`cola_geodesica.py`), arreglo de dientes, cuernos y labios con distancias geodésicas.
3. **Rig** de cuadrúpedo + pesos (`*_rig.py`, `*_pesos_*.py`), cejas expresivas.
4. **Animaciones procedurales** (`anim_v2.py`): IK de patas, rebotes, anticipación… y `anim_aplicar.py` exporta el `.glb`.
5. **Textura**: escamas con relieve horneadas a mapa de normales (`escamas_relieve.py`), venas de energía (`venas_rayo.py`).
6. **Efectos** (`*.rayos.json`): rayos, aura, anillos, estallidos sincronizados con cada animación.
7. **Sonidos** sintetizados desde cero (`herramientas/sonido/voz.py`) + clips CC0.

Uso típico: `blender --background archivo.blend --python herramientas/blender/script.py -- argumentos` (cada script explica sus argumentos en la cabecera).

---

## 🧭 Hacia dónde vamos

- [ ] **Rivales variados** y una IA con personalidad (agresivo, defensivo, contraataque).
- [ ] **Nuevas líneas evolutivas** de otros tipos (fuego, agua, tierra…) y **ventajas de tipo**.
- [ ] Más zonas de caza y criaturas que aparecen según la hora o el lugar.
- [ ] **Captura con la cámara real** (realidad aumentada) como en los juegos que nos inspiran.
- [ ] Combates entre jugadores.
- [ ] Música y voces propias con licencia abierta.
- [ ] Traducción al inglés y *builds* para Windows/Linux/Android.

¿Tienes otra idea? ¡Abre un *issue*!

---

## 🤝 Contribuir

Toda ayuda es bienvenida: código, criaturas, animaciones, sonidos, música, ideas, traducciones o simplemente jugar y contar qué te parece. Lee [`CONTRIBUTING.md`](CONTRIBUTING.md) para empezar.

---

## 📜 Licencia y créditos

- **Código** (GDScript y Python): [GNU GPL v3 o posterior](LICENSE). Puedes usarlo y modificarlo, pero lo que hagas con él tiene que publicarse también con la GPL y citando el proyecto.
- **Criaturas, texturas, retratos y sonidos propios**: [CC BY-NC-SA 4.0](LICENSE-ASSETS.md). Cítalo, **sin uso comercial** y compartiendo igual.
- Copyright © 2026 DavidVilanova11 (Gattex11) y colaboradores del proyecto Luminimals. Luminimals es un fanmade sin ánimo de lucro: Invizimals es una marca de sus propietarios.
- **Música, voz, vídeo de la intro y fondo del menú**: generados con herramientas de IA; se incluyen para que el juego esté completo (detalles en [`LICENSE-ASSETS.md`](LICENSE-ASSETS.md)).
- Sonidos de partida: clips **CC0** de [Freesound](https://freesound.org/) (transformados).
- Hecho con [Godot Engine](https://godotengine.org/) y [Blender](https://www.blender.org/); modelos base generados con IA y reelaborados a mano y por script.

*Luminimals es un fanmade de Invizimals sin ánimo de lucro. Invizimals es una marca de sus respectivos propietarios; este proyecto no está afiliado ni respaldado por ellos y no incluye ni distribuye contenido de los juegos originales.*
