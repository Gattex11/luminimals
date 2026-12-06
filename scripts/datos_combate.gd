extends RefCounted
## DATOS DEL COMBATE compartidos por el duelo (combate.gd) y el bestiario (ficha de ataques y stats).
## Cambia aqui un coste o un dano y se actualiza en los dos sitios.

## EQUILIBRIO: lo RAPIDO se paga (peor dano por energia: cuesta esquivarlo); lo LENTO se premia (mejor
## dano por energia: se ve venir y se puede esquivar o bloquear).
##   Pisoton 12/8 (0,67) · Salto 22/12 (0,55, el mas rapido) · Latido 28/20 (0,71, lento) · Sobrecarga 55/34 (0,62, lentisima)
const ATAQUES := [
	{"tecla": KEY_1, "tipo": "basico", "nombre": "Pisotón", "desc": "Pisa fuerte y suelta un anillo de chispas. El más barato.",
	 "anim": "ataque_pisoton", "vel": 1.2, "coste": 12.0, "dano": 8.0, "cd": 0.0, "pips": 1},
	{"tecla": KEY_2, "tipo": "distancia", "nombre": "Latido eléctrico", "desc": "Dispara una descarga desde el corazón. Lento, pero rinde mucho.",
	 "anim": "ataque_latido", "vel": 1.0, "coste": 28.0, "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_3, "tipo": "rapido", "nombre": "Salto relámpago", "desc": "Salta encima del rival entre rayos. Casi sin preparación: la velocidad se paga.",
	 "anim": "attack0", "vel": 1.45, "coste": 22.0, "dano": 12.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_4, "tipo": "fuerte", "nombre": "Sobrecarga", "desc": "Se carga hasta reventar en una tormenta. Devastador, pero agota.",
	 "anim": "ataque_sobrecarga", "vel": 1.0, "coste": 55.0, "dano": 34.0, "cd": 0.0, "pips": 4},
]

## El Skylance usa las mismas animaciones (en version voladora) y los mismos numeros: solo cambian
## los nombres y las descripciones, con ataques de agua en lugar de electricidad.
const ATAQUES_SKY := [
	{"tecla": KEY_1, "tipo": "basico", "nombre": "Coletazo", "desc": "Azota el aire con la cola y levanta una ola de espuma. El más barato.",
	 "anim": "ataque_pisoton", "vel": 1.2, "coste": 12.0, "dano": 8.0, "cd": 0.0, "pips": 1},
	{"tecla": KEY_2, "tipo": "distancia", "nombre": "Chorro a presión", "desc": "Dispara un chorro de agua desde el pico. Lento, pero rinde mucho.",
	 "anim": "ataque_latido", "vel": 1.0, "coste": 28.0, "dano": 20.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_3, "tipo": "rapido", "nombre": "Picado", "desc": "Se lanza en flecha con el pico por delante. Casi sin preparación: la velocidad se paga.",
	 "anim": "attack0", "vel": 1.45, "coste": 22.0, "dano": 12.0, "cd": 0.0, "pips": 2},
	{"tecla": KEY_4, "tipo": "fuerte", "nombre": "Maremoto", "desc": "Gira sobre sí mismo hasta levantar una ola enorme. Devastador, pero agota.",
	 "anim": "ataque_sobrecarga", "vel": 1.0, "coste": 55.0, "dano": 34.0, "cd": 0.0, "pips": 4},
]

## Criaturas con las que se puede combatir (Engine meta "luchador", lo elige el bestiario)
const LUCHADORES := {
	"lightdrog": {"ataques": ATAQUES, "glb": ["criaturas/propias/perro_dragon1.glb", "criaturas/propias/lightdrog_colt.glb",
		"criaturas/propias/lightdrog_max.glb"], "nombre": ["Lightdrog", "Lightdrog Colt", "Lightdrog Max"]},
	"skylance": {"ataques": ATAQUES_SKY, "glb": ["criaturas/propias/skylance_pup.glb"], "nombre": ["Skylance"],
		"escala_combate": 0.72},
}

const VIDA_BASE := 100.0
const ENERGIA_MAX := 100.0
const COSTE_ESQUIVA := 6.0
