extends Node3D
## Laboratorio de criaturas: visor personal de modelos, esqueletos y animaciones.
## Carga en tiempo real los .glb de criaturas/recuperadas y criaturas/propias.

const OrbitCamera := preload("res://scripts/orbit_camera.gd")
const FiltroPsp := preload("res://scripts/filtro_psp.gd")
const LUZ_YAW := deg_to_rad(-5.0)          # luz principal respecto a la camara (-35 con la camara inicial a -30)
const CONTRALUZ_YAW := deg_to_rad(180.0)   # contraluz: por detras de la criatura, de cara a la camara

const ACCENT := Color("#5ad1a0")
const PANEL_BG := Color(0.07, 0.08, 0.11, 0.88)
const TEXT_DIM := Color(0.68, 0.72, 0.8)

var base_dir := ""
var entries: Array = []          # [{path, name, display, kind}]
var shown: Array = []            # entries filtradas que se ven en la lista

var cam: Camera3D
var sun: DirectionalLight3D        # la luz gira con la camara (ver _process): el lado que miras siempre esta iluminado
var rim: DirectionalLight3D
var pivot: Node3D
var model: Node3D
var anim_player: AnimationPlayer
var skeleton: Skeleton3D
var bones_mesh: MeshInstance3D
var floor_mesh: MeshInstance3D

# UI
var search: LineEdit
var filter_opt: OptionButton
var creature_list: ItemList
var title_lbl: Label
var stats_lbl: Label
var anim_list: ItemList
var play_btn: Button
var loop_chk: CheckBox
var speed_slider: HSlider
var speed_lbl: Label
var timeline: HSlider
var time_lbl: Label
var skel_chk: CheckBox
var wire_chk: CheckBox
var spin_chk: CheckBox
var floor_chk: CheckBox
var toast: Label
var pixel_chk: CheckBox
var mats: Array[BaseMaterial3D] = []
var sound_chk: CheckBox
var volume_slider: HSlider
var _scrubbing := false
var _toast_t := 0.0

# sonido: <criatura>.sonidos/eventos.json + .wav
var sfx_dir := ""
var sfx_events: Dictionary = {}        # anim -> [[t, nombre], ...]
var sfx_cache: Dictionary = {}         # nombre -> AudioStreamWAV
var sfx_players: Array[AudioStreamPlayer] = []
const Efectos := preload("res://scripts/efectos.gd")
const Rayos := preload("res://scripts/rayos.gd")
var rayos
var fx: Node3D
var fx_chk: CheckBox
var _sfx_next := 0
var _last_anim := ""
var _last_pos := -1.0
var _capturas: Array = []        # --captura=1,2.5,...: segundos en los que guardar captura (pruebas)
var _reloj := 0.0


func _ready() -> void:
	FiltroPsp.sin_filtro(self)                   # el laboratorio es un visor con listas y texto: sin filtro PSP
	RenderingServer.set_debug_generate_wireframes(true)
	base_dir = _find_base_dir()
	# musica del laboratorio (baja, para que se oigan los sonidos de las criaturas)
	add_child(load("res://scripts/musica_menu.gd").crear("laboratorio.mp3", -16.0))
	_build_world()
	_build_ui()
	_scan()
	# argumentos opcionales: -- --criatura=dog3 --anim=idle
	var want := "lightdrog_colt"
	var want_anim := ""
	var want_t := -1.0
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--criatura="):
			want = a.get_slice("=", 1)
		elif a.begins_with("--anim="):
			want_anim = a.get_slice("=", 1)
		elif a.begins_with("--t="):                 # empezar la animacion en este segundo
			want_t = float(a.get_slice("=", 1))
		elif a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
	if not shown.is_empty():
		var pick := 0
		for i in shown.size():
			if shown[i].name == want:
				pick = i
		creature_list.select(pick)
		_load_entry(shown[pick])
		if want_anim != "" and anim_player and anim_player.has_animation(want_anim):
			_play(want_anim)
			if want_t >= 0.0:
				anim_player.seek(want_t, true)


# ------------------------------------------------------------- carpetas ----
func _find_base_dir() -> String:
	if OS.has_feature("editor"):
		return ProjectSettings.globalize_path("res://")
	return OS.get_executable_path().get_base_dir() + "/"


func _dir_of(kind: String) -> String:
	return base_dir.path_join("criaturas").path_join(kind)


func _scan() -> void:
	entries.clear()
	var public_names: Dictionary = {}
	var nf := _dir_of("recuperadas").path_join("nombres.json")
	if FileAccess.file_exists(nf):
		var data = JSON.parse_string(FileAccess.get_file_as_string(nf))
		if data is Dictionary:
			public_names = data
	var nombres_propias: Dictionary = {}
	var npf := _dir_of("propias").path_join("nombres.json")
	if FileAccess.file_exists(npf):
		var dp = JSON.parse_string(FileAccess.get_file_as_string(npf))
		if dp is Dictionary:
			nombres_propias = dp
	for kind in ["recuperadas", "propias"]:
		var d := DirAccess.open(_dir_of(kind))
		if d == null:
			DirAccess.make_dir_recursive_absolute(_dir_of(kind))
			continue
		for f in d.get_files():
			var ext := f.get_extension().to_lower()
			if ext == "glb" or ext == "gltf":
				var n := f.get_basename()
				var shown_name := _pretty(n)
				if kind == "recuperadas" and public_names.has(n):
					shown_name = public_names[n]
				elif kind == "propias" and nombres_propias.has(n):
					shown_name = nombres_propias[n]
				entries.append({"path": _dir_of(kind).path_join(f), "name": n,
					"display": shown_name, "kind": kind})
	entries.sort_custom(func(a, b): return a.display.naturalnocasecmp_to(b.display) < 0)
	_refresh_list()


func _pretty(n: String) -> String:
	var re := RegEx.create_from_string("^(.*?)(\\d+)$")
	var m := re.search(n)
	var base := n
	var phase := ""
	if m:
		base = m.get_string(1)
		phase = "  ·  Fase " + m.get_string(2)
	base = base.replace("_", " ").strip_edges()
	return base.capitalize() + phase


func _refresh_list() -> void:
	var q := search.text.strip_edges().to_lower() if search else ""
	var mode := filter_opt.selected if filter_opt else 0
	shown.clear()
	creature_list.clear()
	for e in entries:
		if mode == 1 and e.kind != "recuperadas":
			continue
		if mode == 2 and e.kind != "propias":
			continue
		if q != "" and not (e.display.to_lower().contains(q) or e.name.to_lower().contains(q)):
			continue
		shown.append(e)
		var label: String = e.display
		var idx := creature_list.add_item(label)
		if e.kind == "propias":
			creature_list.set_item_custom_fg_color(idx, Color("#ff5a4d"))   # nuestras criaturas, en rojo
			creature_list.set_item_tooltip(idx, "Criatura propia (archivo: %s)" % e.name)
		if e.kind == "recuperadas" and e.display != _pretty(e.name):
			creature_list.set_item_tooltip(idx, "Nombre interno de desarrollo: " + e.name)
	_show_toast("%d criaturas" % shown.size())


# ---------------------------------------------------------------- mundo ----
func _build_world() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#151923")
	# cielo SOLO para los reflejos (escamas metalicas, ojos humedos); el fondo sigue siendo liso
	var cielo_r := Sky.new()
	var csm := ProceduralSkyMaterial.new()
	csm.sky_top_color = Color("#6f8fc4"); csm.sky_horizon_color = Color("#d8c8b0")
	csm.ground_bottom_color = Color("#1a1f2a"); csm.ground_horizon_color = Color("#8a8f99")
	cielo_r.sky_material = csm
	env.sky = cielo_r
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#c8ccd4")
	env.ambient_light_energy = 0.6
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	env.glow_intensity = 0.25
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)

	sun = DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, -35, 0)
	sun.light_energy = 1.25
	sun.shadow_enabled = true
	add_child(sun)
	rim = DirectionalLight3D.new()
	rim.rotation_degrees = Vector3(-20, 150, 0)
	rim.light_energy = 0.3
	rim.light_color = Color("#dfefff")
	add_child(rim)

	floor_mesh = MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(80, 80)
	floor_mesh.mesh = plane
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled;
uniform vec4 line_col : source_color = vec4(0.36, 0.82, 0.63, 1.0);
void fragment() {
	vec3 w = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec2 g = abs(fract(w.xz - 0.5) - 0.5) / fwidth(w.xz);
	float line = 1.0 - min(min(g.x, g.y), 1.0);
	vec2 g5 = abs(fract(w.xz / 5.0 - 0.5) - 0.5) / fwidth(w.xz / 5.0);
	float line5 = 1.0 - min(min(g5.x, g5.y), 1.0);
	float fade = 1.0 - smoothstep(8.0, 38.0, length(w.xz));
	ALBEDO = line_col.rgb;
	ALPHA = (line * 0.10 + line5 * 0.22) * fade + 0.18 * fade;
	ALBEDO = mix(vec3(0.05, 0.06, 0.09), line_col.rgb, clamp(line * 0.4 + line5 * 0.8, 0.0, 1.0));
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = sh
	floor_mesh.material_override = mat
	add_child(floor_mesh)

	pivot = Node3D.new()
	add_child(pivot)

	bones_mesh = MeshInstance3D.new()
	bones_mesh.mesh = ImmediateMesh.new()
	var bm := StandardMaterial3D.new()
	bm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	bm.no_depth_test = true
	bm.albedo_color = Color("#ffb84d")
	bm.vertex_color_use_as_albedo = false
	bones_mesh.material_override = bm
	bones_mesh.visible = false
	add_child(bones_mesh)

	cam = OrbitCamera.new()
	add_child(cam)
	cam.current = true

	for i in 10:
		var p := AudioStreamPlayer.new()
		add_child(p)
		sfx_players.append(p)

	fx = Efectos.new()
	add_child(fx)
	rayos = Rayos.new()
	add_child(rayos)


# ------------------------------------------------------------------- UI ----
func _panel_style() -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = PANEL_BG
	sb.set_corner_radius_all(10)
	sb.set_content_margin_all(14)
	sb.border_color = Color(1, 1, 1, 0.06)
	sb.set_border_width_all(1)
	return sb


func _make_theme() -> Theme:
	var t := Theme.new()
	t.default_font_size = 15
	t.set_color("font_color", "Label", Color(0.92, 0.94, 0.97))
	var sel := StyleBoxFlat.new()
	sel.bg_color = Color(ACCENT, 0.28)
	sel.set_corner_radius_all(6)
	t.set_stylebox("selected", "ItemList", sel)
	t.set_stylebox("selected_focus", "ItemList", sel)
	var il := StyleBoxFlat.new()
	il.bg_color = Color(0, 0, 0, 0.25)
	il.set_corner_radius_all(8)
	il.set_content_margin_all(6)
	t.set_stylebox("panel", "ItemList", il)
	t.set_constant("v_separation", "ItemList", 6)
	var btn := StyleBoxFlat.new()
	btn.bg_color = Color(1, 1, 1, 0.07)
	btn.set_corner_radius_all(7)
	btn.set_content_margin_all(8)
	var btn_h := btn.duplicate()
	btn_h.bg_color = Color(ACCENT, 0.25)
	t.set_stylebox("normal", "Button", btn)
	t.set_stylebox("hover", "Button", btn_h)
	t.set_stylebox("pressed", "Button", btn_h)
	var le := StyleBoxFlat.new()
	le.bg_color = Color(0, 0, 0, 0.3)
	le.set_corner_radius_all(7)
	le.set_content_margin_all(8)
	t.set_stylebox("normal", "LineEdit", le)
	return t


func _section(text: String) -> Label:
	var l := Label.new()
	l.text = text.to_upper()
	l.add_theme_color_override("font_color", ACCENT)
	l.add_theme_font_size_override("font_size", 12)
	return l


func _build_ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = _make_theme()
	layer.add_child(root)

	# ---- panel izquierdo: criaturas
	var left := PanelContainer.new()
	left.add_theme_stylebox_override("panel", _panel_style())
	left.anchor_top = 0; left.anchor_bottom = 1
	left.offset_left = 14; left.offset_top = 14; left.offset_bottom = -14; left.offset_right = 14 + 310
	root.add_child(left)
	var lv := VBoxContainer.new()
	lv.add_theme_constant_override("separation", 10)
	left.add_child(lv)
	var app := Label.new()
	app.text = "Laboratorio de Criaturas"
	app.add_theme_font_size_override("font_size", 22)
	lv.add_child(app)
	var sub := Label.new()
	sub.text = "Visor personal de investigación"
	sub.add_theme_color_override("font_color", TEXT_DIM)
	sub.add_theme_font_size_override("font_size", 13)
	lv.add_child(sub)
	lv.add_child(_section("Criaturas"))
	search = LineEdit.new()
	search.placeholder_text = "Buscar…"
	search.clear_button_enabled = true
	search.text_changed.connect(func(_t): _refresh_list())
	lv.add_child(search)
	filter_opt = OptionButton.new()
	filter_opt.add_item("Todas")
	filter_opt.add_item("Recuperadas")
	filter_opt.add_item("Propias ★")
	filter_opt.item_selected.connect(func(_i): _refresh_list())
	lv.add_child(filter_opt)
	creature_list = ItemList.new()
	creature_list.size_flags_vertical = Control.SIZE_EXPAND_FILL
	creature_list.item_selected.connect(func(i): _load_entry(shown[i]))
	lv.add_child(creature_list)
	var lb := HBoxContainer.new()
	lv.add_child(lb)
	var reload := Button.new()
	reload.text = "⟳ Recargar"
	reload.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	reload.pressed.connect(_scan)
	lb.add_child(reload)
	var open_own := Button.new()
	open_own.text = "📂 Mis criaturas"
	open_own.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	open_own.tooltip_text = "Abre la carpeta donde poner tus propios .glb"
	open_own.pressed.connect(func(): OS.shell_open(_dir_of("propias")))
	lb.add_child(open_own)
	var inicio := Button.new()
	inicio.text = "▶  Menú de inicio (Nueva partida)"
	inicio.tooltip_text = "Iniciar juego / nueva partida: vídeo de la doctora y caza del primer Lightdrog"
	inicio.pressed.connect(func(): get_tree().change_scene_to_file("res://menu.tscn"))
	lv.add_child(inicio)
	var duelo := Button.new()
	duelo.text = "⚔  Duelo (demo de combate)"
	duelo.tooltip_text = "Tu Lightdrog contra otro igual"
	duelo.pressed.connect(func():
		Engine.set_meta("luchador", "lightdrog")
		get_tree().change_scene_to_file("res://combate.tscn"))
	lv.add_child(duelo)
	var best := Button.new()
	best.text = "📖  Bestiario (base del juego)"
	best.pressed.connect(func(): get_tree().change_scene_to_file("res://bestiario.tscn"))
	lv.add_child(best)
	var reinicio := Button.new()
	reinicio.text = "⟲  Reiniciar progreso"
	reinicio.tooltip_text = "Vuelve a empezar: Lightdrog sin evolucionar y 0 chispas"
	lv.add_child(reinicio)
	var dlg := ConfirmationDialog.new()
	dlg.title = "Reiniciar progreso"
	dlg.dialog_text = "¿Seguro? Lightdrog volverá a ser Pup (tendrás que evolucionarlo otra vez)
y perderás todas las chispas recogidas."
	dlg.ok_button_text = "Reiniciar"
	dlg.cancel_button_text = "Cancelar"
	add_child(dlg)
	reinicio.pressed.connect(func(): dlg.popup_centered())
	dlg.confirmed.connect(_reiniciar_progreso)

	# ---- panel derecho: info + animaciones
	var right := PanelContainer.new()
	right.add_theme_stylebox_override("panel", _panel_style())
	right.anchor_left = 1; right.anchor_right = 1; right.anchor_bottom = 1
	right.offset_left = -14 - 320; right.offset_right = -14; right.offset_top = 14; right.offset_bottom = -14
	root.add_child(right)
	var rv := VBoxContainer.new()
	rv.add_theme_constant_override("separation", 10)
	right.add_child(rv)
	title_lbl = Label.new()
	title_lbl.add_theme_font_size_override("font_size", 20)
	title_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD
	rv.add_child(title_lbl)
	stats_lbl = Label.new()
	stats_lbl.add_theme_color_override("font_color", TEXT_DIM)
	stats_lbl.add_theme_font_size_override("font_size", 13)
	rv.add_child(stats_lbl)
	rv.add_child(_section("Animaciones"))
	anim_list = ItemList.new()
	anim_list.size_flags_vertical = Control.SIZE_EXPAND_FILL
	anim_list.item_selected.connect(func(i): _play(anim_list.get_item_metadata(i)))
	rv.add_child(anim_list)
	var pb := HBoxContainer.new()
	rv.add_child(pb)
	play_btn = Button.new()
	play_btn.text = "⏸  Pausa"
	play_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	play_btn.pressed.connect(_toggle_play)
	pb.add_child(play_btn)
	loop_chk = CheckBox.new()
	loop_chk.text = "Bucle"
	loop_chk.button_pressed = true
	loop_chk.toggled.connect(func(_on): _apply_loop())
	pb.add_child(loop_chk)
	var sp := HBoxContainer.new()
	rv.add_child(sp)
	var sl := Label.new()
	sl.text = "Velocidad"
	sp.add_child(sl)
	speed_slider = HSlider.new()
	speed_slider.min_value = 0.05; speed_slider.max_value = 2.0; speed_slider.step = 0.05
	speed_slider.value = 1.0
	speed_slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	speed_slider.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	speed_slider.value_changed.connect(_on_speed)
	sp.add_child(speed_slider)
	speed_lbl = Label.new()
	speed_lbl.text = "1.00x"
	speed_lbl.custom_minimum_size.x = 48
	sp.add_child(speed_lbl)
	var sr := HBoxContainer.new()
	rv.add_child(sr)
	sound_chk = CheckBox.new()
	sound_chk.text = "🔊 Sonido"
	sound_chk.button_pressed = true
	sound_chk.toggled.connect(func(on): if not on: _stop_sfx())
	sr.add_child(sound_chk)
	fx_chk = CheckBox.new()
	fx_chk.text = "✨ Efectos"
	fx_chk.button_pressed = false
	fx_chk.toggled.connect(func(on): fx.set_enabled(on))
	sr.add_child(fx_chk)
	volume_slider = HSlider.new()
	volume_slider.min_value = 0.0; volume_slider.max_value = 1.0; volume_slider.step = 0.01
	volume_slider.value = 0.8
	volume_slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	volume_slider.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	sr.add_child(volume_slider)
	rv.add_child(_section("Vista"))
	var grid := GridContainer.new()
	grid.columns = 2
	rv.add_child(grid)
	skel_chk = _check(grid, "Esqueleto", false, func(on): bones_mesh.visible = on)
	wire_chk = _check(grid, "Malla (wire)", false, func(on):
		get_viewport().debug_draw = Viewport.DEBUG_DRAW_WIREFRAME if on else Viewport.DEBUG_DRAW_DISABLED)
	spin_chk = _check(grid, "Girar", false, func(_on): pass)
	floor_chk = _check(grid, "Suelo", true, func(on): floor_mesh.visible = on)
	pixel_chk = _check(grid, "Píxeles", false, func(_on): _apply_filter())
	pixel_chk.tooltip_text = "Textura pixelada (sin suavizado). Desactivado = filtro suave como en la PSP"
	var row := HBoxContainer.new()
	rv.add_child(row)
	var fr := Button.new()
	fr.text = "⌖ Encuadrar (F)"
	fr.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	fr.pressed.connect(_frame)
	row.add_child(fr)
	var shot := Button.new()
	shot.text = "📷 Captura (F12)"
	shot.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	shot.pressed.connect(_screenshot)
	row.add_child(shot)

	# ---- barra inferior: línea de tiempo
	var bottom := PanelContainer.new()
	bottom.add_theme_stylebox_override("panel", _panel_style())
	bottom.anchor_left = 0; bottom.anchor_right = 1; bottom.anchor_top = 1; bottom.anchor_bottom = 1
	bottom.offset_left = 14 + 310 + 14; bottom.offset_right = -14 - 320 - 14
	bottom.offset_top = -14 - 56; bottom.offset_bottom = -14
	root.add_child(bottom)
	var bh := HBoxContainer.new()
	bh.add_theme_constant_override("separation", 12)
	bottom.add_child(bh)
	timeline = HSlider.new()
	timeline.min_value = 0.0; timeline.max_value = 1.0; timeline.step = 0.0001
	timeline.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	timeline.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	timeline.drag_started.connect(func(): _scrubbing = true; if anim_player: anim_player.pause())
	timeline.drag_ended.connect(func(_c): _scrubbing = false)
	timeline.value_changed.connect(_on_scrub)
	bh.add_child(timeline)
	time_lbl = Label.new()
	time_lbl.custom_minimum_size.x = 150
	time_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	bh.add_child(time_lbl)

	# ---- ayuda arriba
	var hint := Label.new()
	hint.text = "Arrastrar: girar   ·   Rueda: zoom   ·   Botón dcho/central: mover   ·   Espacio: play/pausa   ·   ← →: fotograma"
	hint.add_theme_color_override("font_color", Color(1, 1, 1, 0.45))
	hint.add_theme_font_size_override("font_size", 13)
	hint.anchor_left = 0.5; hint.anchor_right = 0.5
	hint.offset_top = 18
	hint.grow_horizontal = Control.GROW_DIRECTION_BOTH
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(hint)

	toast = Label.new()
	toast.anchor_left = 0.5; toast.anchor_right = 0.5; toast.anchor_top = 1; toast.anchor_bottom = 1
	toast.offset_top = -110
	toast.grow_horizontal = Control.GROW_DIRECTION_BOTH
	toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	toast.add_theme_color_override("font_color", ACCENT)
	toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(toast)


func _check(parent: Control, text: String, on: bool, cb: Callable) -> CheckBox:
	var c := CheckBox.new()
	c.text = text
	c.button_pressed = on
	c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	c.toggled.connect(cb)
	parent.add_child(c)
	return c


# --------------------------------------------------------------- carga ----
func _load_entry(e: Dictionary) -> void:
	if model:
		model.queue_free()
		model = null
	fx.clear()
	rayos.clear()
	anim_player = null
	skeleton = null
	anim_list.clear()
	_stop_sfx()
	_load_sfx(e.path)
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(e.path, state)
	if err != OK:
		title_lbl.text = e.display
		stats_lbl.text = "No se pudo cargar (error %d)" % err
		return
	model = doc.generate_scene(state)
	pivot.rotation = Vector3.ZERO
	pivot.add_child(model)
	_make_matte(model)   # sin especular ni Fresnel: evita el brillo lavado (también en las propias)

	var verts := 0
	var tris := 0
	for mi in model.find_children("*", "MeshInstance3D", true, false):
		var m: Mesh = (mi as MeshInstance3D).mesh
		if m == null:
			continue
		for s in m.get_surface_count():
			var arr := m.surface_get_arrays(s)
			var nv: int = (arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
			verts += nv
			var idx = arr[Mesh.ARRAY_INDEX]
			tris += (idx.size() if idx != null else nv) / 3
	var sks := model.find_children("*", "Skeleton3D", true, false)
	skeleton = sks[0] if sks.size() > 0 else null
	var aps := model.find_children("*", "AnimationPlayer", true, false)
	anim_player = aps[0] if aps.size() > 0 else null
	fx.setup(e.path.get_basename() + ".efectos", skeleton)
	fx.set_enabled(fx_chk.button_pressed)
	rayos.setup(e.path.get_basename() + ".rayos.json", model, skeleton)
	# TAMANO REAL (el mismo que en el combate, "_escala" de su .rayos.json): asi se aprecia lo que crece
	# la familia Pup -> Colt -> Max. Con escala, la camara usa un encuadre comun (ver _frame)
	_escala = float(rayos.data.get("_escala", 0.0)) if rayos.data is Dictionary else 0.0
	if _escala > 0.0:
		model.scale = Vector3.ONE * _escala

	var names: Array = []
	if anim_player:
		names = Array(anim_player.get_animation_list())
		names.sort_custom(func(a, b): return String(a).naturalnocasecmp_to(String(b)) < 0)
		for n in names:
			var a := anim_player.get_animation(n)
			var i := anim_list.add_item("%s   (%.2f s)" % [n, a.length])
			anim_list.set_item_metadata(i, n)
		anim_player.animation_finished.connect(func(_n): _update_play_btn())
	_apply_loop()

	title_lbl.text = e.display
	var nsfx := 0
	if sfx_dir != "":
		for f in DirAccess.get_files_at(sfx_dir):
			if f.get_extension().to_lower() == "wav":
				nsfx += 1
	stats_lbl.text = "%s\n%d vértices  ·  %d triángulos\n%d huesos  ·  %d animaciones  ·  %d sonidos  ·  %d efectos" % [
		"★ Criatura propia" if e.kind == "propias" else "Recuperada · nombre interno: " + e.name,
		verts, tris, skeleton.get_bone_count() if skeleton else 0, names.size(), nsfx, fx.count_systems()]
	for i in anim_list.item_count:
		if not sfx_events.get(String(anim_list.get_item_metadata(i)), []).is_empty():
			anim_list.set_item_text(i, anim_list.get_item_text(i) + "  🔊")

	var start := ""
	for n in names:
		if String(n) == "idle":
			start = n
	if start == "" and names.size() > 0:
		start = names[0]
	if start != "":
		_play(start)
		for i in anim_list.item_count:
			if anim_list.get_item_metadata(i) == start:
				anim_list.select(i)
	_frame()


## La PSP no tenía reflejos: sin especular ni Fresnel, que en Godot blanquean
## los bordes según el ángulo de la cámara.
func _make_matte(root: Node) -> void:
	mats.clear()
	for mi in root.find_children("*", "MeshInstance3D", true, false):
		var m: Mesh = (mi as MeshInstance3D).mesh
		if m == null:
			continue
		for s in m.get_surface_count():
			var mat := m.surface_get_material(s) as BaseMaterial3D
			if mat == null:
				continue
			# mipmaps + filtro: sin ellos la textura "granula" de lejos o de lado
			var tex := mat.albedo_texture
			if tex != null and not tex.has_meta("mips"):
				var img := tex.get_image()
				if img != null:
					if img.is_compressed():
						img.decompress()
					if not img.has_mipmaps():
						img.generate_mipmaps()
					var t2 := ImageTexture.create_from_image(img)
					t2.set_meta("mips", true)
					mat.albedo_texture = t2
			mat.texture_filter = _tex_filter()
			mats.append(mat)
			mat.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
			mat.metallic = 0.0
			mat.metallic_specular = 0.0
			mat.roughness = 1.0
			mat.rim_enabled = false
			mat.clearcoat_enabled = false


func _tex_filter() -> BaseMaterial3D.TextureFilter:
	if pixel_chk and pixel_chk.button_pressed:
		return BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	return BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC


func _apply_filter() -> void:
	for m in mats:
		if is_instance_valid(m):
			m.texture_filter = _tex_filter()


func _model_aabb() -> AABB:
	var box := AABB()
	var first := true
	if model == null:
		return AABB(Vector3(-1, 0, -1), Vector3(2, 2, 2))
	for mi in model.find_children("*", "MeshInstance3D", true, false):
		var b: AABB = (mi as MeshInstance3D).global_transform * (mi as MeshInstance3D).get_aabb()
		box = b if first else box.merge(b)
		first = false
	return box


const RADIO_FAMILIA := 2.3       # encuadre comun para las criaturas con escala (cabe el Max, la mayor)
var _escala := 0.0


func _frame() -> void:
	var box := _model_aabb()
	if _escala > 0.0:
		# misma distancia de camara para toda la familia: el Pup se ve pequeno y el Max enorme
		var c := box.get_center()
		var lado := 2.0 * RADIO_FAMILIA / sqrt(3.0)
		box = AABB(Vector3(c.x, 0.8, c.z) - Vector3.ONE * lado * 0.5, Vector3.ONE * lado)
	(cam as OrbitCamera).frame_aabb(box)


# ----------------------------------------------------------- reproducción ----
func _play(n: StringName) -> void:
	if anim_player == null:
		return
	anim_player.play(n)
	anim_player.seek(0.0, true)
	anim_player.speed_scale = speed_slider.value
	_stop_sfx()
	fx.reset()
	_last_anim = String(n)
	_last_pos = -0.001
	_update_play_btn()


func _toggle_play() -> void:
	if anim_player == null or anim_player.current_animation == "" and anim_player.assigned_animation == "":
		return
	if anim_player.is_playing():
		anim_player.pause()
	else:
		var n := anim_player.assigned_animation
		var a := anim_player.get_animation(n)
		if anim_player.current_animation_position >= a.length - 0.001:
			anim_player.seek(0.0, true)
		anim_player.play(n)
	_update_play_btn()


func _update_play_btn() -> void:
	var playing := anim_player != null and anim_player.is_playing()
	play_btn.text = "⏸  Pausa" if playing else "▶  Reproducir"


func _apply_loop() -> void:
	if anim_player == null:
		return
	for n in anim_player.get_animation_list():
		anim_player.get_animation(n).loop_mode = Animation.LOOP_LINEAR if loop_chk.button_pressed else Animation.LOOP_NONE


func _on_speed(v: float) -> void:
	speed_lbl.text = "%.2fx" % v
	if anim_player:
		anim_player.speed_scale = v


func _on_scrub(v: float) -> void:
	if not _scrubbing or anim_player == null or anim_player.assigned_animation == "":
		return
	var a := anim_player.get_animation(anim_player.assigned_animation)
	anim_player.seek(v * a.length, true)


func _step(frames: int) -> void:
	if anim_player == null or anim_player.assigned_animation == "":
		return
	anim_player.pause()
	var a := anim_player.get_animation(anim_player.assigned_animation)
	var t: float = clamp(anim_player.current_animation_position + frames / 25.0, 0.0, a.length)
	anim_player.seek(t, true)
	_update_play_btn()


func _unhandled_key_input(event: InputEvent) -> void:
	var k := event as InputEventKey
	if k == null or not k.pressed:
		return
	match k.keycode:
		KEY_SPACE:
			_toggle_play()
		KEY_LEFT:
			_step(-1)
		KEY_RIGHT:
			_step(1)
		KEY_F:
			_frame()
		KEY_F12:
			_screenshot()


func _process(delta: float) -> void:
	_reloj += delta
	# luces atadas a la camara: al girar alrededor de la criatura, la luz principal sigue entrando por el mismo
	# lado de la imagen (como en la vista inicial) y el contraluz por detras. Si no, el lado contrario a la luz se
	# ve en sombra y los dos lados de una criatura simetrica (p. ej. los ojos) parecen distintos
	if cam is OrbitCamera:
		sun.rotation.y = (cam as OrbitCamera).yaw + LUZ_YAW
		rim.rotation.y = (cam as OrbitCamera).yaw + CONTRALUZ_YAW
	if not _capturas.is_empty() and _reloj >= _capturas[0]:
		var dir := base_dir.path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("visor_%05.1f.png" % _capturas[0]))
		_capturas.pop_front()
	if spin_chk and spin_chk.button_pressed:
		pivot.rotate_y(delta * 0.5)
	if anim_player and anim_player.assigned_animation != "":
		var a := anim_player.get_animation(anim_player.assigned_animation)
		var pos := anim_player.current_animation_position
		if not _scrubbing:
			timeline.set_value_no_signal(pos / max(a.length, 0.0001))
		_tick_sfx(String(anim_player.assigned_animation), pos, a.length)
		fx.tick(delta, String(anim_player.assigned_animation), pos, a.length, anim_player.is_playing() and not _scrubbing)
		rayos.tick(String(anim_player.assigned_animation), pos, anim_player.is_playing() and not _scrubbing)
		time_lbl.text = "%s   %d / %d" % [anim_player.assigned_animation, int(round(pos * 25.0)) + 1, int(round(a.length * 25.0)) + 1]
	else:
		time_lbl.text = "sin animación"
	if bones_mesh.visible:
		_draw_bones()
	if _toast_t > 0.0:
		_toast_t -= delta
		toast.modulate.a = clamp(_toast_t, 0.0, 1.0)


func _draw_bones() -> void:
	var im := bones_mesh.mesh as ImmediateMesh
	im.clear_surfaces()
	if skeleton == null or skeleton.get_bone_count() < 2:
		return
	im.surface_begin(Mesh.PRIMITIVE_LINES)
	var xf := skeleton.global_transform
	for b in skeleton.get_bone_count():
		var p := skeleton.get_bone_parent(b)
		if p < 0:
			continue
		im.surface_add_vertex(xf * skeleton.get_bone_global_pose(p).origin)
		im.surface_add_vertex(xf * skeleton.get_bone_global_pose(b).origin)
	im.surface_end()


# --------------------------------------------------------------- sonido ----
func _load_sfx(model_path: String) -> void:
	sfx_events = {}
	sfx_cache = {}
	sfx_dir = model_path.get_basename() + ".sonidos"
	if not DirAccess.dir_exists_absolute(sfx_dir):
		sfx_dir = ""
		return
	var jf := sfx_dir.path_join("eventos.json")
	if FileAccess.file_exists(jf):
		var data = JSON.parse_string(FileAccess.get_file_as_string(jf))
		if data is Dictionary:
			sfx_events = data


func _sfx_stream(sound_name: String) -> AudioStream:
	if sfx_cache.has(sound_name):
		return sfx_cache[sound_name]
	var p := sfx_dir.path_join(sound_name + ".wav")
	var s: AudioStream = null
	if FileAccess.file_exists(p):
		s = AudioStreamWAV.load_from_file(p)
	else:
		p = sfx_dir.path_join(sound_name + ".ogg")
		if FileAccess.file_exists(p):
			s = AudioStreamOggVorbis.load_from_file(p)
	sfx_cache[sound_name] = s
	return s


func _fire_sfx(sound_name: String, gain_db := 0.0) -> void:
	if not sound_chk.button_pressed:
		return
	var s := _sfx_stream(sound_name)
	if s == null:
		return
	var p := sfx_players[_sfx_next]
	_sfx_next = (_sfx_next + 1) % sfx_players.size()
	p.stream = s
	p.volume_db = linear_to_db(max(volume_slider.value, 0.0001)) + gain_db   # ganancia por evento (dB)
	p.play()


func _stop_sfx() -> void:
	for p in sfx_players:
		p.stop()


func _tick_sfx(anim: String, pos: float, length: float) -> void:
	if anim != _last_anim:
		_last_anim = anim
		_last_pos = pos
		return
	var playing := anim_player.is_playing() and not _scrubbing
	if playing and sfx_events.has(anim):
		var evs: Array = sfx_events[anim]
		if pos >= _last_pos:
			for ev in evs:
				if ev[0] > _last_pos and ev[0] <= pos:
					_fire_sfx(ev[1], float(ev[2]) if ev.size() > 2 else 0.0)
		else:  # ha dado la vuelta (bucle)
			for ev in evs:
				if ev[0] > _last_pos and ev[0] <= length:
					_fire_sfx(ev[1], float(ev[2]) if ev.size() > 2 else 0.0)
			for ev in evs:
				if ev[0] <= pos:
					_fire_sfx(ev[1], float(ev[2]) if ev.size() > 2 else 0.0)
	_last_pos = pos


# --------------------------------------------------------------- extras ----
func _screenshot() -> void:
	var dir := base_dir.path_join("capturas")
	DirAccess.make_dir_recursive_absolute(dir)
	var img := get_viewport().get_texture().get_image()
	var stamp := Time.get_datetime_string_from_system().replace(":", "-")
	var path := dir.path_join("captura_%s.png" % stamp)
	img.save_png(path)
	_show_toast("Captura guardada en capturas/")


func _reiniciar_progreso() -> void:
	var f := FileAccess.open("user://progreso.json", FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify({"chispas": 0, "evolucionado": false, "fase": 1}))
	_show_toast("Progreso reiniciado: Lightdrog vuelve a ser Pup")


func _show_toast(t: String) -> void:
	if toast == null:
		return
	toast.text = t
	_toast_t = 2.5
