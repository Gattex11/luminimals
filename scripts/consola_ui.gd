extends RefCounted
## Piezas de la interfaz de CONSOLA compartidas por el MAPA y el CATALOGO:
##   cabecera(): barra clara arriba con tres pestanas (la de en medio, la actual, en amarillo) y chevrones
##               rojos con su tecla (Q / E) para saltar a la pestana de al lado
##   pie():      barra clara abajo con atajos ("tecla + texto", clicables) a los lados y un texto en medio
##   flecha():   triangulos amarillos a los lados de la pantalla (cambiar de pagina / de destino)
## Todo dibujado con StyleBox (sin imagenes). Letra minima 52 (se lee con el filtro PSP): las vecinas son iconos
## y los atajos, una tecla y un icono (lo que hacen, en la ayuda del raton).

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const L := 52
const Icono := preload("res://scripts/icono.gd")
## Teclas largas, en corto
const TECLA_CORTA := {"Espacio": Ic.ESPACIO, "Enter": Ic.INTRO}
## Que icono lleva cada atajo de la barra de abajo
const ATAJO_ICONO := {"Ir a cazar": "caza", "Ampliar": "lupa", "Ver Luminimal": "ojo", "Base": "casa",
	"Tienda": "chispa", "Entrar": "ok"}

const CLARO := Color("#dfe7fb")
const CLARO2 := Color("#b9c6ee")
const TINTA := Color("#2a3a7a")
const AMARILLO := Color("#ffe23a")
const ROJO := Color("#e2323f")
const VERDE := Color("#c6ff3a")

## Pestanas de la consola, en orden (Q va a la de la izquierda, E a la de la derecha)
const PESTANAS := [
	{"id": "menu", "texto": "MENÚ", "icono": "casa", "escena": "res://menu.tscn"},
	{"id": "mapa", "texto": "MAPA", "icono": "mapa", "escena": "res://mapa.tscn"},
	{"id": "catalogo", "texto": "CATÁLOGO", "icono": "ojo", "escena": "res://catalogo.tscn"},
	{"id": "tienda", "texto": "TIENDA", "icono": "chispa", "escena": "res://tienda.tscn"},
]


static func fuente(peso: int) -> Font:
	var fv := FontVariation.new()
	if ResourceLoader.exists("res://fuentes/Exo2-Italic.ttf"):
		fv.base_font = load("res://fuentes/Exo2-Italic.ttf")
		var ts := TextServerManager.get_primary_interface()
		fv.variation_opentype = {ts.name_to_tag("wght"): peso}
	return fv


static func etiqueta(texto: String, tam: int, col: Color, peso := 800, borde := 0, col_borde := Color.BLACK) -> Label:
	var l := Label.new()
	l.text = texto
	l.add_theme_font_override("font", fuente(peso))
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", col)
	if borde > 0:
		l.add_theme_constant_override("outline_size", borde)
		l.add_theme_color_override("font_outline_color", col_borde)
	return l


static func _barra(abajo: bool) -> Panel:
	var p := Panel.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = CLARO
	sb.border_color = CLARO2
	sb.set_border_width_all(0)
	if abajo:
		sb.border_width_top = 4
	else:
		sb.border_width_bottom = 4
	sb.shadow_color = Color(0, 0, 0.2, 0.35)
	sb.shadow_size = 10
	p.add_theme_stylebox_override("panel", sb)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return p


## Chevron rojo con la tecla (Q o E) dentro, en una esquina de la cabecera
static func _chevron(izq: bool, tecla: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = ((Ic.CHEVRON_IZQ + " ") + tecla) if izq else (tecla + (" " + Ic.CHEVRON_DER))
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", fuente(900))
	b.add_theme_font_size_override("font_size", L)
	for est in ["font_color", "font_hover_color", "font_pressed_color"]:
		b.add_theme_color_override(est, Color.WHITE)
	for est in ["normal", "hover", "pressed"]:
		var sb := StyleBoxFlat.new()
		sb.bg_color = ROJO.lightened(0.15) if est == "hover" else ROJO
		sb.skew = Vector2(-0.35 if izq else 0.35, 0)
		sb.set_corner_radius_all(4)
		sb.border_color = Color("#ffb3b8")
		sb.set_border_width_all(2)
		b.add_theme_stylebox_override(est, sb)
	b.pressed.connect(cb)
	return b


## Cabecera con las pestanas: la actual en el centro en amarillo; a los lados, sus vecinas.
## Devuelve el Panel (anclado arriba). ir: Callable(escena) para cambiar de pantalla con fundido.
static func cabecera(padre: Control, actual: String, ir: Callable) -> Panel:
	var k := 0
	for i in PESTANAS.size():
		if PESTANAS[i].id == actual:
			k = i
	var p := _barra(false)
	p.set_anchors_preset(Control.PRESET_TOP_WIDE)
	p.offset_bottom = 96
	padre.add_child(p)
	var centro := etiqueta(PESTANAS[k].texto, 64, AMARILLO, 900, 10, TINTA)
	centro.set_anchors_preset(Control.PRESET_CENTER_TOP)
	centro.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	centro.offset_left = -360; centro.offset_right = 360; centro.offset_top = 4
	p.add_child(centro)
	if k > 0:                                    # vecina de la izquierda: Q y su icono
		var izq := Icono.crear(PESTANAS[k - 1].icono, TINTA.lightened(0.2), 64.0)
		izq.position = Vector2(160, 16)
		izq.tooltip_text = PESTANAS[k - 1].texto
		izq.mouse_filter = Control.MOUSE_FILTER_PASS
		p.add_child(izq)
		var ch := _chevron(true, "Q", func(): ir.call(PESTANAS[k - 1].escena))
		ch.position = Vector2(14, 12); ch.size = Vector2(130, 72)
		ch.tooltip_text = PESTANAS[k - 1].texto
		p.add_child(ch)
	if k < PESTANAS.size() - 1:                  # vecina de la derecha: su icono y E
		var der := Icono.crear(PESTANAS[k + 1].icono, TINTA.lightened(0.2), 64.0)
		der.set_anchors_preset(Control.PRESET_TOP_RIGHT)
		der.offset_left = -224; der.offset_right = -160; der.offset_top = 16; der.offset_bottom = 80
		der.tooltip_text = PESTANAS[k + 1].texto
		der.mouse_filter = Control.MOUSE_FILTER_PASS
		p.add_child(der)
		var ch := _chevron(false, "E", func(): ir.call(PESTANAS[k + 1].escena))
		ch.set_anchors_preset(Control.PRESET_TOP_RIGHT)
		ch.offset_left = -144; ch.offset_right = -14; ch.offset_top = 12; ch.offset_bottom = 84
		ch.tooltip_text = PESTANAS[k + 1].texto
		p.add_child(ch)
	return p


## Atajo de la barra de abajo: tecla + icono de lo que hace (clicable; el texto, en la ayuda del raton)
static func atajo(tecla: String, texto: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = TECLA_CORTA.get(tecla, tecla)
	b.tooltip_text = "%s  (%s)" % [texto, tecla]
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", fuente(800))
	b.add_theme_font_size_override("font_size", L)
	b.custom_minimum_size = Vector2(0, 72)
	if ATAJO_ICONO.has(texto):
		var ic := Icono.crear(ATAJO_ICONO[texto], TINTA, 52.0)
		var h := HBoxContainer.new()                        # tecla + icono, dibujado encima del boton
		h.mouse_filter = Control.MOUSE_FILTER_IGNORE
		h.set_anchors_and_offsets_preset(Control.PRESET_RIGHT_WIDE)
		h.offset_left = -64; h.offset_right = -6
		h.alignment = BoxContainer.ALIGNMENT_CENTER
		h.add_child(ic)
		b.add_child(h)
	b.add_theme_color_override("font_color", TINTA)
	b.add_theme_color_override("font_hover_color", Color("#1030c0"))
	b.add_theme_color_override("font_pressed_color", Color("#1030c0"))
	for est in ["normal", "hover", "pressed"]:
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(1, 1, 1, 0.0 if est == "normal" else 0.6)
		sb.set_corner_radius_all(6)
		sb.content_margin_left = 12; sb.content_margin_right = 12 + (66 if ATAJO_ICONO.has(texto) else 0)
		b.add_theme_stylebox_override(est, sb)
	b.pressed.connect(cb)
	return b


## Barra de abajo: atajos a la izquierda y a la derecha ([[tecla, texto, cb], ...]) y un texto en medio.
## Devuelve la etiqueta del medio (para cambiarla: pagina, destino...).
static func pie(padre: Control, izq: Array, der: Array, medio := "") -> Label:
	var p := _barra(true)
	p.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	p.offset_top = -92
	padre.add_child(p)
	var hi := HBoxContainer.new()
	hi.position = Vector2(14, 10)
	hi.add_theme_constant_override("separation", 16)
	p.add_child(hi)
	for a in izq:
		hi.add_child(atajo(a[0], a[1], a[2]))
	var hd := HBoxContainer.new()
	hd.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	hd.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	hd.offset_right = -14; hd.offset_top = 10
	hd.add_theme_constant_override("separation", 16)
	hd.alignment = BoxContainer.ALIGNMENT_END
	p.add_child(hd)
	for a in der:
		hd.add_child(atajo(a[0], a[1], a[2]))
	var m := etiqueta(medio, L, TINTA, 900)
	m.set_anchors_preset(Control.PRESET_CENTER_TOP)
	m.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	m.offset_left = -260; m.offset_right = 260; m.offset_top = 8
	p.add_child(m)
	return m


## Triangulo amarillo a un lado de la pantalla (clicable)
static func flecha(padre: Control, izq: bool, cb: Callable) -> Button:
	var b := Button.new()
	b.text = Ic.ATRAS_TRI if izq else Ic.PLAY
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_size_override("font_size", 54)
	b.add_theme_color_override("font_color", AMARILLO)
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_outline_color", TINTA)
	b.add_theme_constant_override("outline_size", 8)
	var vacio := StyleBoxEmpty.new()
	for est in ["normal", "hover", "pressed", "focus"]:
		b.add_theme_stylebox_override(est, vacio)
	b.set_anchors_preset(Control.PRESET_CENTER_LEFT if izq else Control.PRESET_CENTER_RIGHT)
	if izq:
		b.offset_left = 24; b.offset_right = 104
	else:
		b.offset_left = -104; b.offset_right = -24
	b.offset_top = -50; b.offset_bottom = 50
	b.pressed.connect(cb)
	padre.add_child(b)
	return b
