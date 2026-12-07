extends Control
## MENU DE INICIO: "Iniciar juego" (partida nueva: video de la doctora -> caza del primer Lightdrog ->
## bestiario), "Continuar" (si ya tienes un Lightdrog capturado) y el Laboratorio de criaturas.

const PROGRESO := "user://progreso.json"
const CIAN := Color("#7fe8ff")
const ACCENT := Color("#5ad1a0")

var fundido: ColorRect
var _confirmar := false
var _btn_nueva: Button
var _ocupado := false


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	add_child(load("res://scripts/musica_menu.gd").crear("jungla.mp3", -9.0))     # al entrar: Jungle Battle, con energia de combate
	var fondo := TextureRect.new()
	fondo.set_anchors_preset(Control.PRESET_FULL_RECT)
	fondo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	fondo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	if ResourceLoader.exists("res://intro/fondo_menu.jpg"):
		fondo.texture = load("res://intro/fondo_menu.jpg")
	fondo.modulate = Color(0.45, 0.5, 0.6)
	add_child(fondo)
	var velo := ColorRect.new()
	velo.set_anchors_preset(Control.PRESET_FULL_RECT)
	velo.color = Color(0.02, 0.04, 0.08, 0.55)
	add_child(velo)

	var caja := VBoxContainer.new()
	caja.anchor_left = 0.08; caja.anchor_top = 0.22; caja.anchor_right = 0.5; caja.anchor_bottom = 0.9
	caja.add_theme_constant_override("separation", 14)
	add_child(caja)
	var titulo := Label.new()
	titulo.text = "LUMINIMALS"
	titulo.add_theme_font_size_override("font_size", 96)
	titulo.add_theme_color_override("font_color", CIAN)
	titulo.add_theme_color_override("font_outline_color", Color(0, 0.1, 0.2, 0.9))
	titulo.add_theme_constant_override("outline_size", 18)
	caja.add_child(titulo)
	var sub := Label.new()
	sub.text = "Invizimals Fanmade  ·  Cazadores de criaturas"
	sub.add_theme_font_size_override("font_size", 26)
	sub.add_theme_color_override("font_color", Color(1, 1, 1, 0.8))
	caja.add_child(sub)
	var hueco := Control.new()
	hueco.custom_minimum_size.y = 40
	caja.add_child(hueco)

	var d := _progreso()
	var tiene := not d.is_empty() and bool(d.get("capturado", d.has("fase") or d.has("evolucionado")))
	if tiene:
		caja.add_child(_boton("Continuar", _continuar, true))
	_btn_nueva = _boton("Iniciar juego" if not tiene else "Nueva partida", _nueva.bind(tiene), not tiene)
	caja.add_child(_btn_nueva)
	caja.add_child(_boton("Laboratorio de criaturas", func(): _ir("res://main.tscn"), false))
	caja.add_child(_boton("Salir", func(): get_tree().quit(), false))

	fundido = ColorRect.new()
	fundido.set_anchors_preset(Control.PRESET_FULL_RECT)
	fundido.color = Color(0, 0, 0, 1)
	fundido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fundido)
	create_tween().tween_property(fundido, "color:a", 0.0, 0.9)
	if OS.get_cmdline_user_args().has("--foto"):             # pruebas: captura del menu
		get_tree().create_timer(1.5).timeout.connect(func():
			get_viewport().get_texture().get_image().save_png(ProjectSettings.globalize_path("res://capturas/menu.png")))
	if OS.get_cmdline_user_args().has("--nueva"):           # pruebas: empieza partida directamente
		_nueva(false)


func _boton(texto: String, cb: Callable, principal: bool) -> Button:
	var b := Button.new()
	b.text = texto
	b.custom_minimum_size = Vector2(420, 58)
	b.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.add_theme_font_size_override("font_size", 24)
	var col := ACCENT if principal else Color(1, 1, 1, 0.25)
	for est in ["normal", "hover", "pressed", "focus"]:
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(col, 0.28 if est == "hover" else 0.16) if principal else Color(0.05, 0.07, 0.1, 0.75 if est != "hover" else 0.9)
		sb.border_color = col
		sb.set_border_width_all(2)
		sb.set_corner_radius_all(10)
		sb.content_margin_left = 22
		b.add_theme_stylebox_override(est, sb)
	b.pressed.connect(cb)
	return b


func _progreso() -> Dictionary:
	if FileAccess.file_exists(PROGRESO):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if d is Dictionary:
			return d
	return {}


func _continuar() -> void:
	_ir("res://mapa.tscn")


func _nueva(habia: bool) -> void:
	if habia and not _confirmar:
		_confirmar = true
		_btn_nueva.text = "¿Seguro? Se borra tu progreso (pulsa otra vez)"
		return
	var f := FileAccess.open(PROGRESO, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify({"chispas": 0, "fase": 1, "evolucionado": false, "capturado": false}))
	Engine.set_meta("tras_intro", "res://mapa.tscn")          # la historia empieza en el mapa del mundo
	_ir("res://intro.tscn")


func _ir(escena: String) -> void:
	if _ocupado:
		return
	_ocupado = true
	var tw := create_tween()
	tw.tween_property(fundido, "color:a", 1.0, 0.6)
	tw.tween_callback(func(): get_tree().change_scene_to_file(escena))
