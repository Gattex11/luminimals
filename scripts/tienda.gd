extends Control
## TIENDA: aqui se gastan las chispas que sueltan los rivales en ATAQUES ESPECIALES (de momento, el Terremoto).
##   No hay mejoras generales: lo que compras es una tecnica nueva que sirve para cualquiera de tus criaturas.
##   Se guarda en user://progreso.json: "chispas" y "especiales": [id, ...]. El catalogo esta en
##   datos_combate.gd (ESPECIALES) y el duelo (combate.gd) los pone en su boton especial.
## Musica: musica/tienda.mp3

const DatosCombate := preload("res://scripts/datos_combate.gd")
const PROGRESO := "user://progreso.json"
const ACCENT := Color("#5ad1a0")
const ORO := Color("#ffe27a")
const PANEL := Color(0.07, 0.09, 0.13, 0.92)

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
	vec3 c = mix(vec3(0.02, 0.03, 0.06), vec3(0.08, 0.14, 0.2), g);
	float rej = step(0.985, fract(UV.x * 40.0)) + step(0.985, fract(UV.y * 22.5));
	COLOR = vec4(c + vec3(0.2, 0.6, 0.7) * rej * 0.05, 1.0);
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	fondo.material = m
	add_child(fondo)

	var titulo := Label.new()
	titulo.text = "TIENDA"
	titulo.add_theme_font_size_override("font_size", 44)
	titulo.add_theme_color_override("font_color", ACCENT)
	titulo.position = Vector2(48, 28)
	add_child(titulo)
	var sub := Label.new()
	sub.text = "Ataques especiales del laboratorio de la Dra. Soler · se pagan en chispas · uno por duelo"
	sub.add_theme_color_override("font_color", Color(1, 1, 1, 0.6))
	sub.add_theme_font_size_override("font_size", 18)
	sub.position = Vector2(50, 86)
	add_child(sub)
	chispas_lbl = Label.new()
	chispas_lbl.add_theme_font_size_override("font_size", 30)
	chispas_lbl.add_theme_color_override("font_color", ORO)
	chispas_lbl.anchor_left = 1; chispas_lbl.anchor_right = 1
	chispas_lbl.offset_left = -360; chispas_lbl.offset_right = -48; chispas_lbl.offset_top = 36
	chispas_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add_child(chispas_lbl)

	var scroll := ScrollContainer.new()
	scroll.anchor_right = 1; scroll.anchor_bottom = 1
	scroll.offset_left = 48; scroll.offset_top = 140; scroll.offset_right = -48; scroll.offset_bottom = -100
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
	aviso.offset_top = -78; aviso.grow_horizontal = Control.GROW_DIRECTION_BOTH
	aviso.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	aviso.add_theme_font_size_override("font_size", 22)
	add_child(aviso)
	var volver := Button.new()
	volver.text = "←  Volver al Bestiario"
	volver.add_theme_font_size_override("font_size", 18)
	volver.anchor_top = 1; volver.anchor_bottom = 1
	volver.offset_left = 48; volver.offset_top = -78; volver.offset_right = 300; volver.offset_bottom = -30
	volver.add_theme_stylebox_override("normal", _estilo(Color(0.05, 0.07, 0.1, 0.9), 10, Color(1, 1, 1, 0.2), 1))
	volver.add_theme_stylebox_override("hover", _estilo(Color(0.1, 0.13, 0.18, 0.95), 10, ACCENT, 1))
	volver.pressed.connect(_volver)
	add_child(volver)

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
	chispas_lbl.text = "✦ %d chispas" % chispas
	for c in rejilla.get_children():
		c.queue_free()
	for it in DatosCombate.ESPECIALES:
		var ya := _comprado(it.id)
		rejilla.add_child(_carta(it, "Ya es tuyo · tecla %s en el duelo" % OS.get_keycode_string(it.tecla) if ya
			else "Ataque especial", int(it.precio), ya, _comprar.bind(it)))


func _carta(it: Dictionary, estado: String, precio: int, comprado: bool, cb: Callable) -> Control:
	var col: Color = it.color
	var p := PanelContainer.new()
	p.custom_minimum_size = Vector2(470, 230)
	p.add_theme_stylebox_override("panel", _estilo(PANEL, 14, Color(col, 0.35), 2))
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 8)
	p.add_child(v)
	var cab := HBoxContainer.new()
	cab.add_theme_constant_override("separation", 14)
	v.add_child(cab)
	var ic := Label.new()
	ic.text = it.icono
	ic.add_theme_font_size_override("font_size", 40)
	ic.add_theme_color_override("font_color", col)
	cab.add_child(ic)
	var tv := VBoxContainer.new()
	cab.add_child(tv)
	var nom := Label.new()
	nom.text = it.nombre
	nom.add_theme_font_size_override("font_size", 24)
	tv.add_child(nom)
	var est := Label.new()
	est.text = estado
	est.add_theme_color_override("font_color", Color(col, 0.9))
	tv.add_child(est)
	var desc := Label.new()
	desc.text = it.desc
	desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	desc.custom_minimum_size.x = 420
	desc.add_theme_color_override("font_color", Color(1, 1, 1, 0.72))
	v.add_child(desc)
	var esp := Control.new()
	esp.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(esp)
	var b := Button.new()
	b.custom_minimum_size = Vector2(0, 44)
	b.add_theme_font_size_override("font_size", 18)
	if comprado:
		b.text = "✓  Comprado"
		b.disabled = true
	elif chispas < precio:
		b.text = "✦ %d   ·   te faltan %d" % [precio, precio - chispas]
		b.add_theme_color_override("font_color", Color(1, 1, 1, 0.45))
	else:
		b.text = "Comprar   ✦ %d" % precio
		b.add_theme_color_override("font_color", ORO)
	b.add_theme_stylebox_override("normal", _estilo(Color(col, 0.14), 10, Color(col, 0.6), 1))
	b.add_theme_stylebox_override("hover", _estilo(Color(col, 0.28), 10, col, 2))
	b.add_theme_stylebox_override("pressed", _estilo(Color(col, 0.4), 10, col, 2))
	b.add_theme_stylebox_override("disabled", _estilo(Color(1, 1, 1, 0.04), 10, Color(1, 1, 1, 0.1), 1))
	b.pressed.connect(cb)
	v.add_child(b)
	return p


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
		_decir("No tienes chispas suficientes: gánalas en los duelos", Color(1, 0.55, 0.45))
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
	_decir("¡%s aprendido! Úsalo en el duelo con la tecla %s" % [it.nombre, OS.get_keycode_string(it.tecla)], it.color)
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
