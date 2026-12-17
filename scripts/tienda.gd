extends Control
## TIENDA: aqui se gastan las chispas que sueltan los rivales en ATAQUES ESPECIALES (de momento, el Terremoto).
##   No hay mejoras generales: lo que compras es una tecnica nueva que sirve para cualquiera de tus criaturas.
##   Se guarda en user://progreso.json: "chispas" y "especiales": [id, ...]. El catalogo esta en
##   datos_combate.gd (ESPECIALES) y el duelo (combate.gd) los pone en su boton especial.
## Musica: musica/tienda.mp3

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const DatosCombate := preload("res://scripts/datos_combate.gd")
const Icono := preload("res://scripts/icono.gd")
const FiltroPsp := preload("res://scripts/filtro_psp.gd")
const PROGRESO := "user://progreso.json"
const ACCENT := Color("#ffe23a")                 # tema de consola: morado y naranja
const ORO := Color("#ffe27a")
const PANEL := Color(0.2, 0.08, 0.42, 0.92)

var progreso: Dictionary = {}
var chispas := 0
var chispas_lbl: Label
var aviso: Label
var rejilla: GridContainer
var fundido: ColorRect
var sfx_compra: AudioStreamPlayer
var sfx_no: AudioStreamPlayer


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_cargar()
	add_child(load("res://scripts/musica_menu.gd").crear("tienda.mp3", -8.0))
	var fondo := ColorRect.new()
	fondo.set_anchors_preset(Control.PRESET_FULL_RECT)
	var sh := Shader.new()
	sh.code = """
shader_type canvas_item;
void fragment() {
	vec2 d = UV - vec2(0.5, 0.35);
	float g = 1.0 - smoothstep(0.0, 0.9, length(d * vec2(1.3, 1.0)));
	vec3 c = mix(vec3(0.12, 0.04, 0.29), mix(vec3(0.35, 0.15, 0.72), vec3(1.0, 0.54, 0.1), g * g * 0.55), g);   // morado con resplandor naranja
	float rej = step(0.985, fract(UV.x * 40.0)) + step(0.985, fract(UV.y * 22.5));
	COLOR = vec4(c + vec3(1.0, 0.72, 0.42) * rej * 0.06, 1.0);
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	fondo.material = m
	add_child(fondo)

	var titulo := Label.new()
	titulo.text = "TIENDA"
	titulo.add_theme_font_size_override("font_size", 64)
	titulo.add_theme_color_override("font_color", ACCENT)
	titulo.position = Vector2(48, 20)
	add_child(titulo)
	var sub := Label.new()
	sub.text = ""
	sub.add_theme_color_override("font_color", Color(1, 1, 1, 0.6))
	sub.add_theme_font_size_override("font_size", 26)
	sub.position = Vector2(50, 86)
	add_child(sub)
	chispas_lbl = Label.new()
	chispas_lbl.add_theme_font_size_override("font_size", 64)
	chispas_lbl.add_theme_color_override("font_color", ORO)
	chispas_lbl.anchor_left = 1; chispas_lbl.anchor_right = 1
	chispas_lbl.offset_left = -400; chispas_lbl.offset_right = -48; chispas_lbl.offset_top = 20
	chispas_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add_child(chispas_lbl)

	var scroll := ScrollContainer.new()
	scroll.anchor_right = 1; scroll.anchor_bottom = 1
	scroll.offset_left = 48; scroll.offset_top = 130; scroll.offset_right = -48; scroll.offset_bottom = -110
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	add_child(scroll)
	rejilla = GridContainer.new()
	rejilla.columns = 3
	rejilla.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	rejilla.add_theme_constant_override("h_separation", 22)
	rejilla.add_theme_constant_override("v_separation", 22)
	scroll.add_child(rejilla)

	aviso = Label.new()
	aviso.anchor_left = 0.5; aviso.anchor_right = 0.5; aviso.anchor_top = 1; aviso.anchor_bottom = 1
	aviso.offset_top = -100; aviso.grow_horizontal = Control.GROW_DIRECTION_BOTH
	aviso.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	aviso.add_theme_font_size_override("font_size", 52)
	add_child(aviso)
	var volver := Button.new()
	volver.text = Ic.IZQUIERDA
	volver.tooltip_text = "Volver (Esc)"
	volver.add_theme_font_size_override("font_size", 52)
	volver.anchor_top = 1; volver.anchor_bottom = 1
	volver.offset_left = 48; volver.offset_top = -100; volver.offset_right = 168; volver.offset_bottom = -24
	volver.add_theme_stylebox_override("normal", _estilo(Color(0.14, 0.06, 0.3, 0.92), 10, Color(1, 1, 1, 0.2), 1))
	volver.add_theme_stylebox_override("hover", _estilo(Color(0.26, 0.12, 0.5, 0.95), 10, ACCENT, 1))
	volver.pressed.connect(_volver)
	add_child(volver)
	var ayuda := FiltroPsp.boton_ayuda(self)              # ? : que significa cada icono (F1)
	ayuda.anchor_left = 1; ayuda.anchor_right = 1; ayuda.anchor_top = 1; ayuda.anchor_bottom = 1
	ayuda.offset_left = -124; ayuda.offset_top = -100; ayuda.offset_right = -48; ayuda.offset_bottom = -24
	add_child(ayuda)

	sfx_compra = _sfx("sfx/escaneo.wav", -8.0)
	sfx_no = _sfx("sfx/beep.wav", -10.0)
	fundido = ColorRect.new()
	fundido.set_anchors_preset(Control.PRESET_FULL_RECT)
	fundido.color = Color(0, 0, 0, 1)
	fundido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fundido)
	create_tween().tween_property(fundido, "color:a", 0.0, 0.6)
	_pintar()
	if OS.get_cmdline_user_args().has("--foto"):
		get_tree().create_timer(1.2).timeout.connect(func():
			get_viewport().get_texture().get_image().save_png(ProjectSettings.globalize_path("res://capturas/tienda.png")))


func _sfx(rel: String, db: float) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	var path := ProjectSettings.globalize_path("res://" + rel)
	if FileAccess.file_exists(path):
		p.stream = AudioStreamWAV.load_from_file(path)
	p.volume_db = db
	add_child(p)
	return p


func _estilo(col: Color, radio := 12, borde := Color(0, 0, 0, 0), ancho := 0) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = col
	sb.set_corner_radius_all(radio)
	sb.border_color = borde
	sb.set_border_width_all(ancho)
	sb.content_margin_left = 18; sb.content_margin_right = 18
	sb.content_margin_top = 14; sb.content_margin_bottom = 14
	return sb


# ------------------------------------------------------------------ datos ----
func _cargar() -> void:
	if FileAccess.file_exists(PROGRESO):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if d is Dictionary:
			progreso = d
	chispas = int(progreso.get("chispas", 0))


func _guardar() -> void:
	progreso["chispas"] = chispas
	var f := FileAccess.open(PROGRESO, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(progreso))


func _comprado(id: String) -> bool:
	return DatosCombate.especiales_de(progreso).has(id)


# --------------------------------------------------------------------- UI ----
func _pintar() -> void:
	chispas_lbl.text = (Ic.CHISPA + " %d") % chispas
	for c in rejilla.get_children():
		c.queue_free()
	for it in DatosCombate.ESPECIALES:
		var ya := _comprado(it.id)
		rejilla.add_child(_carta(it, "Ya es tuyo · tecla %s en el duelo" % OS.get_keycode_string(it.tecla) if ya
			else "Ataque especial", int(it.precio), ya, _comprar.bind(it)))


func _carta(it: Dictionary, estado: String, precio: int, comprado: bool, cb: Callable) -> Control:
	# todo con ICONOS y numeros grandes: el icono del ataque, su dano, como se usa, su tecla y el precio.
	# La descripcion larga queda en la ayuda al pasar el raton
	var col: Color = it.color
	var p := PanelContainer.new()
	p.custom_minimum_size = Vector2(470, 420)
	p.tooltip_text = String(it.desc)
	p.add_theme_stylebox_override("panel", _estilo(PANEL, 14, Color(col, 0.35), 2))
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	p.add_child(v)
	var ic := Label.new()
	ic.text = it.icono
	ic.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ic.add_theme_font_size_override("font_size", 110)
	ic.add_theme_color_override("font_color", col)
	ic.add_theme_color_override("font_outline_color", Color(col, 0.25))
	ic.add_theme_constant_override("outline_size", 18)
	v.add_child(ic)
	v.add_child(FiltroPsp.texto_ayuda(String(it.nombre), 22, col))   # el nombre, en la ayuda (F1): manda el icono
	var chapas := GridContainer.new()                     # baldosas 2x2: dano · se sacude el raton · tecla · uno por duelo
	chapas.columns = 2
	chapas.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	chapas.add_theme_constant_override("h_separation", 10)
	chapas.add_theme_constant_override("v_separation", 10)
	v.add_child(chapas)
	chapas.add_child(_baldosa("dano", ORO, "%d-%d" % [int(it.dano_min), int(it.dano_max)], "Daño"))
	chapas.add_child(_baldosa("raton", Color(1, 1, 1, 0.9), Ic.ARRIBA_ABAJO, "Sacude el ratón arriba y abajo: más rápido, más daño"))
	chapas.add_child(_baldosa("tecla", Color("#7fe8ff"), "", "Tecla para lanzarlo en el duelo", OS.get_keycode_string(it.tecla)))
	chapas.add_child(_baldosa("duelo", Color("#ff8a8a"), "×1", "Uno por duelo"))
	var esp := Control.new()
	esp.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(esp)
	var b := Button.new()
	b.custom_minimum_size = Vector2(0, 76)
	b.add_theme_font_size_override("font_size", 52)
	if comprado:
		b.text = Ic.OK
		b.disabled = true
		b.add_theme_color_override("font_disabled_color", ACCENT)
	elif chispas < precio:
		b.text = (Ic.CHISPA + " %d") % precio
		b.tooltip_text = "Te faltan %d chispas" % (precio - chispas)
		b.add_theme_color_override("font_color", Color(1, 1, 1, 0.4))
	else:
		b.text = (Ic.CHISPA + " %d") % precio
		b.add_theme_color_override("font_color", ORO)
	b.add_theme_stylebox_override("normal", _estilo(Color(col, 0.14), 10, Color(col, 0.6), 1))
	b.add_theme_stylebox_override("hover", _estilo(Color(col, 0.28), 10, col, 2))
	b.add_theme_stylebox_override("pressed", _estilo(Color(col, 0.4), 10, col, 2))
	b.add_theme_stylebox_override("disabled", _estilo(Color(1, 1, 1, 0.04), 10, Color(1, 1, 1, 0.1), 1))
	b.pressed.connect(cb)
	v.add_child(b)
	return p


## Baldosa: un icono dibujado grande con su numero debajo (lo que antes era una frase). Lo que significa
## sale debajo en el modo ayuda (F1 / boton ?) y al pasar el raton
func _baldosa(icono: String, c: Color, valor: String, ayuda: String, letra := "") -> Control:
	var pc := PanelContainer.new()
	var sb := _estilo(Color(c, 0.08), 10, Color(c, 0.4), 1)
	sb.content_margin_left = 6; sb.content_margin_right = 6; sb.content_margin_top = 6; sb.content_margin_bottom = 4
	pc.add_theme_stylebox_override("panel", sb)
	pc.custom_minimum_size = Vector2(205, 0)
	pc.tooltip_text = ayuda
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 2)
	pc.add_child(v)
	var h := HBoxContainer.new()                          # icono y numero, lado a lado, a 52
	h.alignment = BoxContainer.ALIGNMENT_CENTER
	h.add_theme_constant_override("separation", 8)
	v.add_child(h)
	var ic := Icono.crear(icono, c, 60.0 if letra == "" else 72.0, letra)
	ic.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	h.add_child(ic)
	if valor != "":
		var l := Label.new()
		l.text = valor
		l.add_theme_font_size_override("font_size", 52)
		l.add_theme_color_override("font_color", c)
		h.add_child(l)
	var a := FiltroPsp.texto_ayuda(ayuda, 16)
	a.custom_minimum_size.x = 190
	v.add_child(a)
	return pc


func _decir(t: String, col: Color) -> void:
	aviso.text = t
	aviso.add_theme_color_override("font_color", col)
	aviso.modulate.a = 1.0
	var tw := create_tween()
	tw.tween_interval(1.6)
	tw.tween_property(aviso, "modulate:a", 0.0, 0.6)


func _pagar(precio: int) -> bool:
	if chispas < precio:
		sfx_no.pitch_scale = 0.6
		sfx_no.play()
		_decir((Ic.CHISPA + " " + Ic.NO), Color(1, 0.55, 0.45))
		return false
	chispas -= precio
	sfx_compra.play()
	return true


func _comprar(it: Dictionary) -> void:
	if _comprado(it.id) or not _pagar(int(it.precio)):
		return
	var e: Array = progreso.get("especiales", [])
	e.append(it.id)
	progreso["especiales"] = e
	_guardar()
	_decir(("%s " + Ic.OK + "   " + Ic.TECLADO + " %s") % [it.icono, OS.get_keycode_string(it.tecla)], it.color)
	_pintar()


func _volver() -> void:
	var tw := create_tween()
	tw.tween_property(fundido, "color:a", 1.0, 0.5)
	tw.tween_callback(func():
		var v := String(Engine.get_meta("volver_a", "res://bestiario.tscn"))     # al mapa si se vino desde el
		if Engine.has_meta("volver_a"):
			Engine.remove_meta("volver_a")
		get_tree().change_scene_to_file(v))


func _unhandled_key_input(event: InputEvent) -> void:
	var k := event as InputEventKey
	if k and k.pressed and k.keycode == KEY_ESCAPE:
		_volver()
