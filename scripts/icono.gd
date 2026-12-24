extends Control
## ICONOS DIBUJADOS (sin emojis ni fuentes): se ven grandes y nitidos, tambien con el filtro PSP.
## Uso: Icono.crear("dano", Color.ORANGE, 44)  ·  tipos: dano, raton, tecla, duelo, chispa, candado, ok,
##      vida, energia, fuerza, tiempo, historia, caza, copa, regalo, agua, sombra, tierra, fuego, lupa, ojo, casa, mapa
## "tecla" dibuja una tecla con la letra de `texto`.

var tipo := "dano"
var col := Color.WHITE
var texto := ""


static func crear(t: String, c: Color, lado := 44.0, txt := "") -> Control:
	var i = load("res://scripts/icono.gd").new()
	i.tipo = t
	i.col = c
	i.texto = txt
	i.custom_minimum_size = Vector2(lado, lado)
	i.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return i


func _draw() -> void:
	var s := minf(size.x, size.y)
	var o := (size - Vector2(s, s)) * 0.5
	var c := o + Vector2(s, s) * 0.5
	var g := maxf(2.0, s * 0.08)                          # grosor de linea
	match tipo:
		"dano":                                           # estallido de 8 puntas
			_estrella(c, s * 0.48, s * 0.22, 8, col)
			_estrella(c, s * 0.24, s * 0.1, 8, col.lightened(0.6))
		"chispa":                                         # destello de 4 puntas
			_estrella(c, s * 0.48, s * 0.12, 4, col)
		"raton":                                          # raton con flechas arriba y abajo
			var r := Rect2(c + Vector2(-s * 0.16, -s * 0.2), Vector2(s * 0.32, s * 0.44))
			draw_rect(r, col, false, g)
			draw_line(r.position + Vector2(r.size.x * 0.5, 0), r.position + Vector2(r.size.x * 0.5, r.size.y * 0.35), col, g)
			for dy in [-1.0, 1.0]:
				var p := c + Vector2(s * 0.36, dy * s * 0.36)
				draw_colored_polygon(PackedVector2Array([p, p + Vector2(-s * 0.1, -dy * s * 0.14), p + Vector2(s * 0.1, -dy * s * 0.14)]), col)
			draw_line(c + Vector2(s * 0.36, -s * 0.24), c + Vector2(s * 0.36, s * 0.24), col, g)
		"tecla":                                          # tecla con su letra
			var r := Rect2(o + Vector2(s * 0.08, s * 0.08), Vector2(s * 0.84, s * 0.84))
			draw_rect(r, Color(col, 0.18))
			draw_rect(r, col, false, g)
			draw_rect(Rect2(r.position + Vector2(0, r.size.y * 0.82), Vector2(r.size.x, r.size.y * 0.18)), Color(col, 0.5))
			var f := get_theme_default_font()
			var tam := int(s * 0.72)                      # a 72 px de lado, la letra sale a 52
			var w := f.get_string_size(texto, HORIZONTAL_ALIGNMENT_LEFT, -1, tam).x
			draw_string(f, Vector2(c.x - w * 0.5, c.y + tam * 0.3), texto, HORIZONTAL_ALIGNMENT_LEFT, -1, tam, col)
		"duelo":                                          # dos espadas cruzadas
			for sg in [-1.0, 1.0]:
				var a := c + Vector2(-sg * s * 0.38, s * 0.38)
				var b := c + Vector2(sg * s * 0.34, -s * 0.34)
				draw_line(a, b, col, g * 1.3)
				var m := a.lerp(b, 0.22)
				var n := Vector2(b - a).orthogonal().normalized() * s * 0.12
				draw_line(m - n, m + n, col, g)
		"candado":
			var r := Rect2(c + Vector2(-s * 0.3, -s * 0.05), Vector2(s * 0.6, s * 0.45))
			draw_rect(r, col)
			draw_arc(c + Vector2(0, -s * 0.05), s * 0.2, PI, TAU, 16, col, g * 1.2)
		"ok":
			draw_polyline(PackedVector2Array([c + Vector2(-s * 0.32, 0), c + Vector2(-s * 0.08, s * 0.26), c + Vector2(s * 0.36, -s * 0.28)]), col, g * 1.6)
		"tierra":                                         # piramide con su cara en sombra y dos hiladas
			var pi := c + Vector2(0, -s * 0.42)
			draw_colored_polygon(PackedVector2Array([pi, c + Vector2(s * 0.1, s * 0.36), c + Vector2(-s * 0.46, s * 0.3)]), col)
			draw_colored_polygon(PackedVector2Array([pi, c + Vector2(s * 0.46, s * 0.22), c + Vector2(s * 0.1, s * 0.36)]), col.darkened(0.35))
			for k in [0.38, 0.7]:
				draw_line(pi.lerp(c + Vector2(-s * 0.46, s * 0.3), k), pi.lerp(c + Vector2(s * 0.1, s * 0.36), k), col.darkened(0.45), g * 0.5)
		"fuego":                                          # llama con su corazon mas oscuro
			var ll := PackedVector2Array()
			for q in [[0.03, -0.47], [0.14, -0.28], [0.18, -0.15], [0.27, -0.25], [0.35, -0.03], [0.33, 0.18], [0.21, 0.36], [0, 0.44],
					[-0.21, 0.36], [-0.33, 0.18], [-0.31, -0.03], [-0.17, -0.22], [-0.04, -0.33]]:
				ll.append(c + Vector2(q[0], q[1]) * s)
			draw_colored_polygon(ll, col)
			draw_colored_polygon(PackedVector2Array([c + Vector2(s * 0.02, -s * 0.06), c + Vector2(s * 0.17, s * 0.18), c + Vector2(s * 0.09, s * 0.35),
				c + Vector2(-s * 0.09, s * 0.35), c + Vector2(-s * 0.17, s * 0.18)]), col.darkened(0.4))
		"vida":                                           # corazon
			draw_circle(c + Vector2(-s * 0.17, -s * 0.1), s * 0.2, col)
			draw_circle(c + Vector2(s * 0.17, -s * 0.1), s * 0.2, col)
			draw_colored_polygon(PackedVector2Array([c + Vector2(-s * 0.36, -s * 0.03), c + Vector2(s * 0.36, -s * 0.03), c + Vector2(0, s * 0.4)]), col)
		"energia":                                        # rayo
			draw_colored_polygon(PackedVector2Array([c + Vector2(s * 0.08, -s * 0.46), c + Vector2(-s * 0.26, s * 0.06),
				c + Vector2(-s * 0.02, s * 0.06), c + Vector2(-s * 0.1, s * 0.46), c + Vector2(s * 0.26, -s * 0.08),
				c + Vector2(s * 0.02, -s * 0.08)]), col)
		"fuerza":                                         # puno: bloque con nudillos
			draw_rect(Rect2(c + Vector2(-s * 0.3, -s * 0.12), Vector2(s * 0.6, s * 0.42)), col)
			for k in 4:
				draw_circle(c + Vector2(-s * 0.225 + k * s * 0.15, -s * 0.14), s * 0.08, col)
		"tiempo":                                         # reloj
			draw_arc(c, s * 0.4, 0, TAU, 32, col, g)
			draw_line(c, c + Vector2(0, -s * 0.28), col, g)
			draw_line(c, c + Vector2(s * 0.2, 0), col, g)
		"historia":                                       # libro abierto
			draw_colored_polygon(PackedVector2Array([c + Vector2(0, -s * 0.22), c + Vector2(-s * 0.42, -s * 0.32),
				c + Vector2(-s * 0.42, s * 0.28), c + Vector2(0, s * 0.36)]), col)
			draw_colored_polygon(PackedVector2Array([c + Vector2(0, -s * 0.22), c + Vector2(s * 0.42, -s * 0.32),
				c + Vector2(s * 0.42, s * 0.28), c + Vector2(0, s * 0.36)]), col.darkened(0.25))
		"caza":                                           # diana
			for k in 3:
				draw_arc(c, s * (0.44 - k * 0.14), 0, TAU, 32, col, g)
			draw_circle(c, s * 0.06, col)
		"copa":
			draw_colored_polygon(PackedVector2Array([c + Vector2(-s * 0.3, -s * 0.38), c + Vector2(s * 0.3, -s * 0.38),
				c + Vector2(s * 0.2, s * 0.02), c + Vector2(-s * 0.2, s * 0.02)]), col)
			draw_rect(Rect2(c + Vector2(-s * 0.05, 0), Vector2(s * 0.1, s * 0.24)), col)
			draw_rect(Rect2(c + Vector2(-s * 0.22, s * 0.24), Vector2(s * 0.44, s * 0.1)), col)
		"regalo":
			draw_rect(Rect2(c + Vector2(-s * 0.36, -s * 0.12), Vector2(s * 0.72, s * 0.5)), col)
			draw_rect(Rect2(c + Vector2(-s * 0.4, -s * 0.26), Vector2(s * 0.8, s * 0.16)), col.lightened(0.2))
			draw_rect(Rect2(c + Vector2(-s * 0.05, -s * 0.26), Vector2(s * 0.1, s * 0.64)), Color(1, 1, 1, 0.8))
		"lupa":                                           # ampliar
			draw_arc(c + Vector2(-s * 0.08, -s * 0.08), s * 0.26, 0, TAU, 28, col, g * 1.2)
			draw_line(c + Vector2(s * 0.12, s * 0.12), c + Vector2(s * 0.4, s * 0.4), col, g * 1.8)
		"ojo":                                            # ver
			var pts := PackedVector2Array()
			for k in 25:
				var a := PI * k / 24.0
				pts.append(c + Vector2(cos(a) * s * 0.44, -sin(a) * s * 0.26))
			for k in 25:
				var a := PI * k / 24.0
				pts.append(c + Vector2(-cos(a) * s * 0.44, sin(a) * s * 0.26))
			draw_colored_polygon(pts, Color(col, 0.25))
			draw_polyline(pts, col, g)
			draw_circle(c, s * 0.15, col)
		"casa":                                           # base
			draw_colored_polygon(PackedVector2Array([c + Vector2(0, -s * 0.42), c + Vector2(s * 0.44, -s * 0.02),
				c + Vector2(-s * 0.44, -s * 0.02)]), col)
			draw_rect(Rect2(c + Vector2(-s * 0.3, -s * 0.04), Vector2(s * 0.6, s * 0.42)), col)
			draw_rect(Rect2(c + Vector2(-s * 0.08, s * 0.14), Vector2(s * 0.16, s * 0.24)), Color(0, 0, 0, 0.45))
		"mapa":                                           # globo
			draw_arc(c, s * 0.4, 0, TAU, 32, col, g)
			draw_line(c + Vector2(-s * 0.4, 0), c + Vector2(s * 0.4, 0), col, g * 0.8)
			draw_arc(c, s * 0.4, -PI * 0.5, PI * 0.5, 16, col, g * 0.8)
			draw_set_transform(c, 0, Vector2(0.45, 1))
			draw_arc(Vector2.ZERO, s * 0.4, 0, TAU, 24, col, g * 0.8 / 0.45)
			draw_set_transform(Vector2.ZERO)
		"agua":                                           # gota
			draw_circle(c + Vector2(0, s * 0.12), s * 0.26, col)
			draw_colored_polygon(PackedVector2Array([c + Vector2(0, -s * 0.44), c + Vector2(-s * 0.24, s * 0.04),
				c + Vector2(s * 0.24, s * 0.04)]), col)
		"sombra":                                         # luna creciente
			draw_circle(c, s * 0.38, col)
			draw_circle(c + Vector2(s * 0.16, -s * 0.1), s * 0.32, Color(0.12, 0.05, 0.25))
		_:
			draw_circle(c, s * 0.3, col)


func _estrella(c: Vector2, r1: float, r2: float, puntas: int, color: Color) -> void:
	var pts := PackedVector2Array()
	for k in puntas * 2:
		var a := -PI * 0.5 + k * PI / puntas
		pts.append(c + Vector2(cos(a), sin(a)) * (r1 if k % 2 == 0 else r2))
	draw_colored_polygon(pts, color)
