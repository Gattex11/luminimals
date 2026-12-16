extends HBoxContainer
## BARRA DE STAT para las fichas (bestiario, catalogo, torneo...): se lee de un vistazo, tambien con el filtro PSP.
##   [icono]  ▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▯▯▯▯▯   600
## Un icono dibujado (no la palabra), la barra por segmentos (llena segun lo cerca que este del mejor del juego)
## y el NUMERO a 52 px (la letra minima del juego). El nombre de la stat sale en el modo ayuda (F1).
## Uso: BarraStat.crear("vida", "600", BarraStat.parte("vida", 600.0), Color("#ff7a8a"), "Vida")

const SEGMENTOS := 12
const LETRA := 52

## Lo que vale la mejor criatura del juego en cada stat (la forma oscura, con su bonus): la barra llena
const TOPE := {"vida": 760.0, "energia": 160.0, "regen": 5.0, "fuerza": 2.7}   # Max Oscuro: 630 x1,2 y 2,25 x1,2

var col := Color.WHITE
var frac := 0.0
var _barra: Control


static func crear(icono: String, valor: String, fraccion: float, color: Color, ayuda := "", lado := 52.0) -> HBoxContainer:
	var b = load("res://scripts/barra_stat.gd").new()
	b.col = color
	b.frac = clampf(fraccion, 0.0, 1.0)
	b.add_theme_constant_override("separation", 12)
	b.tooltip_text = ayuda
	var ic = load("res://scripts/icono.gd").crear(icono, color, lado)
	b.add_child(ic)
	var centro := VBoxContainer.new()
	centro.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	centro.alignment = BoxContainer.ALIGNMENT_CENTER
	b.add_child(centro)
	b._barra = Control.new()
	b._barra.custom_minimum_size = Vector2(0, lado * 0.42)
	b._barra.draw.connect(b._dibujar)
	centro.add_child(b._barra)
	if ayuda != "":
		var a = load("res://scripts/filtro_psp.gd").texto_ayuda(ayuda, 16, color)
		a.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
		centro.add_child(a)
	var num := Label.new()
	num.text = valor
	num.add_theme_font_size_override("font_size", LETRA)
	num.add_theme_color_override("font_color", Color.WHITE)
	num.add_theme_color_override("font_outline_color", Color(color.darkened(0.7), 0.9))
	num.add_theme_constant_override("outline_size", 8)
	num.custom_minimum_size.x = 120
	num.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	b.add_child(num)
	return b


## Fraccion de la barra para una stat (clave de TOPE)
static func parte(clave: String, valor: float) -> float:
	return valor / float(TOPE[clave])


func _dibujar() -> void:
	var s := _barra.size
	var hueco := 4.0
	var ancho := (s.x - hueco * (SEGMENTOS - 1)) / SEGMENTOS
	var llenos := frac * SEGMENTOS
	for i in SEGMENTOS:
		var r := Rect2(i * (ancho + hueco), 0, ancho, s.y)
		_barra.draw_rect(r, Color(1, 1, 1, 0.1))                           # hueco vacio
		var f := clampf(llenos - i, 0.0, 1.0)
		if f > 0.0:
			var lleno := Rect2(r.position, Vector2(r.size.x * f, r.size.y))
			_barra.draw_rect(lleno, col)
			_barra.draw_rect(Rect2(lleno.position, Vector2(lleno.size.x, s.y * 0.35)), Color(1, 1, 1, 0.3))   # brillo arriba
