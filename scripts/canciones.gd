extends Control
## CANCIONES: la musica del juego para escucharla entera (se entra desde el menu de inicio).
## A la izquierda la lista (nombre y donde suena); abajo el reproductor: anterior / play-pausa / siguiente,
## barra de progreso que se puede arrastrar y un ecualizador que baila con la cancion. Al acabar una, empieza
## la siguiente. ESC o "Volver" vuelve al menu.

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const Menu := preload("res://scripts/menu.gd")
const MORADO := Color("#7a3cf0")
const NARANJA := Color("#ff8a1a")
const TINTA := Color("#2a2540")
const GRIS := Color(0.35, 0.37, 0.45)
const BUS := "Canciones"
const BARRAS := 28

## [archivo de musica/, nombre, donde suena]
const PISTAS := [
	["calma.ogg", "Luz de tarde", "Menú de inicio"],
	["jungla.mp3", "Jungle Battle", "Todas las batallas"],
	["combate.mp3", "Combate", "Sin usar de momento"],
	["tactical_pulse.mp3", "Tactical Pulse", "Sin usar de momento"],
	["beat_loop.mp3", "Beat Loop", "Caza del Lightdrog y persecución del Skylance"],
	["mapa.mp3", "Beat Loop (mapa)", "Mapa del mundo"],
	["laboratorio.mp3", "Laboratorio", "Sin usar de momento"],
	["bestiario.mp3", "Mis criaturas", "Bestiario"],
	["tienda.mp3", "Tienda", "Tienda de chispas"],
	["prado.wav", "Prado", "Evolución y costa de Bretaña"],
	["victoria.mp3", "Victoria", "Al ganar un duelo"],
]

var base_dir := ""
var reproductor: AudioStreamPlayer
var actual := -1
var filas: Array = []            # Button por pista
var titulo: Label
var donde: Label
var tiempo: Label
var barra: HSlider
var boton_play: Button
var ecualizador: Control
var _alturas := PackedFloat32Array()
var _arrastrando := false
var _saliendo := false
var fundido: ColorRect


func _ready() -> void:
	base_dir = ProjectSettings.globalize_path("res://") if OS.has_feature("editor") \
		else OS.get_executable_path().get_base_dir() + "/"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var th := Theme.new()
	th.default_font = _fuente(800)
	theme = th
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_bus()
	_alturas.resize(BARRAS)

	var fondo := ColorRect.new()                      # el mismo fondo que el menu: panal de hexagonos
	fondo.set_anchors_preset(Control.PRESET_FULL_RECT)
	fondo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mh := ShaderMaterial.new()
	mh.shader = Shader.new()
	mh.shader.code = Menu.HEXAGONOS
	fondo.material = mh
	add_child(fondo)

	var cab := _label("CANCIONES", 58, 900, MORADO)
	cab.anchor_left = 0.08; cab.anchor_top = 0.05
	cab.add_theme_color_override("font_outline_color", Color(1, 1, 1, 0.9))
	cab.add_theme_constant_override("outline_size", 10)
	add_child(cab)


	# lista de pistas
	var lista := VBoxContainer.new()
	lista.anchor_left = 0.08; lista.anchor_right = 0.08; lista.anchor_top = 0.15; lista.anchor_bottom = 0.84
	lista.offset_right = 700
	lista.add_theme_constant_override("separation", 4)
	add_child(lista)
	for i in PISTAS.size():
		var b := _fila(i)
		lista.add_child(b)
		filas.append(b)

	# lo que suena: titulo grande y ecualizador a la derecha
	titulo = _label(Ic.NOTA, 64, 900, TINTA)
	titulo.anchor_left = 0.55; titulo.anchor_right = 0.94; titulo.anchor_top = 0.22
	titulo.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(titulo)
	donde = _label("", 19, 700, GRIS)                     # donde suena: en la ayuda (F1)
	donde.add_to_group("ayuda")
	donde.visible = load("res://scripts/filtro_psp.gd").en_ayuda(self)
	donde.anchor_left = 0.55; donde.anchor_right = 0.94; donde.anchor_top = 0.22; donde.offset_top = 150
	donde.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(donde)
	ecualizador = Control.new()
	ecualizador.anchor_left = 0.55; ecualizador.anchor_right = 0.94; ecualizador.anchor_top = 0.38; ecualizador.anchor_bottom = 0.72
	ecualizador.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ecualizador.draw.connect(_dibujar_ecualizador)
	add_child(ecualizador)

	# reproductor
	var abajo := HBoxContainer.new()
	abajo.anchor_left = 0.55; abajo.anchor_right = 0.94; abajo.anchor_top = 0.8; abajo.anchor_bottom = 0.8
	abajo.offset_bottom = 72
	abajo.add_theme_constant_override("separation", 14)
	add_child(abajo)
	abajo.add_child(_boton_redondo(Ic.ATRAS, func(): _tocar(posmod(maxi(actual, 0) - 1, PISTAS.size()))))
	boton_play = _boton_redondo(Ic.PLAY, _play_pausa)
	boton_play.custom_minimum_size = Vector2(96, 72)
	abajo.add_child(boton_play)
	abajo.add_child(_boton_redondo(Ic.ADELANTE, func(): _tocar((actual + 1) % PISTAS.size())))
	barra = HSlider.new()
	barra.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	barra.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	barra.custom_minimum_size = Vector2(0, 28)
	barra.step = 0.01
	barra.add_theme_stylebox_override("slider", _caja(Color(0.16, 0.14, 0.25, 0.15), 6, 8))
	barra.add_theme_stylebox_override("grabber_area", _caja(MORADO, 6, 8))
	barra.add_theme_stylebox_override("grabber_area_highlight", _caja(NARANJA, 6, 8))
	barra.drag_started.connect(func(): _arrastrando = true)
	barra.drag_ended.connect(func(_c):
		_arrastrando = false
		if reproductor.stream:
			reproductor.seek(barra.value))
	abajo.add_child(barra)
	tiempo = _label("0:00", 52, 800, TINTA)
	tiempo.custom_minimum_size = Vector2(150, 0)
	tiempo.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	tiempo.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	abajo.add_child(tiempo)

	var volver := _boton_redondo(Ic.IZQUIERDA, _volver)
	volver.tooltip_text = "Volver"
	volver.custom_minimum_size = Vector2(110, 72)
	volver.anchor_left = 0.94; volver.anchor_right = 0.94; volver.anchor_top = 0.05
	volver.offset_left = -110
	add_child(volver)

	reproductor = AudioStreamPlayer.new()
	reproductor.bus = BUS
	reproductor.volume_db = -4.0
	reproductor.finished.connect(func(): _tocar((actual + 1) % PISTAS.size()))
	add_child(reproductor)

	fundido = ColorRect.new()
	fundido.set_anchors_preset(Control.PRESET_FULL_RECT)
	fundido.color = Color(0, 0, 0, 1)
	fundido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fundido)
	create_tween().tween_property(fundido, "color:a", 0.0, 0.6)
	_tocar(0)
	if OS.get_cmdline_user_args().has("--foto"):          # pruebas: captura de la pantalla sonando
		get_tree().create_timer(3.0).timeout.connect(func():
			get_viewport().get_texture().get_image().save_png(base_dir.path_join("capturas/canciones.png"))
			get_tree().quit())


## Bus propio con un analizador de espectro (para el ecualizador); se quita al salir
func _bus() -> void:
	if AudioServer.get_bus_index(BUS) < 0:
		AudioServer.add_bus()
		var i := AudioServer.bus_count - 1
		AudioServer.set_bus_name(i, BUS)
		AudioServer.add_bus_effect(i, AudioEffectSpectrumAnalyzer.new())


func _exit_tree() -> void:
	var i := AudioServer.get_bus_index(BUS)
	if i >= 0:
		AudioServer.remove_bus(i)


func _cargar(archivo: String) -> AudioStream:
	var path := base_dir.path_join("musica/" + archivo)
	if not FileAccess.file_exists(path):
		return null
	if archivo.ends_with(".wav"):
		return AudioStreamWAV.load_from_file(path)
	if archivo.ends_with(".ogg"):
		return AudioStreamOggVorbis.load_from_file(path)
	var st := AudioStreamMP3.new()
	st.data = FileAccess.get_file_as_bytes(path)
	return st


func _tocar(i: int) -> void:
	var st := _cargar(PISTAS[i][0])
	if st == null:
		return
	actual = i
	reproductor.stream = st
	reproductor.play()
	barra.max_value = st.get_length()
	titulo.text = PISTAS[i][1]
	donde.text = "Suena en: " + PISTAS[i][2]
	boton_play.text = Ic.PAUSA
	for k in filas.size():
		_estilo_fila(filas[k], k == i)


func _play_pausa() -> void:
	if reproductor.stream == null:
		_tocar(0)
		return
	reproductor.stream_paused = not reproductor.stream_paused
	boton_play.text = Ic.PLAY if reproductor.stream_paused else Ic.PAUSA


func _process(delta: float) -> void:
	if reproductor and reproductor.stream:
		var pos := reproductor.get_playback_position()
		if not _arrastrando:
			barra.set_value_no_signal(pos)
		tiempo.text = _mmss(barra.value if _arrastrando else pos)            # la duracion, en la barra
	# ecualizador: energia por banda (escala logaritmica de 40 Hz a 12 kHz), sube rapido y cae despacio
	var i := AudioServer.get_bus_index(BUS)
	if i >= 0:
		var an = AudioServer.get_bus_effect_instance(i, 0)
		if an:
			for b in BARRAS:
				var f0 := 40.0 * pow(300.0, float(b) / BARRAS)
				var f1 := 40.0 * pow(300.0, float(b + 1) / BARRAS)
				var m: Vector2 = an.get_magnitude_for_frequency_range(f0, f1)
				var db := linear_to_db(maxf(m.x, m.y))
				var h := clampf((db + 62.0) / 52.0, 0.0, 1.0)
				_alturas[b] = maxf(h, _alturas[b] - delta * 1.6)
	ecualizador.queue_redraw()


func _dibujar_ecualizador() -> void:
	var r := ecualizador.get_rect()
	var w := r.size.x / BARRAS
	for b in BARRAS:
		var h := maxf(6.0, _alturas[b] * r.size.y)
		var col := MORADO.lerp(NARANJA, _alturas[b])
		var x := b * w + w * 0.15
		var rect := Rect2(x, r.size.y - h, w * 0.7, h)
		ecualizador.draw_rect(rect, col)
		ecualizador.draw_rect(Rect2(x, r.size.y - h - 7, w * 0.7, 4), Color(col, 0.5))


func _unhandled_key_input(e: InputEvent) -> void:
	if e.pressed and not e.echo:
		match e.keycode:
			KEY_ESCAPE:
				_volver()
			KEY_SPACE:
				_play_pausa()
			KEY_RIGHT:
				_tocar((actual + 1) % PISTAS.size())
			KEY_LEFT:
				_tocar(posmod(actual - 1, PISTAS.size()))


func _volver() -> void:
	if _saliendo:
		return
	_saliendo = true
	var tw := create_tween()
	tw.tween_property(fundido, "color:a", 1.0, 0.5)
	tw.parallel().tween_property(reproductor, "volume_db", -40.0, 0.5)
	tw.tween_callback(func(): get_tree().change_scene_to_file("res://menu.tscn"))


func _mmss(s: float) -> String:
	return "%d:%02d" % [int(s) / 60, int(s) % 60]


# ---------------------------------------------------------------- estilo ----
func _fuente(peso: int) -> Font:
	var fv := FontVariation.new()
	if ResourceLoader.exists("res://fuentes/Exo2-Italic.ttf"):
		fv.base_font = load("res://fuentes/Exo2-Italic.ttf")
		fv.variation_opentype = {TextServerManager.get_primary_interface().name_to_tag("wght"): peso}
	return fv


func _label(texto: String, tam: int, peso: int, col: Color) -> Label:
	var l := Label.new()
	l.text = texto
	l.add_theme_font_override("font", _fuente(peso))
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", col)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func _caja(col: Color, radio: int, alto := 0) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = col
	sb.set_corner_radius_all(radio)
	if alto > 0:
		sb.content_margin_top = alto * 0.5
		sb.content_margin_bottom = alto * 0.5
	return sb


## Una fila de la lista: numero, nombre y donde suena; inclinada como los botones del menu
func _fila(i: int) -> Button:
	var b := Button.new()
	b.custom_minimum_size = Vector2(700, 62)
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.text = "  %02d   %s" % [i + 1, String(PISTAS[i][1]).to_upper()]
	b.add_theme_font_override("font", _fuente(900))
	b.add_theme_font_size_override("font_size", 52)
	b.tooltip_text = PISTAS[i][2]
	b.pressed.connect(_tocar.bind(i))
	_estilo_fila(b, false)
	return b


func _estilo_fila(b: Button, activa: bool) -> void:
	for est in ["normal", "hover", "pressed", "focus"]:
		var sb := StyleBoxFlat.new()
		sb.skew = Vector2(0.28, 0.0)
		var encima: bool = est in ["hover", "pressed"]
		sb.bg_color = NARANJA if encima else (MORADO if activa else Color(1, 1, 1, 0.82))
		sb.border_color = Color("#ffd04a") if encima else (Color("#c79bff") if activa else Color(0.16, 0.14, 0.25, 0.18))
		sb.set_border_width_all(2)
		sb.content_margin_left = 22
		b.add_theme_stylebox_override(est, sb)
	var col := Color.WHITE if activa else TINTA
	b.add_theme_color_override("font_color", col)
	b.add_theme_color_override("font_focus_color", col)
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_pressed_color", Color.WHITE)


func _boton_redondo(texto: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = texto
	b.custom_minimum_size = Vector2(72, 72)
	b.add_theme_font_override("font", _fuente(900))
	b.add_theme_font_size_override("font_size", 52)
	b.add_theme_color_override("font_color", Color.WHITE)
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_pressed_color", Color.WHITE)
	b.add_theme_color_override("font_focus_color", Color.WHITE)
	for est in ["normal", "hover", "pressed", "focus"]:
		var sb := StyleBoxFlat.new()
		sb.skew = Vector2(0.28, 0.0)
		sb.content_margin_left = 10; sb.content_margin_right = 10
		sb.bg_color = NARANJA if est in ["hover", "pressed"] else MORADO
		sb.set_border_width_all(2)
		sb.border_color = Color("#c79bff")
		b.add_theme_stylebox_override(est, sb)
	b.pressed.connect(cb)
	return b
