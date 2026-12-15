extends Control
## Glifo dibujado a trazos luminosos (sin texto ni emojis) para la interfaz del duelo.
## tipo: "basico", "distancia", "rapido", "fuerte", "escudo" (o el glifo propio de un ataque: "maza")

var tipo := "basico"
var color := Color("#5fd4ff")
var activo := true          # se puede usar ahora
var recarga := 0.0          # 0..1 parte que falta por recargar (sector oscuro)
var pips := 1               # coste en energia (1-4 rayitas debajo)
var energia_ok := true
var tecla := ""             # numero pequeno en la esquina
# solo escudo: aviso de esquiva perfecta
var aviso := 0.0            # 0..1 lo cerca que esta el golpe enemigo
var en_ventana := false     # ahora un toque = esquiva perfecta
var pulsado := false
var _t := 0.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _process(delta: float) -> void:
	_t += delta
	queue_redraw()


func _trazo(pts: PackedVector2Array, c: Color, w: float, cerrado := false) -> void:
	if cerrado:
		pts.append(pts[0])
	draw_polyline(pts, Color(c, c.a * 0.22), w * 3.2, true)     # resplandor
	draw_polyline(pts, Color(c, c.a * 0.45), w * 1.8, true)
	draw_polyline(pts, c, w, true)


func _poligono(cx: Vector2, r: float, n: int, giro := 0.0) -> PackedVector2Array:
	var p := PackedVector2Array()
	for i in n:
		var a := giro + TAU * i / n
		p.append(cx + Vector2(cos(a), sin(a)) * r)
	return p


func _arco(cx: Vector2, r: float, a0: float, a1: float, n := 24) -> PackedVector2Array:
	var p := PackedVector2Array()
	for i in n + 1:
		var a := lerpf(a0, a1, float(i) / n)
		p.append(cx + Vector2(cos(a), sin(a)) * r)
	return p


func _draw() -> void:
	var c := size * 0.5
	var r := minf(size.x, size.y) * 0.34
	var col := color if activo else Color(0.45, 0.5, 0.58, 0.55)
	if tipo == "escudo" and pulsado:
		col = Color("#bff3ff")
	var w := maxf(2.0, r * 0.075)
	# marco comun: circulo de runas
	_trazo(_arco(c, r * 1.18, 0.0, TAU, 48), Color(col, 0.35), w * 0.5)
	for i in 6:
		var a := TAU * i / 6.0 + _t * 0.15
		var p0 := c + Vector2(cos(a), sin(a)) * r * 1.1
		var p1 := c + Vector2(cos(a), sin(a)) * r * 1.26
		_trazo(PackedVector2Array([p0, p1]), Color(col, 0.35), w * 0.5)
	match tipo:
		"basico":
			# dos colmillos que se cierran sobre un punto
			_trazo(PackedVector2Array([c + Vector2(-r * 0.75, -r * 0.7), c + Vector2(-r * 0.1, -r * 0.05), c + Vector2(-r * 0.62, r * 0.05)]), col, w)
			_trazo(PackedVector2Array([c + Vector2(r * 0.75, r * 0.7), c + Vector2(r * 0.1, r * 0.05), c + Vector2(r * 0.62, -r * 0.05)]), col, w)
			draw_circle(c, w * 0.9, col)
		"maza":
			# cola curvada que acaba en una maza de pinchos (Mazazo de cola)
			_trazo(_arco(c + Vector2(-r * 0.05, r * 0.15), r * 0.62, PI * 0.95, PI * 1.75, 18), col, w)
			var m := c + Vector2(r * 0.42, -r * 0.38)
			_trazo(_poligono(m, r * 0.2, 10), col, w * 0.9, true)
			for i in 6:
				var a := TAU * i / 6.0 + 0.3
				_trazo(PackedVector2Array([m + Vector2(cos(a), sin(a)) * r * 0.22, m + Vector2(cos(a), sin(a)) * r * 0.4]), col, w * 0.7)
			draw_circle(c + Vector2(r * 0.15, r * 0.55), w * 0.9, col)
		"distancia":
			# onda que nace de un nucleo y viaja en linea recta
			_trazo(_poligono(c + Vector2(-r * 0.55, 0), r * 0.22, 4, PI * 0.25), col, w, true)
			_trazo(PackedVector2Array([c + Vector2(-r * 0.3, 0), c + Vector2(r * 0.85, 0)]), col, w)
			_trazo(PackedVector2Array([c + Vector2(r * 0.55, -r * 0.3), c + Vector2(r * 0.85, 0), c + Vector2(r * 0.55, r * 0.3)]), col, w)
			_trazo(_arco(c + Vector2(r * 0.1, 0), r * 0.45, -0.7, 0.7, 10), Color(col, 0.7), w * 0.7)
		"rapido":
			# tres cortes en zigzag (golpe veloz)
			for k in 3:
				var dx := (k - 1) * r * 0.42
				_trazo(PackedVector2Array([c + Vector2(dx - r * 0.18, -r * 0.7), c + Vector2(dx + r * 0.12, -r * 0.05),
					c + Vector2(dx - r * 0.12, r * 0.05), c + Vector2(dx + r * 0.18, r * 0.7)]), Color(col, 1.0 - k * 0.18), w)
		"fuerte":
			# rombo con nucleo y ocho puntas de energia
			_trazo(_poligono(c, r * 0.5, 4, PI * 0.5), col, w, true)
			_trazo(_poligono(c, r * 0.22, 4), col, w * 0.8, true)
			for i in 8:
				var a := TAU * i / 8.0 + PI / 8.0
				var largo := r * (0.95 if i % 2 == 0 else 0.75)
				_trazo(PackedVector2Array([c + Vector2(cos(a), sin(a)) * r * 0.58, c + Vector2(cos(a), sin(a)) * largo]), col, w * 0.8)
		"escudo":
			_trazo(_poligono(c, r * 0.8, 6, PI / 6.0), col, w, true)
			_trazo(_poligono(c, r * 0.42, 6, PI / 6.0), Color(col, 0.8), w * 0.8, true)
			for i in 3:
				var a := PI / 6.0 + TAU * i / 3.0
				_trazo(PackedVector2Array([c + Vector2(cos(a), sin(a)) * r * 0.42, c + Vector2(cos(a), sin(a)) * r * 0.8]), Color(col, 0.8), w * 0.7)
	# recarga: sector oscuro que se va abriendo
	if recarga > 0.001:
		var pts := PackedVector2Array([c])
		var n := 32
		for i in n + 1:
			var a := -PI * 0.5 + TAU * recarga * float(i) / n
			pts.append(c + Vector2(cos(a), sin(a)) * r * 1.3)
		draw_colored_polygon(pts, Color(0.02, 0.03, 0.06, 0.62))
	# coste: rayitas debajo
	if tipo != "escudo":
		for i in pips:
			var x := c.x + (i - (pips - 1) * 0.5) * r * 0.32
			var y := size.y - r * 0.18
			var pc := Color("#5bc8ff") if energia_ok else Color("#ff6b5a")
			draw_line(Vector2(x - r * 0.1, y), Vector2(x + r * 0.1, y), pc, w * 0.9, true)
	if tecla != "":
		draw_string(get_theme_default_font(), Vector2(6, 44), tecla, HORIZONTAL_ALIGNMENT_LEFT, -1, 52, Color(1, 1, 1, 0.5))   # letra minima 52
	# escudo: anillo que se cierra sobre el glifo cuando llega un golpe; brilla en la ventana perfecta
	if tipo == "escudo" and aviso > 0.0:
		var rr := r * (1.2 + 1.6 * (1.0 - aviso))
		var ca := Color("#7fe8ff") if en_ventana else Color(1, 0.75, 0.4, 0.4 + 0.5 * aviso)
		var ww := w * (1.6 if en_ventana else 0.9)
		if en_ventana:
			ca.a = 0.75 + 0.25 * sin(_t * 40.0)
		_trazo(_arco(c, rr, 0.0, TAU, 56), ca, ww)
