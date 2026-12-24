extends Control
## HUD de un luchador dibujada a mano: emblema hexagonal con el glifo de su elemento,
## placa con el nombre, barra de vida segmentada (con "rastro" del daño) y barra de estamina electrica.
## derecha = true -> el emblema va a la derecha y las barras crecen hacia la izquierda.

var nombre := "Lightdrog"
var color := Color("#4fb3ff")
var derecha := false
var fuego := false             # emblema: llama (tipo Fuego)
var tierra := false            # emblema: piramide (tipo Tierra)
var agua := false              # emblema: gota (tipo Agua) en lugar del rayo (tipo Electrico)
var vida := 100.0
var vida_max := 100.0
var energia := 40.0
var energia_max := 100.0
var falta_energia := false    # parpadea si no llega para lo que se ha intentado
var _rastro := 100.0          # vida "fantasma" que baja con retraso
var _golpe := 0.0             # destello al recibir dano
var _t := 0.0
var _vida_antes := 100.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	custom_minimum_size = Vector2(470, 104)


func _process(delta: float) -> void:
	_t += delta
	if vida < _vida_antes - 0.01:
		_golpe = 1.0
	if vida > _rastro:
		_rastro = vida
	_vida_antes = vida
	_rastro = move_toward(_rastro, vida, delta * 35.0 * (0.0 if _golpe > 0.6 else 1.0))
	_golpe = maxf(0.0, _golpe - delta * 2.5)
	queue_redraw()


func _x(x: float) -> float:
	return size.x - x if derecha else x


func _para(x0: float, y0: float, ancho: float, alto: float, incl: float) -> PackedVector2Array:
	# paralelogramo inclinado (en espejo si va a la derecha)
	var p := PackedVector2Array([Vector2(x0 + incl, y0), Vector2(x0 + ancho + incl, y0),
		Vector2(x0 + ancho, y0 + alto), Vector2(x0, y0 + alto)])
	for i in p.size():
		p[i].x = _x(p[i].x)
	return p


func _hex(c: Vector2, r: float) -> PackedVector2Array:
	var p := PackedVector2Array()
	for i in 6:
		var a := PI / 6.0 + TAU * i / 6.0
		p.append(c + Vector2(cos(a), sin(a)) * r)
	return p


func _draw() -> void:
	var font := get_theme_default_font()
	var pct := clampf(vida / maxf(vida_max, 1.0), 0.0, 1.0)
	var bajo := pct <= 0.25
	var latido := 0.5 + 0.5 * sin(_t * (9.0 if bajo else 2.0))

	# ---- emblema hexagonal con el glifo del elemento (rayo)
	var ec := Vector2(_x(48), 62)
	var hx := _hex(ec, 44)
	draw_colored_polygon(hx, Color(0.05, 0.07, 0.11, 0.95))
	var borde := color.lerp(Color("#ff5a4d"), latido * 0.8) if bajo else color
	var hc := hx.duplicate()
	hc.append(hx[0])
	draw_polyline(hc, Color(borde, 0.25), 9.0, true)
	draw_polyline(hc, borde, 3.0, true)
	var hi := _hex(ec, 34)
	hi.append(hi[0])
	draw_polyline(hi, Color(color, 0.35), 1.5, true)
	var s := 1.0 if not derecha else -1.0
	var rayo := PackedVector2Array([ec + Vector2(6 * s, -24), ec + Vector2(-9 * s, 3), ec + Vector2(2 * s, 3),
		ec + Vector2(-6 * s, 24), ec + Vector2(11 * s, -4), ec + Vector2(0, -4), ec + Vector2(6 * s, -24)])
	if agua:
		# gota: punta arriba y panza redonda
		rayo = PackedVector2Array([ec + Vector2(0, -25)])
		for i in 17:                                   # de arriba a la derecha, por abajo, hasta arriba a la izquierda
			var a := -PI / 6.0 + (4.0 * PI / 3.0) * i / 16.0
			rayo.append(ec + Vector2(0, 6) + Vector2(cos(a), sin(a)) * 14.0)
	if tierra:
		rayo = PackedVector2Array([ec + Vector2(0, -23), ec + Vector2(25, 16), ec + Vector2(-25, 16)])
	if fuego:                                          # llama: punta ladeada, lengua a un lado y panza
		rayo = PackedVector2Array()
		for q in [[2, -27], [8, -16], [10, -9], [15, -14], [19, -2], [18, 9], [12, 19], [0, 24], [-12, 19], [-18, 9], [-17, -2], [-9, -12], [-2, -18]]:
			rayo.append(ec + Vector2(q[0], q[1]))
	draw_colored_polygon(rayo, Color(color.lightened(0.4), 0.9 if not _golpe > 0 else 1.0))
	if tierra:                                         # la arista y la cara en sombra
		draw_colored_polygon(PackedVector2Array([ec + Vector2(0, -23), ec + Vector2(25, 16), ec + Vector2(6, 16)]), Color(0, 0, 0, 0.35))
	if fuego:
		draw_colored_polygon(PackedVector2Array([ec + Vector2(1, -4), ec + Vector2(9, 9), ec + Vector2(5, 18), ec + Vector2(-5, 18), ec + Vector2(-9, 9)]), Color(0, 0, 0, 0.35))
	if _golpe > 0.0:
		draw_colored_polygon(hx, Color(1, 1, 1, _golpe * 0.35))

	# ---- vida: el NUMERO grande arriba (letra minima 52; el nombre ya no: se ve la criatura) y 10 segmentos
	var x0 := 96.0
	var y0 := 56.0
	var ancho_total := 330.0
	var n := 10
	var gap := 4.0
	var w := (ancho_total - gap * (n - 1)) / n
	var cv := Color("#57e07a") if pct > 0.5 else (Color("#ffc94d") if pct > 0.25 else Color("#ff5a4d"))
	if bajo:
		cv = cv.lerp(Color.WHITE, latido * 0.25)
	var rastro_pct := clampf(_rastro / maxf(vida_max, 1.0), 0.0, 1.0)
	for i in n:
		var a := float(i) / n
		var b := float(i + 1) / n
		var xs := x0 + i * (w + gap)
		draw_colored_polygon(_para(xs, y0, w, 26, 9), Color(1, 1, 1, 0.07))
		# rastro blanco del dano reciente
		var fr := clampf((rastro_pct - a) / (b - a), 0.0, 1.0)
		if fr > 0.0:
			draw_colored_polygon(_para(xs, y0, w * fr, 26, 9), Color(1, 0.95, 0.85, 0.55))
		var f := clampf((pct - a) / (b - a), 0.0, 1.0)
		if f > 0.0:
			draw_colored_polygon(_para(xs, y0, w * f, 26, 9), cv)
			draw_colored_polygon(_para(xs, y0, w * f, 8, 9), Color(1, 1, 1, 0.22))     # brillo de arriba
	var vt := "%d" % ceili(vida)
	var vw := font.get_string_size(vt, HORIZONTAL_ALIGNMENT_LEFT, -1, 52).x
	var vx := _x(x0 + 6) - (vw if derecha else 0.0)
	draw_string_outline(font, Vector2(vx, y0 - 8), vt, HORIZONTAL_ALIGNMENT_LEFT, -1, 52, 8, Color(0, 0, 0, 0.75))
	draw_string(font, Vector2(vx, y0 - 8), vt, HORIZONTAL_ALIGNMENT_LEFT, -1, 52, cv.lightened(0.3))

	# ---- estamina: barra electrica con franjas que corren
	var ey := 90.0
	var ew := 300.0
	var epct := clampf(energia / maxf(energia_max, 1.0), 0.0, 1.0)
	draw_colored_polygon(_para(x0, ey, ew, 12, 6), Color(1, 1, 1, 0.07))
	var ecol := Color("#5bc8ff")
	if falta_energia:
		ecol = ecol.lerp(Color("#ff6b5a"), 0.5 + 0.5 * sin(_t * 30.0))
	if epct > 0.0:
		draw_colored_polygon(_para(x0, ey, ew * epct, 12, 6), Color(ecol, 0.9))
		var paso := 18.0
		var off := fmod(_t * 60.0, paso)
		var xx := -paso + off
		while xx < ew * epct - 4.0:
			var a0 := maxf(xx, 0.0)
			var a1 := minf(xx + 6.0, ew * epct)
			if a1 > a0:
				draw_colored_polygon(_para(x0 + a0, ey, a1 - a0, 12, 6), Color(1, 1, 1, 0.28))
			xx += paso
	# marcas cada cuarto de estamina
	for q in [0.25, 0.5, 0.75]:
		var mx := _x(x0 + ew * q + 3)
		draw_line(Vector2(mx, ey - 2), Vector2(mx, ey + 14), Color(0.02, 0.03, 0.06, 0.8), 2.0)
