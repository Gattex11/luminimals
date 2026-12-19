extends Control
## FONDO DE CONSOLA para el mapa y el catalogo, con los colores del juego (morado y naranja, como el menu):
## degradado morado, un resplandor naranja detras del centro, anillos de HUD que giran despacio, una reticula
## fina y lineas de barrido. Todo dibujado aqui (sin imagenes).

const ARRIBA := Color("#1e0b4a")
const ABAJO := Color("#5a26b8")
const NARANJA := Color("#ff8a1a")
const TRAZO := Color(1.0, 0.72, 0.42, 0.16)

var centro := Vector2(0.5, 0.5)          # donde se centran los anillos (fraccion de la pantalla)
var plano := false                       # sin resplandor ni anillos (que no de sensacion de profundidad)
var _t := 0.0


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _process(delta: float) -> void:
	_t += delta
	queue_redraw()


func _draw() -> void:
	var s := size
	# degradado vertical en franjas finas
	var n := 48
	for i in n:
		var y0 := s.y * i / n
		draw_rect(Rect2(0, y0, s.x, s.y / n + 1), ARRIBA.lerp(ABAJO, float(i) / (n - 1)))
	# resplandor naranja detras del centro (circulos superpuestos muy suaves)
	var cc := s * centro
	if plano:
		cc = Vector2(-99999, -99999)
	for k in 14:
		var rr := s.y * (0.62 - k * 0.035)
		draw_circle(cc, rr, Color(NARANJA, 0.018 + 0.004 * k))
	# reticula
	var paso := 64.0
	var x := fmod(_t * 6.0, paso)
	while x < s.x:
		draw_line(Vector2(x, 0), Vector2(x, s.y), Color(1, 1, 1, 0.025), 1.0)
		x += paso
	var y := 0.0
	while y < s.y:
		draw_line(Vector2(0, y), Vector2(s.x, y), Color(1, 1, 1, 0.025), 1.0)
		y += paso
	# anillos de HUD: arcos partidos que giran en sentidos opuestos
	var c := s * centro
	if plano:
		c = Vector2(-99999, -99999)
	var r0 := s.y * 0.3
	for k in 5:
		var r := r0 + k * s.y * 0.075
		var giro := _t * (0.05 + 0.02 * k) * (1 if k % 2 == 0 else -1)
		var trozos := 3 + k
		for j in trozos:
			var a := giro + TAU * j / trozos
			draw_arc(c, r, a, a + TAU / trozos * 0.72, 48, TRAZO, 3.0 if k % 2 == 0 else 7.0)
	# marcas en el anillo grande (como una esfera de reloj)
	for j in 48:
		var a := TAU * j / 48 + _t * 0.02
		var d := Vector2.from_angle(a)
		var largo := 14.0 if j % 4 == 0 else 6.0
		draw_line(c + d * (r0 * 1.9), c + d * (r0 * 1.9 + largo), TRAZO, 2.0)
	# barrido de luz que baja
	var by := fmod(_t * 90.0, s.y + 200.0) - 100.0
	draw_rect(Rect2(0, by, s.x, 60), Color(1, 1, 1, 0.025))
	# lineas de escaneo
	y = 0.0
	while y < s.y:
		draw_line(Vector2(0, y), Vector2(s.x, y), Color(0, 0, 0.1, 0.06), 1.0)
		y += 3.0
