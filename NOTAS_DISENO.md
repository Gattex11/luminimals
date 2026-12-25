# Notas de diseño — Duelo de Lightdrog

Cómo se debe *sentir* el combate. Antes de cambiar el código del duelo
(`scripts/combate.gd`, `scripts/luchador.gd`), comprueba que se siguen cumpliendo estas reglas.

## Regla de oro: el golpe manda

- **Cuando un ataque conecta, el que lo recibe queda aturdido (hit-stun) COMO MÍNIMO hasta
  que el atacante termina su ataque y vuelve a su sitio.** Nunca puede actuar antes que quien
  le ha golpeado: ni atacar, ni levantar el escudo, ni esquivar.
- Si el rival estaba a mitad de su propio ataque, el golpe se lo **interrumpe**: ese ataque ya
  no conecta.
- La animación de encajar el golpe (`impact`) se estira o encoge para durar justo ese tiempo, así
  que nunca se ve al herido quieto esperando ni recuperándose antes de tiempo.
- No cuenta como golpe un ataque **bloqueado** (escudo) ni **esquivado** (esquiva perfecta): en
  esos casos no hay aturdimiento.
- Aturdimiento mínimo de 0,6 s aunque el ataque ya estuviera acabando.

## Recursos

- **Sin recarga (cooldown) en los ataques.** El límite es la **estamina**: cada ataque cuesta
  estamina y la estamina se regenera sola. Mientras el escudo está levantado no se regenera y
  además se gasta.
- **Vida**: 100. Al llegar a 0, animación `defeat` (se tambalea y se derrumba).
- Al terminar `defeat` el **cuerpo entero** pasa a **ragdoll** (`scripts/ragdoll.gd`): torso rígido,
  cuello+cabeza, cola y las cuatro patas caen por su peso (gravedad, suelo, codos/rodillas/cuello con
  ángulo máximo) y se asientan en ~1 s. Un tono muscular que se apaga en 1,6 s evita posturas imposibles.

## Ataques (solo glifos en pantalla, sin nombres ni emojis)

| Tecla | Tipo | Animación | Coste | Daño |
|---|---|---|---|---|
| 1 | Básico | `attack0` (mordisco) | 14 | 10 |
| 2 | Distancia | `ataque_latido` (rayo del pecho / boca) | 34 | 19 |
| 3 | Rápido | `ataque_pisoton` ×1,45 | 10 | 7 |
| 4 | Fuerte | `ataque_sobrecarga` | 65 | 30 |

- El daño entra en el instante del chasquido del mordisco o de la primera descarga de rayos.
- Los rayos del cielo caen **encima del rival**.
- **Sin cámara lenta** en ningún momento (ni en ataques fuertes ni en la esquiva perfecta).

### Tipos de golpe (cómo suena cada ataque al conectar)

Cada ataque lleva un **tipo de golpe** (`"golpe"` en `datos_combate.gd`, lista en `DatosCombate.GOLPES`). Al conectar, `combate.gd` (`_sonido_golpe`) toca una de las 3 variantes de su tipo, ya mezcladas, de la biblioteca `criaturas/golpes/golpe_<tipo>_N.wav`. Esa biblioteca la genera `herramientas/sonido/sfx_golpes.py`, todo sintetizado desde cero. Si el golpe entra, suena entero; si rompe la guardia, un poco más fuerte; si lo para el escudo, flojo; si lo esquivan, no suena. Cuanto más grande es el atacante, un pelín más grave. **Un ataque nuevo solo tiene que elegir su tipo.** Los sonidos del **cuerpo** (aletear, desenvainar las alas, el clac de pinzas, el chorro, el salpicón...) siguen en el `eventos.json` de cada criatura.

| Tipo | Suena a | Ataques |
|---|---|---|
| **Cortante** | zarpazo, pinzas, mordisco: siseo corto, un *shink* de filo y el crujido de la quitina que se raja | Ventosa (Isopod) |
| **Cuchilla** | hoja de metal: el tajo (chasquido, desgarro y la hoja zumbando) y un rascado metálico | Tajo de aletas (Skylance) |
| **Aplastante** | peso: bombo grave que cae de tono, crujido y cascotes | Pisotón, Mazazo de cola (Lightdrog) · Rodillo (Isopod) |
| **Eléctrico** | descarga: chispazo, arco que se corta a saltos y crepitar | Latido eléctrico, Salto relámpago, Sobrecarga (Lightdrog) |
| **Acuático** | agua: salpicón que cae de agudo a grave, golpe sordo y burbujas | Coletazo, Chorro a presión, Maremoto (Skylance) · Chorro de marea (Isopod) |
| **Tierra** | temblor: retumbo muy grave que vibra, rocas que se parten y gravilla | Bola sísmica (Isopod) |
| **Mordisco** | dientes: clac-CLAC de la mandíbula, crujido al apretar y un desgarro corto | (libre, para criaturas nuevas) |
| **Punzante** | aguijón, lanza, pico: silbido muy corto, un *tchk* seco que perfora y un golpe hueco | (libre) |
| **Fuego** | llamarada: *fwoosh* grave que ruge y brasas que chisporrotean | (libre) |
| **Hielo** | cristal: campanas brillantes, hielo que se agrieta y esquirlas | (libre) |
| **Veneno** | ácido: chapoteo viscoso, burbujeo espeso y un siseo corto | (libre) |
| **Sombra** | oscuridad: un golpe que crece al revés, zumbido grave que late y eco hueco | (libre: pensado para las formas oscuras) |
| **Viento** | ráfaga: soplido que barre de grave a agudo, silbido y golpe de aire | (libre) |

**Anticipación (los ataques se oyen venir)**: al empezar un ataque suena la **carga** de su tipo de golpe (`criaturas/golpes/carga_<tipo>.wav`, `herramientas/sonido/sfx_carga.py`): algo que se prepara y crece hasta su clímax, que cae **justo en el instante del golpe**, donde entra el impacto. Ejemplos: la hoja que se afila (cortante), el condensador que se carga (eléctrico), el remolino de agua (acuático), el suelo que empieza a temblar (tierra) o la oscuridad que se traga el aire (sombra). Todas duran 2,4 s; para un ataque más corto, `combate.gd` (`_sonido_carga`) la empieza a mitad para que el clímax siga cayendo en el golpe. La del **rival** suena más (`CARGA_DB`): es la que te avisa para cubrirte o esquivar sin tener que vigilarle. Si le cortan el ataque, la carga se desvanece.

**Volumen nivelado**: ningún ataque suena mucho más fuerte que otro. `herramientas/sonido/nivelar_eventos.py` mide, en cada animación de ataque de cada `eventos.json`, lo fuerte que suena cada evento (el tramo de 100 ms más fuerte del `.wav` más su volumen) y desplaza todos los volúmenes de esa animación para que el más fuerte quede en **−4 dB**. Respeta la mezcla interna del ataque, pero los truenos del Lightdrog ya no van 15 dB por encima del agua y las cuchillas. Hay que volver a pasarlo al añadir o cambiar sonidos de ataque. La biblioteca de impactos se guarda toda al mismo volumen (−10,7 dB) y `combate.gd` la toca a `GOLPE_DB` (+5 dB).

## Defensa

- **Escudo de energía**: mantener Espacio o el botón redondo. Bloquea el 70 % del daño.
  Animación `shield` y cúpula hexagonal eléctrica.
- **Esquiva perfecta**: tocar el escudo en los **0,3 s** antes del golpe. Animación `dodge`
  (corre hacia atrás y vuelve), invulnerable, devuelve 10 de estamina.
- Aviso en pantalla: anillo naranja que se cierra sobre el botón de escudo y bordes de pantalla;
  en la ventana justa, todo parpadea en cian.

## Interfaz

- Sin emojis dentro de la batalla. Solo glifos, números y textos cortos.
- El HUD del jugador va a la **derecha** (su Lightdrog está a la derecha de la pantalla) y el del
  rival a la **izquierda**.
- **Pantallas de consola** (mapa del mundo y catálogo): fondo morado con un resplandor naranja (los colores del
  menú) y anillos de HUD que giran, barra clara
  arriba con pestañas (Menú · Mapa del mundo · Catálogo · Tienda; la actual en amarillo, Q / E para la de al
  lado) y barra de atajos abajo. Todo dibujado en código (`consola_ui.gd`, `fondo_hud.gd`).
- **Mapa del mundo**: la Tierra es un **holograma** cian (sin luz, así no refleja nada): continentes con trama
  de puntos, costas que brillan, meridianos y paralelos, borde encendido y líneas de barrido. Destinos marcados con estrellas
  (el elegido, con su nombre en verde-amarillo) y flechas a los lados para pasar de uno a otro. Los destinos
  son **lugares reales**: Barcelona (el laboratorio), Puerto de Nueva York, Arrecife de Belice, Costa de
  Bretaña, Monte Everest, Coliseo de Roma y Desierto del Sáhara.
- **Catálogo**: rejilla de retratos de **cuerpo entero**, una columna por familia y una fila por forma
  (Pup · Colt · Max), con huecos «?» para las que faltan por descubrir. Las que no tienes salen como silueta.
  Las **formas oscuras** tienen su propia página (flechas / A D). Espacio amplía la ficha; Enter la abre en el
  bestiario (meta `ver_ficha`).

## Chispas (moneda)

- El rival suelta **chispas 3D** (`scripts/chispa3d.gd`): cristales dorados facetados de diseño propio, con
  núcleo que late y halo. Salen disparadas, rebotan y se quedan **flotando en la arena**.
- **Hay que recogerlas a mano**: basta con **pasar el ratón por encima** (sin clic), durante o después del
  combate. Vuelan al contador de arriba.
- Cantidad: más cuanto más daño haces (1 si te bloquea); al derrotarlo suelta 30. Los cristales grandes
  valen 2 o 3.
- Las que no recojas **se pierden al pedir la revancha**.
- Se guardan en `user://progreso.json` para la futura tienda.

## Música y voz

- **Menú de inicio**: `musica/calma.ogg` («Luz de tarde»), lo-fi tranquilo compuesto y sintetizado por `herramientas/sonido/musica_calma.py` (sin muestras de nadie; el bucle no tiene corte). Antes sonaba Jungle Battle, que cansaba.
- **De momento todas las batallas suenan con el tema principal** (`musica/jungla.mp3`, Jungle Battle): `TEMA_UNICO` en `scripts/combate.gd` manda sobre lo de abajo (ponlo a "" para volver a la música por lugar/ronda).
- Combate: `musica/combate.mp3` («Ancient vs», en bucle, -1 dB). Efectos -7 dB (rival -10 dB).
- **Al ganar**: se corta la música de combate, el locutor dice **"You won!"** (`musica/you_won.mp3`, voz IA
  generada con Artlist) y a los 0,9 s suena `musica/victoria.mp3` («¡Has Ganado!», una vez).
- Al perder: la música de combate baja a -10 dB. En la revancha vuelve la de combate.

- **Aviso de esquiva opcional**: el anillo del botón de escudo y el brillo de los bordes se pueden encender (botón abajo a la izquierda o tecla V; por defecto van APAGADOS; se recuerda en user://ajustes.json). La mecánica no cambia: la ventana de esquiva perfecta sigue siendo la misma, solo deja de verse.

## Inicio del juego y caza del primer Lightdrog
- **Menú de inicio** (`menu.tscn`, lo abre el .bat): *Iniciar juego* / *Nueva partida* (pide confirmar si hay progreso), *Continuar*, *Laboratorio*, *Salir*.
- **Nueva partida**: progreso a cero (`capturado: false`) → vídeo de la Dra. Soler → **caza** (`caza.tscn`) → Bestiario.
- **Caza en 3 fases**, en primera persona por el visor:
  1. **Rastreo**: el Lightdrog es invisible. Ratón para mirar; barras de señal + pitidos cada vez más rápidos. Con señal fuerte, mantener clic 1,4 s para escanearlo y que aparezca.
  2. **Debilitar**: salta de sitio y ataca. Clic sobre él solo cuando su anillo brilla en cian (3 descargas). Si ataca (bordes rojos), mantener ESPACIO; si no, el visor pierde 25 % de batería. Batería a 0 → se escapa y vuelta a rastrear.
  3. **Captura**: mantener el clic sobre él 3 s mientras forcejea (si te sales, el anillo baja).
- Al capturarlo: +25 chispas y `capturado: true`. Sin capturar, el Bestiario muestra todo bloqueado y el botón lleva a la caza.

## Tienda (chispas)
- Desde el Bestiario (botón «✦ Tienda»). Música: `musica/tienda.mp3`.
- Las chispas **no compran mejoras generales**: compran **ataques especiales**, que sirven para todas tus criaturas (catálogo en `datos_combate.gd` → `ESPECIALES`). De momento solo hay uno:
  - **Terremoto** (120 chispas, tecla T, uno por duelo): durante 3,5 s mueves el ratón ARRIBA y ABAJO; cada cambio de sentido tras recorrer ≥45 px es una sacudida, y 18 sacudidas dan el daño máximo (8 → 40). Mientras dura, el rival se queda aturdido encajando el temblor: no ataca, no se cubre ni esquiva, **espera a que acabes**. Solo se puede lanzar si tu criatura está libre y el rival no está a mitad de un ataque. Cada criatura tiembla a su manera (`anim_terremoto`; el Isopod salta en bola).
- Se guarda en `progreso.json`: `especiales` [id, …].
- **Primera caza = tutorial obligatorio**: al empezar cada fase (rastreo, debilitar, captura) sale una tarjeta con sus mecánicas y la caza queda en pausa. El botón «¡Entendido!» funciona desde el primer momento (clic, Enter o Espacio): quien ya lo sabe, lo salta. Al capturarlo se guarda `tutorial_caza: true` y las siguientes cazas ya no paran.
- **Ritmo del combate**: la energía se recarga a 6/s (antes 9/s) para unos duelos más pausados. Se ajusta en `luchador.gd` → `REGEN_BASE` (vale para todos los luchadores).
- **Energía**: todos los combates (y revanchas) empiezan con la energía AL MÁXIMO; luego se recarga despacio (6/s). Así el inicio es explosivo y después hay que dosificar.

## La energía es un recurso precioso
- Recarga **lenta: 3,5/s** (`REGEN_BASE`). Empiezas cada duelo con 100: el ataque fuerte (65) no se puede encadenar; tras usarlo tardas ~19 s en tenerlo otra vez.
- **Escudo**: al pulsar te pones en pose y el escudo **tarda 0,3 s en salir** (si te pegan antes, entra el golpe entero). La pared de hexágonos **mide lo mismo para todos** (1,9 × 1,5 m, `ESCUDO_TAM` en luchador.gd), sea un Pup o un Max. Subirlo cuesta 8, mantenerlo 4/s, y una vez arriba **no baja antes de 2 s** (cubrirse cuesta como mínimo 16, más que una esquiva perfecta). **Parar golpes no cuesta nada extra** (lo que te quita el rival es vida, no energía). Si se te acaba la energía, el escudo cae; si llega un golpe justo a cero, **GUARDIA ROTA**: entra entero y te aturde.
- **Energía escasa** (`DatosCombate.FORMAS`): máxima Pup 135 · Colt 140 · Max 145 (Oscuro 155) y recarga 3,5 · 4,0 · 4,5/s (Oscuro 5,0). Los costes no cambian: **la barra llena da para 3 fuertes seguidos** (3 × 45 = 135) y te quedas seco; rellenarla tarda ~32-39 s y un fuerte ~10-13 s. (Se probó con recarga 1,5-1,8/s: demasiado lenta.) Antes la máxima era 100/130/160 y se podía ir encadenando.
- **IA del rival, ahorra energía** (`_ia()` de combate.gd): se marca una **meta**, un ataque potente (fuerte 45 %, distancia 30 %, rápido 25 %), y ahorra hasta poder pagarlo. Mientras ahorra, solo mete otro ataque gordo si tiene la barra casi llena (≥ 90 %). El **básico** lo usa poco: **como mucho uno entre dos ataques gordos** (con la energía escasa, si no, gastaba en básicos lo que recargaba y nunca juntaba para la meta); el resto del tiempo espera recargando. Antes elegía siempre lo más fuerte que pudiera pagar, y sin energía eso era spamear el ataque 1.
- **Esquiva perfecta**: cuesta 6 (barata a propósito: esquivar bien no debe dejarte sin energía para contraatacar). Sin energía no hay esquiva.
- Con ≤ 8 de energía (lo que cuesta subirlo) el glifo del escudo se apaga y la barra de energía parpadea al intentarlo. Vale igual para el rival.
- **Costes de los ataques** (energía / daño): Básico 14 / 10 (el más barato y eficiente) · Rápido 22 / 11 (sale casi sin preparación: se paga la velocidad) · Distancia 34 / 19 · Fuerte 65 / 30.
- **Escudo vs esquiva perfecta**: si tienes el escudo subido (y hasta 0,5 s después de bajarlo) NO puedes hacer esquiva perfecta; tocar el escudo fuera de tiempo también la bloquea 0,5 s. Así no se puede aporrear el escudo para forzarla: hay que elegir entre cubrirse o arriesgar a la esquiva (`BLOQUEO_ESQUIVA` en combate.gd).
- **Escudo con retardo al soltar**: pasados los 2 s mínimos, al soltar el escudo sigue activo 0,3 s más (cubre y gasta energía). Bajar la guardia también tiene su compromiso (`ESCUDO_RETARDO` en combate.gd).
- **Reparto de animaciones** (pedido): 1 Básico = **pisotón** (14 / 8, el más flojo) · 3 Rápido = **salto encima del rival** (attack0 acelerado, 22 / 14) · 2 Distancia = latido (34 / 19) · 4 Fuerte = sobrecarga (65 / 30).
- **Tabla de ataques compartida** en `scripts/datos_combate.gd` (nombre, descripción, coste, daño, animación): la usan el duelo y la **ficha de combate del Bestiario** (stats + ataques + los especiales comprados). Ataques: Pisotón (básico) · Latido eléctrico (distancia) · Salto relámpago (rápido, con rayos al caer) · Sobrecarga (fuerte).
- **Ritmo por tipo de ataque** (`datos_combate.gd` → `TIPOS`): cada tipo conecta SIEMPRE en el mismo instante y cuesta lo mismo, sea cual sea la criatura. La animación va a la velocidad justa para golpear en ese instante y, tras el golpe, se recupera a su ritmo (`vel_tras`).
  | tipo | golpea a | energía | daño |
  |---|---|---|---|
  | rápido | 0,7 s | 45 | 20 |
  | básico | 1,5 s | 12 | 8 |
  | distancia | 1,8 s | 28 | 20 |
  | fuerte | 2,0 s | 45 | 50 |
  La ficha del Bestiario enseña «1,5 s · 12 energía» junto a cada ataque.
  - **Ningún ataque tarda más de 2 s** en golpear: el fuerte bajó de 2,2 a 2,0 s.
  - **El rápido cuesta lo mismo que el fuerte (45)**: pegar casi sin preparación es tan caro como el ataque devastador. Pega **20**, lo mismo que el de distancia: su ventaja es la velocidad (golpea a 0,7 s en vez de 1,8 s y cuesta esquivarlo), y su precio la energía (0,44 de daño por energía frente a 0,71). Con 22 de coste se podía spammear.
- **Estándar de tamaños** (`_escala` del `.rayos.json`; en la arena manda `escala_combate` de `datos_combate.gd` si la criatura lo tiene): dentro de una familia, el Colt mide ~1,7× la altura del Pup y el Max ~2,4× (referencia: Lightdrog 0,76 → 1,28 → 1,81 m). **Las tres formas Max miden lo mismo de largo en la arena (~3,9 m)**: Lightdrog Max 1,9 · Skylance Max 1,93 (escala_combate) · Isopod Max 3,08. Isopod en la arena 1,19 / 2,24 / 3,08 (escala_combate; en su caza el Pup sigue a 0,85).
- **Stats por forma** (`DatosCombate.FORMAS`): Pup 280 vida · daño ×1,0 · 135 energía (3,5/s) — Colt 390 · ×1,4 · 140 (4,0/s) — Max 500 · ×1,8 · 145 (4,5/s). La fuerza multiplica el daño de los ataques y del especial. **Vida**: ~5,5 ataques fuertes de su misma forma (fuerte = 50 × fuerza): hacen falta **6**. La ráfaga de la barra llena (3 fuertes) deja al rival a la mitad y el resto hay que ganárselo recargando, con escudo y esquivas. Con 4 fuertes para tumbar y 4 en la barra, el duelo se decidía en la primera ráfaga. El Lightdrog salvaje es un Pup.
- **Arena**: cada luchador se coloca según su tamaño (morro a 1,5 m del centro, mínimo 2,6 m), el disco crece para que quepan enteros. **Cámara viva** (`_camara_viva`): de lado y baja (10°), encuadra los cuerpos y no las colas, entra cuando uno embiste y se abre en los saltos. Se ajusta con `CAM_ELEV`, `CAM_COLA`, `CAM_ANCHO` y `CAM_ALTO`.
- **Primer torneo** (Capítulo 3, Coliseo de Roma, se abre tras el Capítulo 2): tres rondas seguidas contra Isopod Max (480 vida), Skylance Max (520) y Lightdrog Max (560): 6, 6 y 7 fuertes de un Max, con stats de Max, cada uno con sus ataques. Perder una ronda = eliminado y se empieza desde la ronda 1. Música por ronda: `combate.mp3`, `tactical_pulse.mp3` (Tactical Pulse) y en la final `jungla.mp3` (Jungle Battle); las dos nuevas hechas con Suno. Ganar las tres marca `torneo1` (avanza la historia) y da 150 chispas la primera vez. `DatosCombate.TORNEO`.
  - **Elección antes de cada ronda** (`torneo_vs.tscn`): ya no se inscribe un equipo de 3 Max por adelantado. Antes de cada combate sale una pantalla **TÚ VS RIVAL** con los dos retratos cara a cara, sus stats y sus ataques. Ahí eliges con cuál de tus Luminimals luchas: cualquiera que tengas, en su forma actual, y puedes repetir de una ronda a otra. También eliges qué **ataque especial** de los comprados llevas (uno por duelo, o ninguno). Para entrar al torneo basta con tener un Max. Recuerda lo que elegiste para la ronda siguiente. Las dos criaturas salen **en 3D y en movimiento** (su idle y de vez en cuando su idle action) y **ocupan casi toda la pantalla**: el escenario 3D va a pantalla completa, detrás de los textos. Están sobre peanas azul y roja, escaladas para caber en la misma caja (`LARGO` × `ALTO`). Las fichas van compactas en las esquinas de arriba, sobre un panel translúcido, con una línea por ataque (nombre, daño y energía). La **rueda del ratón** pasa de un Luminimal a otro. El selector es una **mira de visor hexagonal** (shader `SHADER_SEL`), azul para el Luminimal y dorada para el especial. Va detrás de la carta elegida, que crece mientras las otras se apagan, y se desliza de una carta a otra. Tiene doble línea, nodos que laten en los vértices, chispas que recorren el contorno, un barrido de luz y dos chevrones que se cierran. Abajo se elige la **música del combate** (◀ ▶: Jungle Battle, Combate, Tactical Pulse, Beat Loop), que suena ya en esa pantalla (`torneo_musica`, manda sobre `TEMA_UNICO` en el torneo).
- **Reequilibrio (lo rápido se paga, lo lento se premia)**: Pisotón 12 energía / 8 daño · Salto relámpago 22 / 12 (rápido: peor rendimiento) · Latido eléctrico 28 / 20 (lento y telegrafiado: mejor rendimiento) · Sobrecarga 55 / 34. Valores en `datos_combate.gd`.
- **Mazazo de cola** (Lightdrog Max y Lightdrog Oscuro, ataque 1): el Max y el Oscuro cambian el Pisotón por su ataque de firma, la maza de pinchos de la punta de la cola. Es de tipo básico (golpea a 1,5 s, 12 energía) y pega **8**, lo mismo que el ataque 1 de las demás criaturas (el Lightdrog no tiene más daño que los otros). Se acerca, **da media vuelta**, alza la cola por encima del lomo como un escorpión, temblando, y **la estrella encima del rival**. Sale una onda de rayos por el suelo alrededor de la maza y otra bajo las patas del rival. Se queda un momento con la maza en el suelo y se vuelve a girar de cara. Pup y Colt siguen con el Pisotón. El rival Lightdrog Max del torneo también lo usa. Animación `ataque_mazazo` (`anim_v2.py`, añadida a los rigs finales con `mazazo_cola.py`), efecto `"maza"` del `.rayos.json` y glifo propio (`"glifo": "maza"`). `DatosCombate.MAZAZO` / `ataques_de()`.
- **Tajo de aletas** (todos los Skylance, ataque 3, el rápido; sustituye al Picado): abre las alas como cuchillas rígidas, coge carrerilla hacia atrás y pasa rozando el costado del rival girando en tonel, de modo que las alas le rajan al pasar (golpe a 0,88 s de la animación). Luego sigue de largo y vuelve. Pega 20, como el ataque 2. Animación `ataque_cuchillas` en `pez_anim.py` (todas las formas; `TONEL_SUBE` eleva al Pup y al Max mientras giran para que la punta del ala no se clave en el suelo). Coreografía `"skylance/rapido"` en `combate.gd`. **Sonido de cuchillas** sintetizado desde cero (`herramientas/sonido/sfx_cuchillas.py`, un banco de modos de hoja metálica): el cuerpo hace el desenvainar de las alas y el silbido al cortar el aire, más agudos cuanto más pequeño el Skylance (Pup 1,25, Colt 1,12, Max y Oscuro 1,0); el tajo y el rascado contra la armadura los pone su tipo de golpe, **cuchilla**.
- **Isopod, sonido de bicho**: la Ventosa es de tipo **cortante**: siseo, filo y el crujido de quitina del pinchazo (chasquido seco, placas que ceden, un toque húmedo y un golpe sordo; `pinchazo()` de `herramientas/sonido/sfx_bicho.py`). Justo antes, su cuerpo hace un clac-clac de garras, más agudo cuanto más pequeño (Pup 1,3, Colt 1,12, Max y Oscuro 1,0). El Rodillo y la Bola sísmica son **aplastantes**. **Isopod Oscuro, agarre**: en su ataque rápido (Ventosa) abre las pinzas de par en par mientras se echa atrás, las cierra de golpe sobre la presa al morder (punta y gancho `garra3` a la vez), la zarandea y la suelta (`iso_max_anim.py`, perfil `dark`).
- **Bonus oscuro** (`DatosCombate.BONUS_OSCURO`, `stats_de()`): una criatura que usó la **Runa Oscura** es más fuerte que su Max normal: **vida ×1,2 · fuerza ×1,2 · +10 de energía máxima · +0,5/s de recarga**. Lightdrog Oscuro: 600 vida · daño ×2,16 · 155 energía (5,0/s), frente a 500 · ×1,8 · 145 (4,5/s) del Max (al Oscuro le hacen falta 7 fuertes de un Max). La ficha del Bestiario enseña los stats con el bonus. Es la recompensa de gastar la única runa de la partida, que es para siempre.
- **Ver la forma normal de un oscuro**: oscurecer no borra el Max del recuerdo. En el catálogo, la página LUMINIMALS abre el Max **en su forma normal** y la página OSCUROS abre la oscura. En el bestiario, la ficha del Max de un oscuro tiene un botón que **alterna entre su forma oscura y la normal** (☀ / 🌑): cambian el modelo, el retrato, el texto y las stats. Es solo para verlo, porque se combate siempre con la oscura (`_vista_normal` en `bestiario.gd`).
- **Skylance Oscuro** (`DatosCombate.OSCUROS["skylance"]`, `skylance_dark.glb`): la otra forma oscura. Es un pez mecánico en forma de X, con armadura naranja, alas y aletas de cuchilla violeta y una cadena al cuello. **La Runa Oscura sirve para el Lightdrog Max, el Skylance Max o el Isopod Max**, y cada victoria en el torneo da otra runa (sin límite). Tiene el mismo bonus y los mismos ataques que el Skylance. En la arena mide lo mismo que el Max (`escala_combate`); en el bestiario y el laboratorio va a `_escala` 1,45, porque sus alas son mucho más altas. Pipeline (Blender): `pez_preparar` → `skydark_textura.py` (cara simétrica copiada del lado bueno, el +X, y cadena sin manchas naranjas) → `pez_rig` perfil `dark` (cadena rígida a la cabeza, línea de la boca a mano) → `pez_anim` perfil `dark` → `pez_retrato ... derecha`.
- **Isopod Oscuro** (`DatosCombate.OSCUROS["isopod"]`, `isopod_dark.glb`): la tercera forma oscura. Es un escorpión-ciempiés de armadura azul con rayas amarillas, dos pinzas de guadaña, un cuerno y un hacha doble vertical en la cola. Mide lo mismo que el Isopod Max (1,25 m en Blender) y usa su escala, sus ataques y sus sonidos (`_sonidos` en su `.rayos.json`). Tiene los mismos huesos que el Max (sin antenas, con un gancho `garra3` dentro de cada pinza), así que sus animaciones son las del Max con el perfil `dark` (6 pares de patas; las pinzas suben menos porque son largas y hacia delante). Pipeline (Blender): `isodark_preparar.py` (gira, centra el hacha, espejo del lado +X con sus UV) → `isodark_rig.py` (hacha rígida al último hueso de la cola) → `iso_max_anim.py ... dark` → `retrato.py -- IsoDark IsoDark_rig idle 1`.
- **Pharadrax Max**: mismo rig y animaciones (`phar_rig.py ... max`). El casco y los brazaletes vienen fundidos con el cuerpo: `dorado()` los separa por color para que sean rígidos. Los ojos son discos sueltos, así que la cuenca se cierra por detrás. Cuenta para los torneos.
- **Torneo Oscuro** (`DatosCombate.TORNEO_OSCURO`, Castillo de Bran, `req: torneo1`): cinco rondas contra Isopod, Pharadrax, Skylance, Phantire y Lightdrog Oscuros, con su bonus. Premio: 500 chispas y una Runa Oscura (después, una runa por victoria). Arena de noche con eclipse (`_arena_sombria()`). Puede haber más torneos: se añaden a `TORNEOS` y el mapa pone cuál se juega en el meta `torneo_id` (pruebas: `--torneo_id=torneo_oscuro --torneo=N`).
- **Agua de verdad** (`scripts/agua.gd`; la usan `proyectil.gd` y `combate.gd`): shaders que refractan lo que hay detrás, con espuma, fresnel y brillo. Chorro que sale de la boca (`_boca()`) y llega hasta el rival, pompas irisadas (Isopod), corona de salpicadura con gotas que se estiran, charco con ondas en el suelo, tromba y ola (Maremoto), abanico de agua (Coletazo y Tajo de aletas) y goteo en las criaturas de agua. El Skylance Oscuro usa `"proyectil": "chorro_oscuro"` (agua morada del abismo). Si le cortan el Maremoto, la tromba se desploma.
- **Skylance, repaso**: `skydark_cara.py` (la máscara, las branquias y la garganta del Oscuro iban con las alas: ahora van con la cabeza) → `pesos_lejanos.py` (la punta del ala del Max iba un 33 % con la cadera y se estiraba) → `pbr_3d.py ... skylance` (solo el Oscuro: metal, cuchillas pulidas y ojos violetas) → `ataques_pro.py ... skylance <forma>` (ataques, y nado en `idle` y `walk`). Partir de los `.glb` del commit 57eef44.
- **Repaso del suelo**: `ataques_pro.py <ent> <sal> <familia> <forma> suelo` solo levanta la cola y la barbilla que se hunden (pasado a Lightdrog Pup y Colt, Phantire Pup y Colt). En el Lightdrog Oscuro empeora: no usarlo.
- **Sonidos, ampliación** (`herramientas/sonido/sfx_ampliacion.py`, se puede repetir): voz para Skylance (canto, clics, chillido) e Isopod (estridulación, placas, gorgoteo), más repertorio para Pharadrax y Phantire, esquiva y guardia para todos, y carpeta propia para cada Oscuro. Los nuevos empiezan por `x_`. `luchador.gd` elige al azar entre `nombre.wav`, `nombre_b.wav`, `nombre_c.wav`..., varía el tono un ±4 % y, en los Oscuros, busca en la carpeta del Max lo que no esté en la suya.
- Pruebas de combate: `--rival_quieto` (el rival ni ataca ni se defiende), con `--autojuego --solo=N`.
- **Puntas que se estiraban como palillos**: `herramientas/blender/pesos_sueltos.py` busca trocitos de piel pegados al hueso equivocado (la punta de las guadañas del Isopod Oscuro iba con la pata de al lado) y les da los pesos de lo que los rodea; también separa patas soldadas entre sí. Pasado al Isopod Colt, Max y Oscuro, siempre **antes** de `ataques_pro.py`. Al Pup no: lo empeora.
- **Ataques con más fuerza (Isopod y Lightdrog, todas las formas)**: `herramientas/blender/ataques_pro.py` trabaja directamente sobre el `.glb` (`glb_lib.py`), encima de las animaciones que ya había y sin mover el instante en que conecta cada golpe: anticipación, golpe seco, una segunda parte (tijeretazos, cornada, manoteo, rebote de la maza), cola con efecto látigo, patas clavadas con IK y nada bajo el suelo. Cuanto mayor es la forma, más exagerado (`AMP`: Pup 0,8 · Colt 1 · Max 1,15 · Oscuro 1,3). **Ojo:** se aplica sobre los `.glb` de antes (commit 0b1668a), no sobre los ya mejorados: si se pasa dos veces, se suma dos veces.
- **Acabado PBR de los Oscuros** (Isopod y Lightdrog): `herramientas/blender/pbr_3d.py`. La textura venía troceada en miles de islas con el color sucio y se veía como ruido (sobre todo en la cabeza del Isopod). Se limpia en 3D, sobre el cuerpo, sin emborronar las rayas; con la oclusión (Cycles) y los filos se repinta el color y salen los mapas de metal, rugosidad, oclusión y emisión (ojos y filos). De paso, la punta de un cuerno del Lightdrog Oscuro iba pesada al lomo y se estiraba como un palo: arreglado.
- **Phantire** (`LUCHADORES["phantire"]`, tipo Fuego; Pup, Colt, Max y Oscuro): cuadrúpedo rastrero con los números de siempre. Pipeline (Python con `bpy`): `phan_enderezar.py` (Pup) o `phan_mayores_enderezar.py [colt|max|dark]` (desenrosca la cola al plano central; al Max y al Oscuro les endereza también la cabeza) → `phar_simetrica.py` → (solo Colt) `phan_pbr.py` → `phan_rig.py [pup|colt|max|dark]` → `phan_fuego.py` → `phan_anim.py`. El Colt venía sin PBR: `phan_pbr.py` aprende del Max qué metal y rugosidad lleva cada color y se lo aplica. `"_pbr"` en el `.rayos.json` conserva esos mapas en el juego (los demás van mates) y dice lo claro que sale. Sonidos: `herramientas/sonido/sfx_phantire.py`.
- **Crin de fuego** (`phan_fuego.py` + `_shader_crin()` en `rayos.gd`): láminas en abanico con los pesos de la piel de la que nacen, así que siguen todas las animaciones; la llama la dibuja un shader de bordes nítidos y cuatro tonos (corazón, dos medios y punta). `"_crin"` en el `.rayos.json` cambia los tonos (el Oscuro, morados) y la curva `brillo` la hace crecer en los ataques. Como Blender no la tiene, los retratos se sacan con el juego: `herramientas/retrato_juego.gd`.
- **Caza del Phantire: Corazón de lava** (`caza_phantire.gd`, volcán Erta Ale, `req: pharadrax`): las otras cazas piden puntería, ritmo, pulso y memoria; esta pide **reflejos**. Tu Pharadrax, en la forma en que lo tengas, corre hacia el ratón (o con WASD / flechas) sobre una plataforma en el lago de lava. Cada roca avisa con su sombra y un aro que se cierra. Tres oleadas (`OLEADAS`: duración, ritmo, aviso y figuras: `linea`, `corro` con un hueco, `penasco`) con un respiro entre ellas en el que el Phantire asoma nadando. Tres vidas; al tercer golpe se vuelve a empezar. Premio: 50 chispas + 10 por cada golpe que no te den (hasta 80). Pruebas: `--autocaza --fallar=N`.
- **Golpe en el aire**: Godot quitaba al cargar las pistas que no se mueven, así que un golpe en pleno salto dejaba a la criatura flotando. `luchador.gd` ya las conserva (`generate_scene(st, 30, false, false)`), para todas.
- **Pharadrax Oscuro** (`OSCUROS["pharadrax"]`): un dragón encorvado, de cuello y cola largos. Mismos huesos y animaciones (`phar_rig.py ... dark`), con dos cambios en `phar_anim.py`: cierra un poco la boca, que el modelo trae muy abierta, y en la Peonza gira como un taladro (morro abajo, cola arriba). El modelo no traía pupilas: `phar_ojos_oscuro.py` pinta el ojo en un hueco libre del atlas. Lleva su propia `escala` en la arena. Suena como el Max.
- **Pharadrax Colt**: mismo esqueleto que el Pup con los huesos recolocados (`phar_rig.py ... colt`) y las mismas 12 animaciones: los giros son idénticos y las distancias crecen con su altura y sus piernas (`a_su_tamano` en `phar_anim.py`). El modelo venía en guardia (un puño arriba, la cabeza y la cola torcidas): `phar_enderezar.py` lo pone recto antes de espejarlo. Sonidos: los del Pup más graves (`sfx_pharadrax_mayores.py`). En la evolución, los de Tierra se cargan con un remolino de arena.
- **Pharadrax Pup** (`LUCHADORES["pharadrax"]`, tipo Tierra): cocodrilo de arena, el primer bípedo. Para el torneo y la runa cuenta la forma 3 (`FORMA_MAX`), no "la última que tenga". Ataques con los números de siempre: Cabezazo piramidal (básico), Tormenta de arena (distancia, proyectil `arena`), Mordisco del Nilo (rápido) y Peonza faraónica (fuerte: salta, se da la vuelta y cae girando sobre la punta del casco). Al perder no usa el ragdoll, que es de cuadrúpedos (`_sin_ragdoll`). Pipeline (Python con el módulo `bpy`, sin abrir Blender): `phar_simetrica.py` (espeja el lado +X por el plano de simetría real, quita parches duplicados y cierra todos los agujeros) → `phar_rig.py` → `phar_anim.py` (animaciones por funciones, IK de piernas, inercia de cola y `.glb`). Sonidos: `herramientas/sonido/sfx_pharadrax.py`.
- **Caza del Pharadrax: la Prueba de la Pirámide** (`caza_pharadrax.gd`, Guiza, `req: torneo1`): las otras cazas piden puntería, ritmo y pulso; esta pide **memoria**. 1) Entre nueve pirámides doradas, una es su casco: la señal sube al apuntarle y de vez en cuando tiembla. Clic en una reliquia = la tormenta avanza un 25 % (llega sola a los 50 s y lo baraja todo). 2) Señala cuatro losas (sol, agua, ojo, pirámide; cada una con su color y su nota) en un orden y hay que repetirlo antes de que se vacíe el reloj de arena (5 s + 1,4 s por losa). Rondas de 3, 4, 5 y 6 losas, cada vez más deprisa. A los 3 fallos se entierra y hay que buscarlo otra vez. Premio: 50 chispas + 10 por cada fallo que no uses (hasta 80). Se ajusta en `RONDAS`, `PASO`, `TIEMPO_BASE`, `TIEMPO_LOSA` y `FALLOS_MAX`. Pruebas: `--autocaza --fallar=N`.
