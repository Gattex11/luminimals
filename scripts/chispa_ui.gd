extends Control
## Chispa (moneda del juego): estrella de cuatro puntas luminosa que gira y titila.
## Se usa suelta (vuela al contador) y como icono del contador.

var radio := 9.0
var color := Color("#ffe27a")
var _t := 0.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_t = randf() * 10.0


func _process(delta: float) -> void:
	_t += delta
	queue_redraw()


func _draw() -> void:
	var c := size * 0.5
	var r := radio * (1.0 + 0.12 * sin(_t * 18.0))
	var giro := _t * 2.5
	draw_circle(c, r * 1.6, Color(color, 0.16))
	draw_circle(c, r * 0.9, Color(color, 0.28))
	var p := PackedVector2Array()
	for i in 8:
		var a := giro + TAU * i / 8.0
		var rr := r if i % 2 == 0 else r * 0.32
		p.append(c + Vector2(cos(a), sin(a)) * rr)
	draw_colored_polygon(p, color)
	draw_circle(c, r * 0.22, Color(1, 1, 1, 0.95))
