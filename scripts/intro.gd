extends Control
## INTRO del juego: el video de presentacion (clips de Seedance): Irene, Victor y Nora te meten en el secreto y cazas a tu primer
## Lightdrog. Se puede saltar (cualquier tecla o clic) y al acabar se va al mapa del mundo (Engine meta "tras_intro").
## Subtitulos junto al video (intro/intro.subs.json): [{"t0": s, "t1": s, "txt": "..."}].
## Pruebas: --captura=1,5,... guarda capturas en capturas/intro_XX.png

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const VIDEO_DEFECTO := "res://intro/intro.ogv"   # o el que pida quien la abre (Engine meta "intro_video")
const SIGUIENTE_DEFECTO := "res://bestiario.tscn"   # o la escena que pida el menu (Engine meta "tras_intro")

var _video_ruta := VIDEO_DEFECTO
var _subs_ruta := ""
var video: VideoStreamPlayer
var sub: Label
var saltar: Label
var negro: ColorRect
var subs: Array = []
var _t := 0.0
var _saliendo := false
var _capturas: Array = []


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	if Engine.has_meta("intro_video"):
		_video_ruta = String(Engine.get_meta("intro_video"))
		Engine.remove_meta("intro_video")
	_subs_ruta = _video_ruta.get_basename() + ".subs.json"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
	var fondo := ColorRect.new()
	fondo.color = Color.BLACK
	fondo.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(fondo)
	if not ResourceLoader.exists(_video_ruta):
		_ir.call_deferred()                       # sin video todavia: directo al juego
		return
	video = VideoStreamPlayer.new()
	video.stream = load(_video_ruta)
	video.expand = true
	video.material = load("res://scripts/filtro_psp.gd").material_video()   # el video, como en la PSP
	video.set_anchors_preset(Control.PRESET_FULL_RECT)
	video.finished.connect(_ir)
	add_child(video)
	# subtitulos (abajo, con contorno) y aviso de saltar (arriba a la derecha)
	sub = Label.new()
	sub.anchor_left = 0.1; sub.anchor_right = 0.9; sub.anchor_top = 1; sub.anchor_bottom = 1
	sub.offset_top = -200; sub.offset_bottom = -40
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	sub.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	sub.add_theme_font_size_override("font_size", 52)
	sub.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9))
	sub.add_theme_constant_override("outline_size", 10)
	add_child(sub)
	saltar = Label.new()
	saltar.text = Ic.ADELANTE                                  # pulsa cualquier tecla para saltar
	saltar.anchor_left = 1; saltar.anchor_right = 1
	saltar.offset_left = -420; saltar.offset_right = -30; saltar.offset_top = 24
	saltar.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	saltar.add_theme_font_size_override("font_size", 52)
	saltar.add_theme_color_override("font_color", Color(1, 1, 1, 0.0))
	add_child(saltar)
	negro = ColorRect.new()
	negro.color = Color.BLACK
	negro.set_anchors_preset(Control.PRESET_FULL_RECT)
	negro.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(negro)
	create_tween().tween_property(negro, "color:a", 0.0, 1.0)
	if FileAccess.file_exists(_subs_ruta):
		var d = JSON.parse_string(FileAccess.get_file_as_string(_subs_ruta))
		if d is Array:
			subs = d
	video.play()


func _process(delta: float) -> void:
	_t += delta
	if video == null:
		return
	var pos := video.stream_position
	var txt := ""
	for s in subs:
		if pos >= float(s.t0) and pos < float(s.t1):
			txt = s.txt
	sub.text = txt
	saltar.add_theme_color_override("font_color", Color(1, 1, 1, clampf((_t - 1.5) * 0.8, 0.0, 0.55)))
	if not _capturas.is_empty() and _t >= _capturas[0]:
		var dir := ProjectSettings.globalize_path("res://").path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("intro_%04.1f.png" % _capturas[0]))
		_capturas.pop_front()


func _input(event: InputEvent) -> void:
	if _t < 0.4:
		return
	var tecla: bool = event is InputEventKey and event.pressed and not event.echo
	var clic: bool = event is InputEventMouseButton and event.pressed
	if tecla or clic:
		_ir()


func _ir() -> void:
	if _saliendo:
		return
	_saliendo = true
	if negro == null:
		get_tree().change_scene_to_file(_siguiente())
		return
	var tw := create_tween()
	tw.tween_property(negro, "color:a", 1.0, 0.6)
	if video:
		tw.parallel().tween_property(video, "volume_db", -40.0, 0.6)
	tw.tween_callback(func(): get_tree().change_scene_to_file(_siguiente()))


func _siguiente() -> String:
	var s := String(Engine.get_meta("tras_intro", SIGUIENTE_DEFECTO))
	if Engine.has_meta("tras_intro"):
		Engine.remove_meta("tras_intro")
	return s
