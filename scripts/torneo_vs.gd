extends Control
## PREVIA DE CADA RONDA DEL TORNEO: pantalla TU VS RIVAL.
##   Antes de cada combate ves a quien te enfrentas (su retrato, stats y ataques) y eliges con cual de TUS
##   Luminimals luchas (cualquiera que tengas, en su forma actual; se puede repetir de una ronda a otra) y que
##   ATAQUE ESPECIAL de los comprados en la tienda llevas (uno por duelo, o ninguno).
##   Engine meta "torneo" = ronda (0..2). Al pulsar "¡A luchar!" deja "luchador" y "torneo_especial" ("" = ninguno)
##   y pasa a combate.tscn. Tras ganar una ronda, el combate vuelve aqui con la siguiente.
##   Pruebas: --torneo=N (ronda), --elegir=id, --sin_especial, --captura=t1,t2 (capturas/torneo_vs_<t>.png),
##   --luchar=T (pulsa "¡A luchar!" a los T s; entonces las capturas las hace el combate)

const DatosCombate := preload("res://scripts/datos_combate.gd")
const PROGRESO := "user://progreso.json"
const ACCENT := Color("#5ad1a0")
const AZUL := Color("#4fb3ff")
const ROJO := Color("#ff5a5a")
const ORO := Color("#ffc94a")
## Retratos que miran a la IZQUIERDA (el resto miran a la derecha): tu Luminimal debe mirar a la derecha y el rival a la izquierda
const MIRAN_IZQ := ["retratos/lightdrog_pup.png", "retratos/lightdrog_colt.png", "retratos/lightdrog_max.png", "retratos/skylance_oscuro.png"]
const TIPOS_NOMBRE := {"basico": "básico", "distancia": "distancia", "rapido": "rápido", "fuerte": "fuerte"}

var base_dir := ""
var progreso: Dictionary = {}
var ronda := 0
var mios: Array = []            # ids de tus criaturas
var elegido := ""
var especiales: Array = []      # ids comprados
var especial_sel := ""          # "" = ninguno
var _saliendo := false

var _yo_retrato: TextureRect
var _yo_ficha: VBoxContainer
var _cartas: Dictionary = {}    # id -> Button
var _cartas_esp: Dictionary = {}
var _luchar: Button
var _fundido: ColorRect
var _capturas: Array = []


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	base_dir = ProjectSettings.globalize_path("res://") if OS.has_feature("editor") \
		else OS.get_executable_path().get_base_dir() + "/"
	if FileAccess.file_exists(PROGRESO):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if d is Dictionary:
			progreso = d
	ronda = int(Engine.get_meta("torneo", 0))
	var forzar := ""
	var luchar_en := -1.0
	var sin_especial := false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--torneo="):
			ronda = int(a.get_slice("=", 1))
		elif a.begins_with("--luchar="):
			luchar_en = float(a.get_slice("=", 1))
		elif a == "--sin_especial":
			sin_especial = true
		elif a.begins_with("--elegir="):
			forzar = a.get_slice("=", 1)
		elif a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
	ronda = clampi(ronda, 0, DatosCombate.TORNEO.rivales.size() - 1)
	Engine.set_meta("torneo", ronda)
	for id in DatosCombate.LUCHADORES:
		if DatosCombate.tiene(id, progreso):
			mios.append(id)
	especiales = DatosCombate.especiales_de(progreso)
	# por defecto: el que elegiste la ronda anterior; si no, el mas fuerte (un Max, mejor si es oscuro)
	elegido = String(Engine.get_meta("luchador", ""))
	if not mios.has(elegido):
		elegido = _mas_fuerte()
	if mios.has(forzar):
		elegido = forzar
	especial_sel = String(Engine.get_meta("torneo_especial", especiales[0] if not especiales.is_empty() else ""))
	if (especial_sel != "" and not especiales.has(especial_sel)) or sin_especial:
		especial_sel = ""
	add_child(load("res://scripts/musica_menu.gd").crear(String(DatosCombate.TORNEO.rivales[ronda].get("musica", "combate.mp3")), -12.0))
	_ui()
	_pintar_yo()
	_fundido = ColorRect.new()
	_fundido.set_anchors_preset(Control.PRESET_FULL_RECT)
	_fundido.color = Color(0, 0, 0, 1)
	_fundido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_fundido)
	create_tween().tween_property(_fundido, "color:a", 0.0, 0.6)
	if luchar_en >= 0.0:
		get_tree().create_timer(luchar_en).timeout.connect(_a_luchar)
		return
	for t in _capturas:
		get_tree().create_timer(float(t)).timeout.connect(_captura.bind(float(t)))
	if not _capturas.is_empty():
		get_tree().create_timer(float(_capturas.max()) + 0.5).timeout.connect(func(): get_tree().quit())


func _captura(t: float) -> void:
	var dir := ProjectSettings.globalize_path("res://capturas")
	DirAccess.make_dir_recursive_absolute(dir)
	get_viewport().get_texture().get_image().save_png(dir.path_join("torneo_vs_%05.1f.png" % t))


func _mas_fuerte() -> String:
	var mejor := ""
	var puntos := -1.0
	for id in mios:
		var st := _stats(id)
		var p: float = float(st.vida) * float(st.fuerza)
		if p > puntos:
			puntos = p
			mejor = id
	return mejor if mejor != "" else "lightdrog"


func _stats(id: String) -> Dictionary:
	return DatosCombate.stats_de(DatosCombate.fase_de(id, progreso), DatosCombate.es_oscuro(id, progreso))


## Pone el retrato de una criatura en una forma (1..3), o el de su forma oscura, mirando a la derecha o a la izquierda
func _retrato(tr: TextureRect, id: String, fase: int, oscuro: bool, a_la_derecha: bool) -> void:
	var rel := String(DatosCombate.OSCUROS[id].retrato) if oscuro \
		else "retratos/%s_%s.png" % [id, ["pup", "colt", "max"][clampi(fase, 1, 3) - 1]]
	var path := base_dir.path_join(rel)
	tr.texture = null
	if FileAccess.file_exists(path):
		var img := Image.load_from_file(path)
		if img:
			tr.texture = ImageTexture.create_from_image(img)
	tr.flip_h = MIRAN_IZQ.has(rel) == a_la_derecha


func _tipo(id: String, oscuro: bool) -> String:
	if oscuro:
		return String(DatosCombate.OSCUROS[id].tipo)
	return "Eléctrico" if bool(DatosCombate.LUCHADORES[id].get("electrico", false)) else "Agua"


# ------------------------------------------------------------------------- UI ----
func _estilo(col: Color, radio := 12, borde := Color(0, 0, 0, 0), ancho := 0, margen := 14) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = col
	sb.set_corner_radius_all(radio)
	sb.border_color = borde
	sb.set_border_width_all(ancho)
	sb.set_content_margin_all(margen)
	return sb


func _lbl(padre: Node, txt: String, tam := 16, col := Color(0.93, 0.95, 0.98)) -> Label:
	var l := Label.new()
	l.text = txt
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", col)
	padre.add_child(l)
	return l


func _ui() -> void:
	var fondo := ColorRect.new()
	fondo.set_anchors_preset(Control.PRESET_FULL_RECT)
	var sh := Shader.new()
	sh.code = """
shader_type canvas_item;
void fragment() {
	// mitad azul (tu) y mitad roja (rival), partidas por una diagonal de luz
	float diag = UV.x + (UV.y - 0.5) * 0.18;
	vec3 azul = vec3(0.03, 0.07, 0.14);
	vec3 rojo = vec3(0.14, 0.04, 0.05);
	vec3 c = mix(azul, rojo, smoothstep(0.495, 0.505, diag));
	float g = 1.0 - smoothstep(0.0, 0.75, length((UV - vec2(0.5, 0.42)) * vec2(1.4, 1.0)));
	c += vec3(0.06, 0.07, 0.1) * g;
	c += vec3(1.0, 0.85, 0.5) * (1.0 - smoothstep(0.0, 0.006, abs(diag - 0.5))) * 0.35;
	float rej = step(0.985, fract(UV.x * 40.0)) + step(0.985, fract(UV.y * 22.5));
	COLOR = vec4(c + vec3(0.5) * rej * 0.025, 1.0);
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	fondo.material = m
	add_child(fondo)

	var t: Dictionary = DatosCombate.TORNEO
	var rv: Dictionary = t.rivales[ronda]
	# ---- cabecera: torneo, ronda y el camino de rivales
	var cab := VBoxContainer.new()
	cab.anchor_left = 0.5; cab.anchor_right = 0.5
	cab.offset_left = -400; cab.offset_right = 400; cab.offset_top = 16
	cab.add_theme_constant_override("separation", 2)
	add_child(cab)
	var tag := _lbl(cab, String(t.nombre).to_upper(), 18, ORO)
	tag.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var tit := _lbl(cab, "RONDA %d DE %d" % [ronda + 1, t.rivales.size()] if ronda < t.rivales.size() - 1 else "¡LA FINAL!", 38)
	tit.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var camino := HBoxContainer.new()
	camino.alignment = BoxContainer.ALIGNMENT_CENTER
	camino.add_theme_constant_override("separation", 10)
	cab.add_child(camino)
	for i in t.rivales.size():
		var n: String = DatosCombate.LUCHADORES[t.rivales[i].luchador].nombre[-1]
		var col := Color(1, 1, 1, 0.35) if i > ronda else (ROJO if i == ronda else ACCENT)
		_lbl(camino, ("✓ " if i < ronda else "") + n, 15, col)
		if i < t.rivales.size() - 1:
			_lbl(camino, "›", 15, Color(1, 1, 1, 0.3))

	# ---- TU (izquierda) · VS · RIVAL (derecha)
	var yo := HBoxContainer.new()
	yo.position = Vector2(40, 130)
	yo.add_theme_constant_override("separation", 10)
	add_child(yo)
	_yo_ficha = VBoxContainer.new()
	_yo_ficha.custom_minimum_size = Vector2(330, 0)
	yo.add_child(_yo_ficha)
	_yo_retrato = _marco_retrato(yo, AZUL)

	var vs := Label.new()
	vs.text = "VS"
	vs.add_theme_font_size_override("font_size", 96)
	vs.add_theme_color_override("font_color", Color(1, 0.95, 0.85))
	vs.add_theme_color_override("font_outline_color", Color(0.9, 0.5, 0.1, 0.9))
	vs.add_theme_constant_override("outline_size", 10)
	vs.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.6))
	vs.add_theme_constant_override("shadow_offset_y", 6)
	vs.anchor_left = 0.5; vs.anchor_right = 0.5
	vs.offset_left = -90; vs.offset_right = 90; vs.offset_top = 250
	vs.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vs.pivot_offset = Vector2(90, 60)
	add_child(vs)
	var tw := create_tween().set_loops()
	tw.tween_property(vs, "scale", Vector2(1.08, 1.08), 0.6).set_trans(Tween.TRANS_SINE)
	tw.tween_property(vs, "scale", Vector2.ONE, 0.6).set_trans(Tween.TRANS_SINE)

	var el := HBoxContainer.new()
	el.anchor_left = 1; el.anchor_right = 1
	el.offset_left = -40 - 330 - 10 - 330; el.offset_right = -40; el.offset_top = 130
	el.add_theme_constant_override("separation", 10)
	el.alignment = BoxContainer.ALIGNMENT_END
	add_child(el)
	var r_ret := _marco_retrato(el, ROJO)
	_retrato(r_ret, rv.luchador, 3, false, false)          # de cara a ti
	var r_ficha := VBoxContainer.new()
	r_ficha.custom_minimum_size = Vector2(330, 0)
	el.add_child(r_ficha)
	var st_r: Dictionary = DatosCombate.stats(3).duplicate()
	st_r.vida = float(rv.vida)
	_ficha(r_ficha, "RIVAL", ROJO, DatosCombate.LUCHADORES[rv.luchador].nombre[-1],
		"Fase 3  ·  Tipo %s" % _tipo(rv.luchador, false), st_r, DatosCombate.ataques_de(rv.luchador, 3), false)

	# ---- abajo a la izquierda: tus Luminimals
	var abajo := HBoxContainer.new()
	abajo.anchor_top = 1; abajo.anchor_bottom = 1; abajo.anchor_right = 1
	abajo.offset_left = 40; abajo.offset_right = -40; abajo.offset_top = -330; abajo.offset_bottom = -100
	abajo.add_theme_constant_override("separation", 28)
	add_child(abajo)
	var col_l := VBoxContainer.new()
	col_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col_l.add_theme_constant_override("separation", 8)
	abajo.add_child(col_l)
	_lbl(col_l, "ELIGE TU LUMINIMAL", 18, AZUL)
	var fila := HBoxContainer.new()
	fila.add_theme_constant_override("separation", 12)
	col_l.add_child(fila)
	for id in mios:
		fila.add_child(_carta(id))

	# ---- abajo a la derecha: el ataque especial que llevas
	var col_r := VBoxContainer.new()
	col_r.custom_minimum_size = Vector2(560, 0)
	col_r.add_theme_constant_override("separation", 8)
	abajo.add_child(col_r)
	_lbl(col_r, "ATAQUE ESPECIAL  ·  uno por duelo", 18, ORO)
	if especiales.is_empty():
		var nada := _lbl(col_r, "Aún no tienes ninguno. Cómpralos en la tienda con las chispas que sueltan los rivales.", 16, Color(1, 1, 1, 0.6))
		nada.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		nada.custom_minimum_size.x = 540
	else:
		var fe := HBoxContainer.new()
		fe.add_theme_constant_override("separation", 12)
		col_r.add_child(fe)
		fe.add_child(_carta_especial(""))
		for id in especiales:
			fe.add_child(_carta_especial(id))
	_pintar_especiales()

	# ---- botones
	var abandonar := Button.new()
	abandonar.text = "←  Abandonar el torneo"
	abandonar.add_theme_font_size_override("font_size", 18)
	abandonar.anchor_top = 1; abandonar.anchor_bottom = 1
	abandonar.offset_left = 40; abandonar.offset_top = -78; abandonar.offset_right = 320; abandonar.offset_bottom = -26
	abandonar.focus_mode = Control.FOCUS_NONE
	abandonar.add_theme_stylebox_override("normal", _estilo(Color(0.05, 0.07, 0.1, 0.9), 10, Color(1, 1, 1, 0.2), 1, 10))
	abandonar.add_theme_stylebox_override("hover", _estilo(Color(0.1, 0.13, 0.18, 0.95), 10, ROJO, 1, 10))
	abandonar.pressed.connect(_abandonar)
	add_child(abandonar)
	_luchar = Button.new()
	_luchar.text = "⚔  ¡A luchar!"
	_luchar.add_theme_font_size_override("font_size", 26)
	_luchar.anchor_left = 1; _luchar.anchor_right = 1; _luchar.anchor_top = 1; _luchar.anchor_bottom = 1
	_luchar.offset_left = -360; _luchar.offset_top = -84; _luchar.offset_right = -40; _luchar.offset_bottom = -22
	_luchar.focus_mode = Control.FOCUS_NONE
	_luchar.add_theme_stylebox_override("normal", _estilo(Color(ORO, 0.25), 12, ORO, 2, 10))
	_luchar.add_theme_stylebox_override("hover", _estilo(Color(ORO, 0.45), 12, ORO, 2, 10))
	_luchar.pressed.connect(_a_luchar)
	add_child(_luchar)
	var ayuda := _lbl(self, "Clic en una carta para elegir  ·  Intro: luchar  ·  Esc: abandonar", 14, Color(1, 1, 1, 0.4))
	ayuda.anchor_left = 0.5; ayuda.anchor_right = 0.5; ayuda.anchor_top = 1; ayuda.anchor_bottom = 1
	ayuda.offset_left = -300; ayuda.offset_right = 300; ayuda.offset_top = -58
	ayuda.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER


func _marco_retrato(padre: Node, col: Color) -> TextureRect:
	var marco := PanelContainer.new()
	marco.add_theme_stylebox_override("panel", _estilo(Color(col, 0.08), 18, Color(col, 0.7), 2, 6))
	padre.add_child(marco)
	var tr := TextureRect.new()
	tr.custom_minimum_size = Vector2(330, 330)
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	marco.add_child(tr)
	return tr


## Ficha: etiqueta, nombre, fase/tipo, stats y los 4 ataques (con su dano real, ya con la fuerza)
func _ficha(v: VBoxContainer, etiqueta: String, col: Color, nombre: String, sub: String, st: Dictionary,
		ataques: Array, oscuro: bool) -> void:
	for c in v.get_children():
		c.queue_free()
	v.add_theme_constant_override("separation", 4)
	_lbl(v, etiqueta, 16, col)
	_lbl(v, nombre, 32, Color("#b9a8ff") if oscuro else Color(1, 1, 1))
	_lbl(v, sub, 16, ACCENT)
	var sep := HSeparator.new()
	sep.add_theme_constant_override("separation", 10)
	v.add_child(sep)
	_lbl(v, "♥  Vida  %d" % int(st.vida), 18, Color("#ff7a8a"))
	_lbl(v, "⚡  Energía  %d  ·  recarga %.1f/s" % [int(st.energia), float(st.regen)], 18, Color("#7ad7ff"))
	_lbl(v, "✊  Fuerza  daño ×%.1f" % float(st.fuerza), 18, Color("#ffd27a"))
	var sep2 := HSeparator.new()
	sep2.add_theme_constant_override("separation", 10)
	v.add_child(sep2)
	for a in ataques:
		var h := HBoxContainer.new()
		v.add_child(h)
		var n := _lbl(h, String(a.nombre), 17)
		n.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_lbl(h, "%d daño" % roundi(float(a.dano) * float(st.fuerza)), 17, ORO)
		_lbl(v, "    %s  ·  %d energía" % [TIPOS_NOMBRE.get(a.tipo, a.tipo), int(DatosCombate.coste(a))], 13, Color(1, 1, 1, 0.45))


func _carta(id: String) -> Button:
	var fase := DatosCombate.fase_de(id, progreso)
	var osc := DatosCombate.es_oscuro(id, progreso)
	var b := Button.new()
	b.custom_minimum_size = Vector2(170, 196)
	b.focus_mode = Control.FOCUS_NONE
	b.toggle_mode = true
	b.pressed.connect(_elegir.bind(id))
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_FULL_RECT)
	v.offset_left = 8; v.offset_right = -8; v.offset_top = 8; v.offset_bottom = -8
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_theme_constant_override("separation", 2)
	b.add_child(v)
	var tr := TextureRect.new()
	tr.custom_minimum_size = Vector2(0, 120)
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_retrato(tr, id, fase, osc, true)
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(tr)
	var n := _lbl(v, DatosCombate.nombre_de(id, progreso), 16, Color("#b9a8ff") if osc else Color(1, 1, 1))
	n.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	n.clip_text = true
	var st := _stats(id)
	var s := _lbl(v, "Fase %d  ·  ♥ %d" % [fase, int(st.vida)], 14, Color(1, 1, 1, 0.55))
	s.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_cartas[id] = b
	return b


func _carta_especial(id: String) -> Button:
	var e: Dictionary = DatosCombate.especial(id) if id != "" else {}
	var b := Button.new()
	b.custom_minimum_size = Vector2(170, 196)
	b.focus_mode = Control.FOCUS_NONE
	b.toggle_mode = true
	b.pressed.connect(_elegir_especial.bind(id))
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_FULL_RECT)
	v.offset_left = 10; v.offset_right = -10; v.offset_top = 12; v.offset_bottom = -10
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", 4)
	b.add_child(v)
	var col: Color = e.color if id != "" else Color(1, 1, 1, 0.5)
	var ic := _lbl(v, String(e.icono) if id != "" else "🚫", 46, col)
	ic.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var n := _lbl(v, String(e.nombre) if id != "" else "Sin especial", 18, Color(1, 1, 1))
	n.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var d := _lbl(v, ("%d-%d daño  ·  tecla %s" % [int(e.dano_min), int(e.dano_max), OS.get_keycode_string(e.tecla)])
		if id != "" else "Solo tus 4 ataques", 13, Color(1, 1, 1, 0.55))
	d.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if id != "":
		b.tooltip_text = String(e.desc)
	_cartas_esp[id] = b
	return b


func _pintar_yo() -> void:
	var fase := DatosCombate.fase_de(elegido, progreso)
	var osc := DatosCombate.es_oscuro(elegido, progreso)
	_retrato(_yo_retrato, elegido, fase, osc, true)        # de cara al rival
	_ficha(_yo_ficha, "TÚ", AZUL, DatosCombate.nombre_de(elegido, progreso),
		"Fase %d  ·  Tipo %s" % [fase, _tipo(elegido, osc)], _stats(elegido),
		DatosCombate.ataques_de(elegido, fase), osc)
	for id in _cartas:
		var b: Button = _cartas[id]
		var si: bool = id == elegido
		b.button_pressed = si
		b.add_theme_stylebox_override("normal", _estilo(Color(AZUL, 0.22) if si else Color(0.05, 0.07, 0.11, 0.9), 12,
			AZUL if si else Color(1, 1, 1, 0.15), 3 if si else 1, 0))
		b.add_theme_stylebox_override("hover", _estilo(Color(AZUL, 0.3), 12, AZUL, 2, 0))
		b.add_theme_stylebox_override("pressed", b.get_theme_stylebox("normal"))
		b.add_theme_stylebox_override("hover_pressed", _estilo(Color(AZUL, 0.3), 12, AZUL, 3, 0))


func _pintar_especiales() -> void:
	for id in _cartas_esp:
		var b: Button = _cartas_esp[id]
		var si: bool = id == especial_sel
		b.button_pressed = si
		b.add_theme_stylebox_override("normal", _estilo(Color(ORO, 0.2) if si else Color(0.05, 0.07, 0.11, 0.9), 12,
			ORO if si else Color(1, 1, 1, 0.15), 3 if si else 1, 0))
		b.add_theme_stylebox_override("hover", _estilo(Color(ORO, 0.28), 12, ORO, 2, 0))
		b.add_theme_stylebox_override("pressed", b.get_theme_stylebox("normal"))
		b.add_theme_stylebox_override("hover_pressed", _estilo(Color(ORO, 0.28), 12, ORO, 3, 0))


func _elegir(id: String) -> void:
	elegido = id
	_pintar_yo()
	_yo_retrato.get_parent().pivot_offset = _yo_retrato.get_parent().size * 0.5
	_yo_retrato.get_parent().scale = Vector2(0.94, 0.94)
	create_tween().tween_property(_yo_retrato.get_parent(), "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func _elegir_especial(id: String) -> void:
	especial_sel = id
	_pintar_especiales()


func _unhandled_input(ev: InputEvent) -> void:
	if ev is InputEventKey and ev.pressed and not ev.echo:
		if ev.keycode in [KEY_ENTER, KEY_KP_ENTER]:
			_a_luchar()
		elif ev.keycode == KEY_ESCAPE:
			_abandonar()


func _a_luchar() -> void:
	if _saliendo:
		return
	Engine.set_meta("luchador", elegido)
	Engine.set_meta("torneo_especial", especial_sel)
	Engine.set_meta("torneo", ronda)
	_salir("res://combate.tscn")


## Dejar el torneo: vuelve a donde se vino (el mapa), sin torneo a medias
func _abandonar() -> void:
	if _saliendo:
		return
	for k in ["torneo", "torneo_especial"]:
		if Engine.has_meta(k):
			Engine.remove_meta(k)
	var v := String(Engine.get_meta("volver_a", "res://mapa.tscn"))
	if Engine.has_meta("volver_a"):
		Engine.remove_meta("volver_a")
	_salir(v)


func _salir(escena: String) -> void:
	_saliendo = true
	var tw := create_tween()
	tw.tween_property(_fundido, "color:a", 1.0, 0.6)
	tw.tween_callback(func(): get_tree().change_scene_to_file(escena))
