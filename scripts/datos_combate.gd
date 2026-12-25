extends RefCounted
## DATOS DEL COMBATE compartidos por el duelo (combate.gd) y el bestiario (ficha de ataques y stats).
## Cambia aqui un coste o un dano y se actualiza en los dos sitios.

## TIPOS DE ATAQUE: cada tipo conecta SIEMPRE en el mismo instante y cuesta lo mismo, sea cual sea la
## criatura (cada una tiene su animacion, con el golpe en otro momento: la animacion va a la velocidad justa
## para conectar a "golpe_en" segundos y, tras el golpe, se recupera a "vel_tras").
##   tipo        golpea a   energia   dano   dano/energia
##   rapido      0,7 s      45        20     0,44  pega como el de distancia pero casi sin preparacion; cuesta lo mismo que el fuerte
##   basico      1,5 s      12         8     0,67  el mas barato
##   distancia   1,8 s      28        20     0,71  lento, rinde mucho
##   fuerte      2,0 s      45        50     1,11  se ve venir de lejos (por eso el mejor rendimiento), devastador
## EQUILIBRIO: lo RAPIDO se paga (peor dano por energia: cuesta esquivarlo); lo LENTO se premia (mejor
## dano por energia: se ve venir y se puede esquivar o bloquear).
const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const TIPOS := {
	"rapido": {"golpe_en": 0.7, "coste": 45.0, "vel_tras": 1.45},     # tan caro como el fuerte
	"basico": {"golpe_en": 1.5, "coste": 12.0, "vel_tras": 1.2},
	"distancia": {"golpe_en": 1.8, "coste": 28.0, "vel_tras": 1.0},
	"fuerte": {"golpe_en": 2.0, "coste": 45.0, "vel_tras": 1.0},      # 2 s: el ataque que mas tarda
}


static func coste(atk: Dictionary) -> float:
	return float(TIPOS[atk.tipo].coste)


static func golpe_en(atk: Dictionary) -> float:
	return float(TIPOS[atk.tipo].golpe_en)


## TIPO DE GOLPE ("golpe"): como SUENA el ataque al conectar. combate.gd toca una variante al azar de la
## biblioteca criaturas/golpes/golpe_<tipo>_N.wav (herramientas/sonido/sfx_golpes.py); un ataque nuevo solo elige tipo.
##   cortante (zarpazo, pinzas) · cuchilla (hoja de metal) · aplastante (peso) · electrico · acuatico · mordisco ·
##   punzante (aguijon, lanza, pico) · fuego · hielo · veneno · sombra · viento · tierra (temblor, rocas)
const GOLPES := ["cortante", "cuchilla", "aplastante", "electrico", "acuatico", "mordisco", "punzante",
	"fuego", "hielo", "veneno", "sombra", "viento", "tierra"]

const ATAQUES := [
	{"tecla": KEY_1, "tipo": "basico", "nombre": "Pisotón", "golpe": "aplastante", "desc": "Pisa fuerte y suelta un anillo de chispas. El más barato.",
	 "anim": "ataque_pisoton", "dano": 8.0, "cd": 0.0, "pips": 1},
	{"tecla": KEY_2, "tipo": "distancia", "nombre": "Latido eléctrico", "golpe": "electrico", "desc": "Dispara una descarga desde el corazón. Lento, pero rinde mucho.",
	 "anim": "ataque_latido", "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_3, "tipo": "rapido", "nombre": "Salto relámpago", "golpe": "electrico", "desc": "Salta encima del rival entre rayos. Pega como el segundo ataque, pero casi sin preparación.",
	 "anim": "attack0", "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_4, "tipo": "fuerte", "nombre": "Sobrecarga", "golpe": "electrico", "desc": "Se carga hasta reventar en una tormenta. Devastador, pero agota.",
	 "anim": "ataque_sobrecarga", "dano": 50.0, "cd": 0.0, "pips": 4},
]

## Lightdrog MAX (y su forma oscura): en vez del Pisoton, la maza de pinchos de la punta de la cola.
## Mismo tipo (basico: mismo coste e instante del golpe), pega algo mas: es su ataque de firma.
const MAZAZO := {"tecla": KEY_1, "tipo": "basico", "nombre": "Mazazo de cola", "golpe": "aplastante",
	"desc": "Se da media vuelta, alza la maza de pinchos de la cola como un escorpión y la estrella encima del rival. El más barato.",
	"anim": "ataque_mazazo", "dano": 8.0, "cd": 0.0, "pips": 1, "glifo": "maza"}   # el mismo dano que el ataque 1 de los demas

## El Skylance usa las mismas animaciones (en version voladora) y los mismos numeros: solo cambian
## los nombres y las descripciones, con ataques de agua en lugar de electricidad.
const ATAQUES_SKY := [
	{"tecla": KEY_1, "tipo": "basico", "nombre": "Coletazo", "golpe": "acuatico", "desc": "Azota el aire con la cola y levanta una ola de espuma. El más barato.",
	 "anim": "ataque_pisoton", "dano": 8.0, "cd": 0.0, "pips": 1},
	{"tecla": KEY_2, "tipo": "distancia", "nombre": "Chorro a presión", "golpe": "acuatico", "desc": "Dispara un chorro de agua desde el pico. Lento, pero rinde mucho.",
	 "anim": "ataque_latido", "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_3, "tipo": "rapido", "nombre": "Tajo de aletas", "golpe": "cuchilla", "desc": "Abre las alas como cuchillas y pasa rozando al rival, girando en tonel. Pega como el segundo ataque, pero casi sin preparación.",
	 "anim": "ataque_cuchillas", "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_4, "tipo": "fuerte", "nombre": "Maremoto", "golpe": "acuatico", "desc": "Gira sobre sí mismo hasta levantar una ola enorme. Devastador, pero agota.",
	 "anim": "ataque_sobrecarga", "dano": 50.0, "cd": 0.0, "pips": 4},
]

## El Isopod: mismas teclas y numeros, pero sus ataques son de isopodo marino (ventosa, rodar en bola, chorro)
const ATAQUES_ISO := [
	{"tecla": KEY_1, "tipo": "basico", "nombre": "Rodillo", "golpe": "aplastante", "desc": "Se enrosca en bola y rueda contra el rival. El más barato.",
	 "anim": "ataque_pisoton", "dano": 8.0, "cd": 0.0, "pips": 1},
	{"tecla": KEY_2, "tipo": "distancia", "nombre": "Chorro de marea", "golpe": "acuatico", "desc": "Se alza sobre las patas de atrás y escupe agua a presión. Lento, pero rinde mucho.",
	 "anim": "ataque_latido", "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_3, "tipo": "rapido", "nombre": "Ventosa", "golpe": "cortante", "desc": "Se lanza con la boca de ventosa por delante. Pega como el segundo ataque, pero casi sin preparación.",
	 "anim": "attack0", "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_4, "tipo": "fuerte", "nombre": "Bola sísmica", "golpe": "tierra", "desc": "Salta hecho una bola acorazada y cae con todo su peso. Devastador, pero agota.",
	 "anim": "ataque_sobrecarga", "dano": 50.0, "cd": 0.0, "pips": 4},
]

## El Pharadrax: cocodrilo de arena con casco de piramide (mismas teclas y numeros, ataques de Tierra)
const ATAQUES_PHAR := [
	{"tecla": KEY_1, "tipo": "basico", "nombre": "Cabezazo piramidal", "golpe": "aplastante", "desc": "Rasca el suelo, coge impulso y estrella la punta del casco. El más barato.",
	 "anim": "ataque_pisoton", "dano": 8.0, "cd": 0.0, "pips": 1},
	{"tecla": KEY_2, "tipo": "distancia", "nombre": "Tormenta de arena", "golpe": "viento", "desc": "Se llena los pulmones y sopla una nube de arena ardiente. Lento, pero rinde mucho.",
	 "anim": "ataque_latido", "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_3, "tipo": "rapido", "nombre": "Mordisco del Nilo", "golpe": "mordisco", "desc": "Se agazapa y salta con la boca abierta, como un cocodrilo desde la orilla. Pega como el segundo ataque, pero casi sin preparación.",
	 "anim": "attack0", "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_4, "tipo": "fuerte", "nombre": "Peonza faraónica", "golpe": "tierra", "desc": "Salta, se pone boca abajo y cae girando sobre la punta del casco. Devastador, pero agota.",
	 "anim": "ataque_sobrecarga", "dano": 50.0, "cd": 0.0, "pips": 4},
]

## El Phantire: lagarto de lava (mismas teclas y numeros, ataques de Fuego)
const ATAQUES_PHAN := [
	{"tecla": KEY_1, "tipo": "basico", "nombre": "Zarpazo volcánico", "golpe": "cortante", "desc": "Corre, se alza sobre las patas de atrás y descarga las dos garras. El más barato.",
	 "anim": "ataque_pisoton", "dano": 8.0, "cd": 0.0, "pips": 1},
	{"tecla": KEY_2, "tipo": "distancia", "nombre": "Aliento de fuego", "golpe": "fuego", "desc": "Coge aire hasta que le brilla la garganta y escupe una bola de fuego. Lento, pero rinde mucho.",
	 "anim": "ataque_latido", "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_3, "tipo": "rapido", "nombre": "Mordisco ardiente", "golpe": "mordisco", "desc": "Se lanza a ras de suelo con las fauces al rojo. Pega como el segundo ataque, pero casi sin preparación.",
	 "anim": "attack0", "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_4, "tipo": "fuerte", "nombre": "Meteoro", "golpe": "fuego", "desc": "Salta altísimo, da la vuelta en el aire y cae envuelto en llamas. Devastador, pero agota.",
	 "anim": "ataque_sobrecarga", "dano": 50.0, "cd": 0.0, "pips": 4},
]

## Criaturas con las que se puede combatir (Engine meta "luchador", lo elige el bestiario).
##   clave_fase: donde guarda user://progreso.json su forma actual (1 Pup, 2 Colt, 3 Max); evoluciona al ganar
##   clave_captura: la clave del progreso que dice si ya la tienes (se consigue en su caza del mapa)
##   proyectil: lo que dispara su ataque a distancia (proyectil.gd: rayo, chorro, chorro_oscuro, burbujas, arena, fuego)
##   glb: sus formas que ya existen (evoluciona hasta la ultima de la lista)
const LUCHADORES := {
	"lightdrog": {"ataques": ATAQUES, "clave_fase": "fase", "clave_captura": "capturado", "electrico": true, "proyectil": "rayo",
		"glb": ["criaturas/propias/perro_dragon1.glb", "criaturas/propias/lightdrog_colt.glb", "criaturas/propias/lightdrog_max.glb"],
		"nombre": ["Lightdrog", "Lightdrog Colt", "Lightdrog Max"], "forma": ["Lightdrog Pup", "Lightdrog Colt", "Lightdrog Max"]},
	"skylance": {"ataques": ATAQUES_SKY, "clave_fase": "fase_sky", "clave_captura": "skylance", "electrico": false, "proyectil": "chorro",
		"escala_combate": [0.68, 0.76, 1.93],        # tamano en la arena por forma: el Max tan largo como el Lightdrog Max (3,9 m)
		"camara_evo": {"alto": 0.8, "lejos": 1.6},     # el pez vuela mas alto y es mas largo: camara mas lejos
		"guardia_aleteando": true,                    # al cubrirse no se congela en la pose: sigue aleteando para mantenerse a flote
		"glb": ["criaturas/propias/skylance_pup.glb", "criaturas/propias/skylance_colt.glb", "criaturas/propias/skylance_max.glb"],
		"nombre": ["Skylance", "Skylance Colt", "Skylance Max"], "forma": ["Skylance Pup", "Skylance Colt", "Skylance Max"]},
	"isopod": {"ataques": ATAQUES_ISO, "clave_fase": "fase_iso", "clave_captura": "isopod", "electrico": false, "proyectil": "burbujas",
		"escala_combate": [1.19, 2.24, 3.08],        # en la arena: el Max tan largo como el Lightdrog Max (3,9 m); en la caza el Pup sigue a 0,85
		"anim_terremoto": {"anim": "ataque_sobrecarga", "vel": 1.03},   # no pisa: salta en bola y se estrella (dura lo que el temblor)
		"glb": ["criaturas/propias/isopod_pup.glb", "criaturas/propias/isopod_colt.glb", "criaturas/propias/isopod_max.glb"],
		"nombre": ["Isopod", "Isopod Colt", "Isopod Max"], "forma": ["Isopod Pup", "Isopod Colt", "Isopod Max"]},
	"pharadrax": {"ataques": ATAQUES_PHAR, "clave_fase": "fase_phar", "clave_captura": "pharadrax", "electrico": false, "tipo": "Tierra", "proyectil": "arena",
		"escala_combate": [1.7, 1.9, 2.7],           # de pie: el Pup mide 1,2 m, el Colt 1,9 y el Max 2,7
		"camara_evo": {"alto": 0.85, "lejos": 1.4},     # va erguido: la camara de la evolucion, mas alta y mas lejos
		"anim_terremoto": {"anim": "ataque_pisoton", "vel": 1.25},
		"glb": ["criaturas/propias/pharadrax_pup.glb", "criaturas/propias/pharadrax_colt.glb", "criaturas/propias/pharadrax_max.glb"],
		"nombre": ["Pharadrax", "Pharadrax Colt", "Pharadrax Max"], "forma": ["Pharadrax Pup", "Pharadrax Colt", "Pharadrax Max"]},
	"phantire": {"ataques": ATAQUES_PHAN, "clave_fase": "fase_phan", "clave_captura": "phantire", "electrico": false, "tipo": "Fuego", "proyectil": "fuego",
		"escala_combate": [1.8, 2.5, 3.3],           # el Max, tan largo como el Lightdrog Max (3,9 m)
		"glb": ["criaturas/propias/phantire_pup.glb", "criaturas/propias/phantire_colt.glb", "criaturas/propias/phantire_max.glb"],
		"nombre": ["Phantire", "Phantire Colt", "Phantire Max"], "forma": ["Phantire Pup", "Phantire Colt", "Phantire Max"]},
}

const FORMA_MAX := 3


## Forma actual (1..3) de una criatura segun el progreso guardado
static func fase_de(luchador: String, progreso: Dictionary) -> int:
	var datos: Dictionary = LUCHADORES[luchador]
	var por_defecto := 2 if luchador == "lightdrog" and progreso.get("evolucionado", false) else 1
	return clampi(int(progreso.get(datos.clave_fase, por_defecto)), 1, datos.glb.size())


## FORMA OSCURA: una criatura en forma Max puede volverse OSCURA en el bestiario usando una RUNA OSCURA
## (premio de ganar el primer torneo por primera vez; se gasta). Es PARA SIEMPRE: no se vuelve a la luz.
## Cambia su modelo (con energia azul que fluye: "_flujos" en su .rayos.json) y su nombre; ataques y stats, los del Max.
##   clave: lo que se guarda en el progreso (true = esta en forma oscura) · escala: su tamano en la arena, si no es el del Max
const OSCUROS := {
	"lightdrog": {"glb": "criaturas/propias/lightdrog_dark.glb", "nombre": "Lightdrog Oscuro", "clave": "lightdrog_oscuro",
		"retrato": "retratos/lightdrog_oscuro.png", "tipo": "Eléctrico · Sombra",
		"texto": "Un Lightdrog Max que abrazó la oscuridad. Su piel se volvió negra como el carbón, los huesos le asoman por fuera como una armadura y una energía azul le brilla en los ojos y le recorre el lomo.",
		"efecto": "se llenará de energía azul"},
	"skylance": {"glb": "criaturas/propias/skylance_dark.glb", "nombre": "Skylance Oscuro", "clave": "skylance_oscuro",
		"retrato": "retratos/skylance_oscuro.png", "tipo": "Agua · Sombra", "proyectil": "chorro_oscuro",
		"texto": "Un Skylance Max que se hundió en el abismo. Su cuerpo se volvió una armadura de metal al rojo, sus alas son cuchillas violetas y aún arrastra al cuello la cadena que no logró romper.",
		"efecto": "se cubrirá de metal y cuchillas"},
	"isopod": {"glb": "criaturas/propias/isopod_dark.glb", "nombre": "Isopod Oscuro", "clave": "isopod_oscuro",
		"retrato": "retratos/isopod_oscuro.png", "tipo": "Agua · Sombra",
		"texto": "Un Isopod Max que se enterró en el fondo más negro del mar. Salió convertido en un escorpión de armadura azul con rayas de oro, dos pinzas como guadañas y un hacha doble en la punta de la cola.",
		"efecto": "se cubrirá de una armadura de pinzas y cuchillas"},
	"pharadrax": {"glb": "criaturas/propias/pharadrax_dark.glb", "nombre": "Pharadrax Oscuro", "clave": "pharadrax_oscuro",
		"retrato": "retratos/pharadrax_oscuro.png", "tipo": "Tierra · Sombra",
		"escala": 4.4,                               # va encorvado y con una cola larguisima: otra escala que el Max (2,2 m de alto, 4,7 de largo)
		"texto": "Un Pharadrax Max que rompió el sello de su propia pirámide. El casco estalló en cientos de púas de cristal dorado que le crecen por todo el cuerpo, y debajo ya no había un cocodrilo: había un dragón.",
		"efecto": "romperá su casco y se convertirá en dragón"},
	"phantire": {"glb": "criaturas/propias/phantire_dark.glb", "nombre": "Phantire Oscuro", "clave": "phantire_oscuro",
		"retrato": "retratos/phantire_oscuro.png", "tipo": "Fuego · Sombra", "proyectil": "fuego_oscuro",
		"texto": "Un Phantire Max que bajó hasta el fondo del volcán, donde la lava ya no da luz. Volvió cubierto de cristales afilados, con los ojos rosas y una crin de llamas moradas que no calienta: donde arde, todo se queda en silencio.",
		"efecto": "arderá con llamas moradas y se cubrirá de cristales"},
}


## Runas Oscuras guardadas (premio del primer torneo, la primera vez que lo ganas)
const RUNA := "runa_oscura"
const RUNA_DADA := "runa_oscura_dada"     # ya se entrego la del primer torneo (las siguientes victorias dan mas)


static func tiene_runa(progreso: Dictionary) -> bool:
	return int(progreso.get(RUNA, 0)) > 0


## Partidas que ganaron el torneo antes de que existiera la runa: se les da ahora (una vez). Si ya hay una
## criatura oscura no hace falta. Devuelve true si ha cambiado el progreso (hay que guardarlo).
static func revisar_runa(progreso: Dictionary) -> bool:
	if bool(progreso.get(RUNA_DADA, false)) or not bool(progreso.get(TORNEO.id, false)):
		return false
	progreso[RUNA_DADA] = true
	var ya_oscuro := false
	for id in OSCUROS:
		ya_oscuro = ya_oscuro or bool(progreso.get(OSCUROS[id].clave, false))
	if not ya_oscuro:
		progreso[RUNA] = int(progreso.get(RUNA, 0)) + 1
	return true


## Puede volverse oscura: la tienes, esta en forma Max y tiene forma oscura
static func puede_oscuro(id: String, progreso: Dictionary) -> bool:
	return OSCUROS.has(id) and tiene(id, progreso) and fase_de(id, progreso) == FORMA_MAX


## Esta en forma oscura ahora mismo
static func es_oscuro(id: String, progreso: Dictionary) -> bool:
	return puede_oscuro(id, progreso) and bool(progreso.get(OSCUROS[id].clave, false))


## El .glb de tu criatura en su forma actual (la oscura si la has activado)
## Su COLOR PROPIO elegido en el bestiario (colores.gd); vacio = el original
static func color_de(id: String, progreso: Dictionary) -> Dictionary:
	var c = progreso.get("colores", {})
	return c.get(id, {}) if c is Dictionary and c.get(id) is Dictionary else {}


static func glb_de(id: String, progreso: Dictionary) -> String:
	if es_oscuro(id, progreso):
		return OSCUROS[id].glb
	return LUCHADORES[id].glb[fase_de(id, progreso) - 1]


## El nombre de tu criatura en su forma actual
static func nombre_de(id: String, progreso: Dictionary) -> String:
	if es_oscuro(id, progreso):
		return OSCUROS[id].nombre
	return LUCHADORES[id].nombre[fase_de(id, progreso) - 1]


## Ya tienes esta criatura (el Lightdrog cuenta como tuyo si no hay partida guardada)
static func tiene(luchador: String, progreso: Dictionary) -> bool:
	return bool(progreso.get(LUCHADORES[luchador].clave_captura, luchador == "lightdrog"))

## Tus criaturas en FORMA MAX (para entrar al torneo hace falta al menos una), en el orden de LUCHADORES
static func max_disponibles(progreso: Dictionary) -> Array:
	var r := []
	for id in LUCHADORES:
		if tiene(id, progreso) and fase_de(id, progreso) == FORMA_MAX:   # (no vale "la ultima que tiene": puede haber familias sin Max)
			r.append(id)
	return r

## PRIMER TORNEO (Capitulo 3 del mapa: Coliseo de Roma). Para entrar necesitas al menos un Luminimal en forma Max.
## Antes de cada ronda, la pantalla TU VS RIVAL (torneo_vs.gd) te deja elegir con cual de tus Luminimals luchas
## (cualquiera, se puede repetir) y que ataque especial llevas. Tres rivales en su FORMA MAX, uno detras de otro:
## si pierdes una ronda quedas eliminado, vuelves al mapa y el torneo se empieza otra vez desde la ronda 1. Ganar las tres marca "hecho" en el progreso
## (avanza la historia) y da el premio de chispas la primera vez. Cada rival pega con sus propios ataques.
## COMBATE ESTANDAR: los rivales son Max normales (FORMAS[2]: misma vida, fuerza y energia que el tuyo), sin retoques.
## Cada ronda tiene su musica (musica/): el tema principal (Jungle Battle), Tactical Pulse y, en la final, la de combate.
const TORNEO := {"id": "torneo1", "nombre": "Coliseo de Roma", "premio": 150, "rivales": [
	{"luchador": "isopod", "musica": "jungla.mp3"},
	{"luchador": "skylance", "musica": "tactical_pulse.mp3"},
	{"luchador": "lightdrog", "musica": "combate.mp3"},
]}

## TORNEO OSCURO (Castillo de Bran, Transilvania; se abre al ganar el del Coliseo): las CINCO formas oscuras, una detras de otra,
## con su bonus (BONUS_OSCURO). Mismas reglas que el primero. "oscuro": el rival es su forma oscura · "sombrio": la arena se vuelve de noche.
const TORNEO_OSCURO := {"id": "torneo_oscuro", "nombre": "Torneo Oscuro", "premio": 500, "sombrio": true, "rivales": [
	{"luchador": "isopod", "oscuro": true, "musica": "tactical_pulse.mp3"},
	{"luchador": "pharadrax", "oscuro": true, "musica": "combate.mp3"},
	{"luchador": "skylance", "oscuro": true, "musica": "tactical_pulse.mp3"},
	{"luchador": "phantire", "oscuro": true, "musica": "combate.mp3"},
	{"luchador": "lightdrog", "oscuro": true, "musica": "jungla.mp3"},
]}
const TORNEOS := {"torneo1": TORNEO, "torneo_oscuro": TORNEO_OSCURO}


## El torneo que se esta jugando (Engine meta "torneo_id", la pone el mapa; pruebas: --torneo_id=torneo_oscuro)
static func torneo_actual() -> Dictionary:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--torneo_id="):
			return TORNEOS.get(a.get_slice("=", 1), TORNEO)
	return TORNEOS.get(String(Engine.get_meta("torneo_id", "torneo1")), TORNEO)


## Todo lo que hay que saber del rival de una ronda: su Max, o su forma oscura con el bonus
static func rival_de(rv: Dictionary) -> Dictionary:
	var id := String(rv.luchador)
	var l: Dictionary = LUCHADORES[id]
	var osc := bool(rv.get("oscuro", false))
	var o: Dictionary = OSCUROS[id] if osc else {}
	return {"id": id, "oscuro": osc, "glb": o.get("glb", l.glb[-1]), "nombre": o.get("nombre", l.nombre[-1]),
		"stats": stats_de(FORMA_MAX, osc), "ataques": ataques_de(id, FORMA_MAX),
		"proyectil": String(o.get("proyectil", l.get("proyectil", "rayo"))),
		"escala": float(o.get("escala", l.escala_combate[-1] if l.has("escala_combate") else 0.0))}   # 0 = la del propio modelo

const VIDA_BASE := 100.0
## STATS POR FORMA (1 Pup, 2 Colt, 3 Max). "fuerza" multiplica el dano de los ataques (y del especial).
## ENERGIA: la barra llena da para 3 fuertes seguidos (3 x 45 = 135) y te quedas seco; recarga a 3,5-4,5/s
## (un fuerte cada ~10-13 s, la barra entera ~32-39 s).
## VIDA Y FUERZA EXPONENCIALES: cada forma multiplica las dos por CRECE (x1,5). Como suben a la vez, entre dos de
## la MISMA forma siempre hacen falta 6 fuertes (vida / (50 x fuerza) = 5,6), sea Pup contra Pup o Max contra Max;
## entre formas distintas la diferencia se dispara: un Max tumba a un Pup en 3 y el Pup necesita 13 para el Max.
const CRECE := 1.5
## RECARGA DE ENERGIA: igual para todas las formas (3,5/s de base) y multiplicada por esto en el combate
const REGEN_MULT := 1.5
const FORMAS := [
	{"vida": 280.0, "fuerza": 1.0, "energia": 135.0, "regen": 3.5},     # Pup
	{"vida": 420.0, "fuerza": 1.5, "energia": 140.0, "regen": 3.5},     # Colt: x1,5
	{"vida": 630.0, "fuerza": 2.25, "energia": 145.0, "regen": 3.5},    # Max:  x1,5 x1,5
]


static func stats(forma: int) -> Dictionary:
	return FORMAS[clampi(forma, 1, FORMAS.size()) - 1]


## BONUS OSCURO: una criatura que uso la Runa Oscura es mas fuerte que su Max normal
##   vida x1,2 · fuerza x1,2 · +10 de energia maxima (la recarga no cambia: es igual para todas las formas)
const BONUS_OSCURO := {"vida": 1.2, "fuerza": 1.2, "energia": 10.0, "regen": 0.0}   # la recarga es igual para todas las formas


## Stats de una forma, con el bonus si es la forma oscura
static func stats_de(forma: int, oscuro := false) -> Dictionary:
	var st: Dictionary = stats(forma).duplicate()
	if oscuro:
		st.vida = float(st.vida) * BONUS_OSCURO.vida
		st.fuerza = float(st.fuerza) * BONUS_OSCURO.fuerza
		st.energia = float(st.energia) + BONUS_OSCURO.energia
		st.regen = float(st.regen) + BONUS_OSCURO.regen
	return st


## Ataques de una criatura en una forma: el Lightdrog Max (y el Oscuro) cambia el Pisoton por el Mazazo de cola
static func ataques_de(id: String, forma: int) -> Array:
	var lista: Array = LUCHADORES[id].ataques.duplicate()
	if id == "lightdrog" and forma >= 3:
		lista[0] = MAZAZO
	return lista


static func vida(forma: int) -> float:
	return float(stats(forma).vida)
const ENERGIA_MAX := 100.0
const COSTE_ESQUIVA := 6.0
const VENTANA_PERFECTA := 0.3     # s antes del golpe en que un toque de escudo es esquiva perfecta


## ATAQUES ESPECIALES: se compran en la tienda con chispas (progreso "especiales": [id, ...]) y sirven para
## cualquier criatura. Uno por duelo. Mientras dura, el rival espera quieto a que termines.
##   Terremoto: hay que mover el raton ARRIBA y ABAJO; cada sacudida (cambio de sentido tras un recorrido
##   de al menos 'recorrido' px) suma fuerza. Con 'sacudidas' sacudidas el dano es el maximo.
const ESPECIALES := [
	{"id": "terremoto", "nombre": "Terremoto", "icono": Ic.TERREMOTO, "color": Color("#ffb347"), "tecla": KEY_T,
	 "desc": "Hace temblar toda la arena. Mueve el ratón ARRIBA y ABAJO lo más rápido que puedas: cuanto más sacudas, más daño. El rival tiene que esperar a que acabes. Uno por duelo.",
	 "precio": 120, "duracion": 3.5, "dano_min": 8.0, "dano_max": 40.0, "sacudidas": 18, "recorrido": 45.0},
]


static func especial(id: String) -> Dictionary:
	for e in ESPECIALES:
		if e.id == id:
			return e
	return {}


## Los especiales que ya has comprado
static func especiales_de(progreso: Dictionary) -> Array:
	var r: Array = []
	for id in progreso.get("especiales", []):
		if not especial(String(id)).is_empty():
			r.append(String(id))
	return r
