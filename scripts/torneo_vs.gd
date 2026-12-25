extends Control
## PREVIA DE CADA RONDA DEL TORNEO: pantalla TU VS RIVAL.
##   Antes de cada combate ves a quien te enfrentas (su retrato, stats y ataques) y eliges con cual de TUS
##   Luminimals luchas (cualquiera que tengas, en su forma actual; se puede repetir de una ronda a otra) y que
##   ATAQUE ESPECIAL de los comprados en la tienda llevas (uno por duelo, o ninguno). La rueda del raton pasa de
##   un Luminimal a otro, y abajo se elige la MUSICA del combate (suena ya aqui): Engine meta "torneo_musica".
##   Engine meta "torneo" = ronda (0..2); -1 = DUELO suelto del mapa contra un Lightdrog salvaje (Pup), sin rondas.
##   Al pulsar "¡A luchar!" deja "luchador" y "torneo_especial" ("" = ninguno)
##   y pasa a combate.tscn. Tras ganar una ronda, el combate vuelve aqui con la siguiente.
##   Pruebas: --torneo=N (ronda), --elegir=id, --sin_especial, --captura=t1,t2 (capturas/torneo_vs_<t>.png),
##   --rueda=t1,t2 (siguiente Luminimal a esos segundos), --luchar=T (pulsa "¡A luchar!" a los T s; entonces las capturas las hace el combate)

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const DatosCombate := preload("res://scripts/datos_combate.gd")
const Luchador := preload("res://scripts/luchador.gd")
const BarraStat := preload("res://scripts/barra_stat.gd")
const Icono := preload("res://scripts/icono.gd")
const FiltroPsp := preload("res://scripts/filtro_psp.gd")
const L := 52                    # letra minima del juego (se lee con el filtro PSP)
const TIPO_ICONO := {"Eléctrico": "energia", "Agua": "agua", "Sombra": "sombra", "Tierra": "tierra", "Fuego": "fuego"}
const TIPO_COLOR := {"Eléctrico": Color("#ffe23a"), "Agua": Color("#5ab8ff"), "Sombra": Color("#b58cff"), "Tierra": Color("#f0b04a"), "Fuego": Color("#ff6a3a")}
## ESCENARIO 3D: las dos criaturas EN MOVIMIENTO (su idle; de vez en cuando su idle action), grandes, cara a cara.
## Cada una se escala para caber en una caja de LARGO x ALTO (m) centrada en su peana.
const LARGO := 2.55
const ALTO := 2.0
const SEPARA := 1.45            # distancia del centro a cada peana
const PROGRESO := "user://progreso.json"
const ACCENT := Color("#ffe23a")                 # tema de consola: morado y naranja
const AZUL := Color("#c9a6ff")                   # tu lado: lila
const ROJO := Color("#ff8a1a")                   # el rival: naranja
const ORO := Color("#ffc94a")
## Retratos que miran a la IZQUIERDA (el resto miran a la derecha): tu Luminimal debe mirar a la derecha y el rival a la izquierda
const MIRAN_IZQ := ["retratos/lightdrog_pup.png", "retratos/lightdrog_colt.png", "retratos/lightdrog_max.png", "retratos/skylance_oscuro.png"]
## Musica de combate que puedes elegir (se oye aqui mientras eliges; el combate la usa): [archivo de musica/, nombre]
const MUSICAS := [["jungla.mp3", "Jungle Battle"], ["combate.mp3", "Combate"], ["tactical_pulse.mp3", "Tactical Pulse"],
	["beat_loop.mp3", "Beat Loop"]]
const TIPOS_NOMBRE := {"basico": "básico", "distancia": "distancia", "rapido": "rápido", "fuerte": "fuerte"}

var base_dir := ""
var progreso: Dictionary = {}
var ronda := 0
var mios: Array = []            # ids de tus criaturas
var elegido := ""
var especiales: Array = []      # ids comprados
var especial_sel := ""          # "" = ninguno
var _saliendo := false

var _vista: SubViewport
var _mundo: Node3D
var _peana_yo: Node3D
var _peana_rival: Node3D
var _bichos: Dictionary = {}    # id -> Luchador ya cargado (al cambiar de eleccion no se vuelve a cargar)
var _yo_bicho: Node3D
var _rival_bicho: Node3D
var _t_accion := 3.0
var _selector: ColorRect        # marco holografico sobre la carta elegida (se desliza de una a otra)
var _selector_esp: ColorRect    # el dorado, sobre el ataque especial elegido
var _sel_t := 0.0
var musica_sel := 0             # indice en MUSICAS
var _musica: AudioStreamPlayer
var _musica_lbl: Label
var _yo_ficha: VBoxContainer
var _paneles_ficha: Array = []    # las fichas de TU y RIVAL: ocultas al entrar (se ven las criaturas); boton 📊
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
		elif a.begins_with("--rueda="):                # pruebas: gira la rueda (siguiente Luminimal) a esos segundos
			for x in a.get_slice("=", 1).split(","):
				get_tree().create_timer(float(x)).timeout.connect(func():
					_elegir(mios[posmod(mios.find(elegido) + 1, mios.size())]))
		elif a == "--sin_especial":
			sin_especial = true
		elif a.begins_with("--elegir="):
			forzar = a.get_slice("=", 1)
		elif a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
	ronda = clampi(ronda, -1, DatosCombate.torneo_actual().rivales.size() - 1)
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
	var tema := String(Engine.get_meta("torneo_musica", "jungla.mp3"))
	for i in MUSICAS.size():
		if MUSICAS[i][0] == tema:
			musica_sel = i
	_musica = AudioStreamPlayer.new()
	add_child(_musica)
	_sonar_musica()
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
	if DatosCombate.LUCHADORES[id].has("tipo"):
		return String(DatosCombate.LUCHADORES[id].tipo)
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
	// mitad morada (tu) y mitad naranja (rival), partidas por una diagonal de luz
	float diag = UV.x + (UV.y - 0.5) * 0.18;
	vec3 azul = vec3(0.16, 0.06, 0.36);
	vec3 rojo = vec3(0.44, 0.18, 0.05);
	vec3 c = mix(azul, rojo, smoothstep(0.495, 0.505, diag));
	float g = 1.0 - smoothstep(0.0, 0.75, length((UV - vec2(0.5, 0.42)) * vec2(1.4, 1.0)));
	c += vec3(0.16, 0.08, 0.2) * g;
	c += vec3(1.0, 0.85, 0.5) * (1.0 - smoothstep(0.0, 0.006, abs(diag - 0.5))) * 0.35;
	float rej = step(0.985, fract(UV.x * 40.0)) + step(0.985, fract(UV.y * 22.5));
	COLOR = vec4(c + vec3(0.5) * rej * 0.025, 1.0);
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	if ronda >= 0 and bool(DatosCombate.torneo_actual().get("sombrio", false)):      # torneo oscuro: el lado del rival, en sombra
		sh.code = sh.code.replace("vec3(0.44, 0.18, 0.05)", "vec3(0.05, 0.01, 0.09)").replace("vec3(1.0, 0.85, 0.5)", "vec3(0.72, 0.4, 1.0)")
	fondo.material = m
	fondo.z_index = -2
	add_child(fondo)

	var t: Dictionary = DatosCombate.torneo_actual()
	var duelo := ronda < 0                      # duelo suelto: el Lightdrog salvaje (un Pup), como en combate.gd
	var rv: Dictionary = {"luchador": "lightdrog"} if duelo else t.rivales[ronda]
	# ---- cabecera: torneo, ronda y el camino de rivales
	var cab := VBoxContainer.new()
	cab.anchor_left = 0.5; cab.anchor_right = 0.5
	cab.offset_left = -400; cab.offset_right = 400; cab.offset_top = 8
	cab.add_theme_constant_override("separation", 0)
	add_child(cab)
	# la ronda, en puntos: ✓ ganadas · ● la de ahora (roja) · ○ las que faltan; el nombre del torneo, en la ayuda
	var camino := HBoxContainer.new()
	camino.alignment = BoxContainer.ALIGNMENT_CENTER
	camino.add_theme_constant_override("separation", 14)
	camino.tooltip_text = "Combate" if duelo else "%s · ronda %d de %d" % [t.nombre, ronda + 1, t.rivales.size()]
	camino.mouse_filter = Control.MOUSE_FILTER_PASS
	cab.add_child(camino)
	_lbl(camino, Ic.COPA if ronda == t.rivales.size() - 1 else Ic.DUELO, L, ORO)
	for i in (0 if duelo else t.rivales.size()):
		if i < ronda:
			camino.add_child(Icono.crear("ok", ACCENT, 52.0))
		else:
			_lbl(camino, Ic.PUNTO if i == ronda else Ic.PUNTO_VACIO, L, ROJO if i == ronda else Color(1, 1, 1, 0.35))
	var tag := FiltroPsp.texto_ayuda("Combate · Lightdrog salvaje" if duelo \
		else "%s · ronda %d de %d" % [t.nombre, ronda + 1, t.rivales.size()], 18, ORO)
	cab.add_child(tag)

	# ---- TU (izquierda) · VS · RIVAL (derecha): las criaturas en 3D en el centro, las fichas a los lados
	_escenario()
	_yo_ficha = VBoxContainer.new()
	_yo_ficha.custom_minimum_size = Vector2(340, 0)
	var pf := _panel_ficha()
	pf.position = Vector2(24, 96)
	pf.add_child(_yo_ficha)
	pf.visible = false
	_paneles_ficha.append(pf)

	var vs := Label.new()
	vs.text = "VS"
	vs.add_theme_font_size_override("font_size", 96)
	vs.add_theme_color_override("font_color", Color(1, 0.95, 0.85))
	vs.add_theme_color_override("font_outline_color", Color(0.9, 0.5, 0.1, 0.9))
	vs.add_theme_constant_override("outline_size", 10)
	vs.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.6))
	vs.add_theme_constant_override("shadow_offset_y", 6)
	vs.anchor_left = 0.5; vs.anchor_right = 0.5
	vs.offset_left = -90; vs.offset_right = 90; vs.offset_top = 110
	vs.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vs.pivot_offset = Vector2(90, 60)
	add_child(vs)
	var tw := create_tween().set_loops()
	tw.tween_property(vs, "scale", Vector2(1.08, 1.08), 0.6).set_trans(Tween.TRANS_SINE)
	tw.tween_property(vs, "scale", Vector2.ONE, 0.6).set_trans(Tween.TRANS_SINE)

	var r_ficha := VBoxContainer.new()
	r_ficha.custom_minimum_size = Vector2(340, 0)
	var pr := _panel_ficha()
	pr.anchor_left = 1; pr.anchor_right = 1
	pr.offset_left = -24 - 340 - 28; pr.offset_right = -24; pr.offset_top = 96
	pr.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	pr.add_child(r_ficha)
	pr.visible = false
	_paneles_ficha.append(pr)
	var fase_r := 1 if duelo else 3
	var osc_r := bool(rv.get("oscuro", false))
	var quien: Dictionary = {"glb": DatosCombate.LUCHADORES.lightdrog.glb[0], "nombre": "Lightdrog salvaje", "stats": DatosCombate.stats(1),
		"ataques": DatosCombate.ataques_de("lightdrog", 1)} if duelo else DatosCombate.rival_de(rv)
	_rival_bicho = _bicho("rival_%s_%d%s" % [rv.luchador, fase_r, "_osc" if osc_r else ""], quien.glb, {}, _peana_rival)
	_ficha(r_ficha, "RIVAL", ROJO, quien.nombre, fase_r, _tipo(rv.luchador, osc_r), quien.stats, quien.ataques, osc_r)

	# ---- abajo a la izquierda: tus Luminimals
	var abajo := HBoxContainer.new()
	abajo.anchor_top = 1; abajo.anchor_bottom = 1; abajo.anchor_right = 1
	abajo.offset_left = 40; abajo.offset_right = -40; abajo.offset_top = -330; abajo.offset_bottom = -110
	abajo.add_theme_constant_override("separation", 28)
	add_child(abajo)
	var col_l := VBoxContainer.new()
	col_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col_l.add_theme_constant_override("separation", 26)
	abajo.add_child(col_l)
	col_l.add_child(FiltroPsp.texto_ayuda("Elige tu Luminimal (rueda del ratón o clic)", 18, AZUL))
	var fila := HBoxContainer.new()
	fila.add_theme_constant_override("separation", 40)          # sitio para los chevrones del selector
	col_l.add_child(fila)
	for id in mios:
		fila.add_child(_carta(id))

	# ---- abajo a la derecha: el ataque especial que llevas
	var col_r := VBoxContainer.new()
	col_r.custom_minimum_size = Vector2(560, 0)
	col_r.add_theme_constant_override("separation", 26)
	abajo.add_child(col_r)
	col_r.add_child(FiltroPsp.texto_ayuda("Ataque especial: uno por duelo", 18, ORO))
	if especiales.is_empty():                         # aun no tienes: candado y la tienda
		var nada := HBoxContainer.new()
		nada.add_theme_constant_override("separation", 16)
		nada.tooltip_text = "Aún no tienes ataques especiales. Cómpralos en la tienda con chispas."
		nada.mouse_filter = Control.MOUSE_FILTER_PASS
		col_r.add_child(nada)
		nada.add_child(Icono.crear("candado", Color(1, 1, 1, 0.5), 72.0))
		_lbl(nada, (Ic.SIGUIENTE + " " + Ic.CHISPA), L, ORO)
		col_r.add_child(FiltroPsp.texto_ayuda("Aún no tienes ninguno. Cómpralos en la tienda con las chispas que sueltan los rivales.", 16))
	else:
		var fe := HBoxContainer.new()
		fe.add_theme_constant_override("separation", 40)
		col_r.add_child(fe)
		fe.add_child(_carta_especial(""))
		for id in especiales:
			fe.add_child(_carta_especial(id))
	_pintar_especiales()
	_selector = _crear_selector(AZUL)
	_mover_selector.call_deferred(false)
	if not _cartas_esp.is_empty():
		_selector_esp = _crear_selector(ORO)
		_mover_a.call_deferred(_selector_esp, _cartas_esp, especial_sel, false)

	# ---- botones
	var abandonar := Button.new()
	abandonar.text = Ic.IZQUIERDA
	abandonar.tooltip_text = "Abandonar el torneo (Esc)"
	abandonar.add_theme_font_size_override("font_size", L)
	abandonar.anchor_top = 1; abandonar.anchor_bottom = 1
	abandonar.offset_left = 40; abandonar.offset_top = -96; abandonar.offset_right = 160; abandonar.offset_bottom = -16
	abandonar.focus_mode = Control.FOCUS_NONE
	abandonar.add_theme_stylebox_override("normal", _estilo(Color(0.14, 0.06, 0.3, 0.92), 10, Color(1, 1, 1, 0.2), 1, 10))
	abandonar.add_theme_stylebox_override("hover", _estilo(Color(0.26, 0.12, 0.5, 0.95), 10, ROJO, 1, 10))
	abandonar.pressed.connect(_abandonar)
	add_child(abandonar)
	_luchar = Button.new()
	_luchar.text = (Ic.DUELO + "  ¡A LUCHAR!")
	_luchar.tooltip_text = "Intro"
	_luchar.add_theme_font_size_override("font_size", L)
	_luchar.anchor_left = 1; _luchar.anchor_right = 1; _luchar.anchor_top = 1; _luchar.anchor_bottom = 1
	_luchar.offset_left = -500; _luchar.offset_top = -96; _luchar.offset_right = -40; _luchar.offset_bottom = -16
	_luchar.focus_mode = Control.FOCUS_NONE
	_luchar.add_theme_stylebox_override("normal", _estilo(Color(ORO, 0.25), 12, ORO, 2, 10))
	_luchar.add_theme_stylebox_override("hover", _estilo(Color(ORO, 0.45), 12, ORO, 2, 10))
	_luchar.pressed.connect(_a_luchar)
	add_child(_luchar)
	# ---- musica de combate: ◀ nombre ▶ (suena ya aqui)
	var mus := HBoxContainer.new()
	mus.anchor_left = 0.5; mus.anchor_right = 0.5; mus.anchor_top = 1; mus.anchor_bottom = 1
	mus.offset_left = -200; mus.offset_right = 200; mus.offset_top = -96; mus.offset_bottom = -16
	mus.alignment = BoxContainer.ALIGNMENT_CENTER
	mus.add_theme_constant_override("separation", 10)
	add_child(mus)
	for paso in [-1, 1]:
		var fl := Button.new()
		fl.text = Ic.ATRAS_TRI if paso < 0 else Ic.PLAY
		fl.custom_minimum_size = Vector2(72, 80)
		fl.focus_mode = Control.FOCUS_NONE
		fl.add_theme_font_size_override("font_size", L)
		fl.add_theme_stylebox_override("normal", _estilo(Color(0.14, 0.06, 0.3, 0.92), 10, Color(1, 1, 1, 0.2), 1, 4))
		fl.add_theme_stylebox_override("hover", _estilo(Color(0.26, 0.12, 0.5, 0.95), 10, ACCENT, 1, 4))
		fl.pressed.connect(_cambiar_musica.bind(paso))
		mus.add_child(fl)
		if paso < 0:
			_musica_lbl = _lbl(mus, "", L, ACCENT)
			_musica_lbl.custom_minimum_size.x = 180
			_musica_lbl.mouse_filter = Control.MOUSE_FILTER_PASS
			_musica_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_poner_musica_lbl()
	var b_ayuda := FiltroPsp.boton_ayuda(self)            # ? : que es cada cosa (F1)
	b_ayuda.anchor_top = 1; b_ayuda.anchor_bottom = 1
	b_ayuda.offset_left = 180; b_ayuda.offset_right = 252; b_ayuda.offset_top = -92; b_ayuda.offset_bottom = -20
	add_child(b_ayuda)
	var b_ficha := Button.new()                           # 📊 : abre/cierra las fichas de los dos para compararlas
	b_ficha.text = Ic.STATS
	b_ficha.tooltip_text = "Stats y ataques (Tab)"
	b_ficha.focus_mode = Control.FOCUS_NONE
	b_ficha.add_theme_font_size_override("font_size", L)
	b_ficha.add_theme_stylebox_override("normal", _estilo(Color(0.14, 0.06, 0.3, 0.92), 10, Color(1, 1, 1, 0.2), 1, 4))
	b_ficha.add_theme_stylebox_override("hover", _estilo(Color(0.26, 0.12, 0.5, 0.95), 10, ACCENT, 1, 4))
	b_ficha.anchor_top = 1; b_ficha.anchor_bottom = 1
	b_ficha.offset_left = 264; b_ficha.offset_right = 344; b_ficha.offset_top = -96; b_ficha.offset_bottom = -16
	b_ficha.pressed.connect(_alternar_fichas)
	add_child(b_ficha)
	var ayuda := FiltroPsp.texto_ayuda(("Rueda del ratón o clic: elegir Luminimal  ·  Intro: luchar  ·  Esc: abandonar  ·  " + Ic.ATRAS_TRI + " " + Ic.PLAY + ": música"), 16)
	ayuda.anchor_left = 0.5; ayuda.anchor_right = 0.5; ayuda.anchor_top = 1; ayuda.anchor_bottom = 1
	ayuda.offset_left = -400; ayuda.offset_right = 400; ayuda.offset_top = -120; ayuda.offset_bottom = -98
	add_child(ayuda)


## Fichas de TU y RIVAL: se abren y cierran juntas (boton 📊 o Tab)
func _alternar_fichas() -> void:
	var ver: bool = not _paneles_ficha[0].visible
	for p in _paneles_ficha:
		p.visible = ver


## Musica elegida: la nota y su numero (el nombre, en la ayuda del raton)
func _poner_musica_lbl() -> void:
	_musica_lbl.text = (Ic.NOTA + "%d") % (musica_sel + 1)
	_musica_lbl.tooltip_text = String(MUSICAS[musica_sel][1])


## Ficha: etiqueta, nombre, fase/tipo, stats y los 4 ataques (con su dano real, ya con la fuerza)
func _ficha(v: VBoxContainer, etiqueta: String, col: Color, nombre: String, fase: int, tipo: String, st: Dictionary,
		ataques: Array, oscuro: bool) -> void:
	for c in v.get_children():
		c.queue_free()
	v.add_theme_constant_override("separation", 4)
	# TU / RIVAL, la fase en puntos y el tipo en icono; el nombre, en la ayuda
	var cab := HBoxContainer.new()
	cab.add_theme_constant_override("separation", 12)
	cab.tooltip_text = nombre
	cab.mouse_filter = Control.MOUSE_FILTER_PASS
	v.add_child(cab)
	var et := _lbl(cab, etiqueta, L, col)
	et.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_lbl(cab, Ic.PUNTO.repeat(fase), L, Color("#b9a8ff") if oscuro else Color(1, 1, 1, 0.9))
	for t in tipo.split("·"):
		var tt := t.strip_edges()
		cab.add_child(Icono.crear(TIPO_ICONO.get(tt, "chispa"), TIPO_COLOR.get(tt, Color.WHITE), 52.0))
	v.add_child(FiltroPsp.texto_ayuda(nombre, 18, Color("#b9a8ff") if oscuro else Color.WHITE))
	# stats en barras con el numero grande: tu ficha y la del rival se comparan de un vistazo
	v.add_child(BarraStat.crear("vida", "%d" % int(st.vida), BarraStat.parte("vida", st.vida), Color("#ff7a8a"), "Vida", 44.0))
	v.add_child(BarraStat.crear("energia", "%d" % int(st.energia), BarraStat.parte("energia", st.energia),
		Color("#7ad7ff"), "Energía (+%s/s)" % String.num(float(st.regen) * DatosCombate.REGEN_MULT, 2).replace(".", ","), 44.0))
	v.add_child(BarraStat.crear("fuerza", "×%s" % String.num(float(st.fuerza), 1).replace(".", ","),
		BarraStat.parte("fuerza", st.fuerza), Color("#ffd27a"), "Fuerza", 44.0))
	# los 4 ataques: solo su DANO real, en 2 x 2 (el nombre y la energia, en la ayuda del raton)
	var rej := GridContainer.new()
	rej.columns = 2
	rej.add_theme_constant_override("h_separation", 16)
	v.add_child(rej)
	for a in ataques:
		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 6)
		h.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		h.tooltip_text = ("%s · " + Ic.RAYO + "%d") % [a.nombre, int(DatosCombate.coste(a))]
		h.mouse_filter = Control.MOUSE_FILTER_PASS
		rej.add_child(h)
		h.add_child(Icono.crear("dano", ORO, 40.0))
		_lbl(h, "%d" % roundi(float(a.dano) * float(st.fuerza)), L, ORO)


## Titulo legible encima de las criaturas y las peanas: con contorno oscuro
func _titulo(l: Label) -> void:
	l.add_theme_color_override("font_outline_color", Color(0.08, 0.02, 0.16, 0.95))
	l.add_theme_constant_override("outline_size", 8)


## Panel translucido para las fichas (van encima de las criaturas)
func _panel_ficha() -> PanelContainer:
	var pc := PanelContainer.new()
	pc.add_theme_stylebox_override("panel", _estilo(Color(0.12, 0.04, 0.26, 0.7), 14, Color(1, 1, 1, 0.08), 1, 14))
	pc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(pc)
	return pc


func _carta(id: String) -> Button:
	var fase := DatosCombate.fase_de(id, progreso)
	var osc := DatosCombate.es_oscuro(id, progreso)
	var b := Button.new()
	b.custom_minimum_size = Vector2(170, 190)
	b.focus_mode = Control.FOCUS_NONE
	b.toggle_mode = true
	b.tooltip_text = DatosCombate.nombre_de(id, progreso)
	b.pressed.connect(_elegir.bind(id))
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_FULL_RECT)
	v.offset_left = 8; v.offset_right = -8; v.offset_top = 8; v.offset_bottom = -8
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_theme_constant_override("separation", 2)
	b.add_child(v)
	var tr := TextureRect.new()
	tr.custom_minimum_size = Vector2(0, 110)
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_retrato(tr, id, fase, osc, true)
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(tr)
	var s := _lbl(v, Ic.PUNTO.repeat(fase), L, Color("#b9a8ff") if osc else Color(1, 1, 1, 0.85))   # su fase, en puntos
	s.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_cartas[id] = b
	return b


func _carta_especial(id: String) -> Button:
	var e: Dictionary = DatosCombate.especial(id) if id != "" else {}
	var b := Button.new()
	b.custom_minimum_size = Vector2(170, 190)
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
	var ic := _lbl(v, String(e.icono) if id != "" else Ic.NO, 72, col)
	ic.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	if id != "":                                      # su dano, en grande; nombre, tecla y que hace, en la ayuda
		var d := _lbl(v, "%d-%d" % [int(e.dano_min), int(e.dano_max)], L, ORO)
		d.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		b.tooltip_text = "%s (tecla %s)\n%s" % [e.nombre, OS.get_keycode_string(e.tecla), e.desc]
	else:
		b.tooltip_text = "Sin especial: solo tus 4 ataques"
	_cartas_esp[id] = b
	return b


func _pintar_yo() -> void:
	var fase := DatosCombate.fase_de(elegido, progreso)
	var osc := DatosCombate.es_oscuro(elegido, progreso)
	_poner_yo()
	_ficha(_yo_ficha, "TÚ", AZUL, DatosCombate.nombre_de(elegido, progreso),
		fase, _tipo(elegido, osc), _stats(elegido),
		DatosCombate.ataques_de(elegido, fase), osc)
	for id in _cartas:
		var b: Button = _cartas[id]
		var si: bool = id == elegido
		b.button_pressed = si
		b.add_theme_stylebox_override("normal", _estilo(Color(0.3, 0.14, 0.56, 0.97) if si else Color(0.14, 0.06, 0.3, 0.95), 12,
			AZUL if si else Color(1, 1, 1, 0.15), 3 if si else 1, 0))
		b.add_theme_stylebox_override("hover", _estilo(Color(AZUL, 0.3), 12, AZUL, 2, 0))
		b.add_theme_stylebox_override("pressed", b.get_theme_stylebox("normal"))
		b.add_theme_stylebox_override("hover_pressed", _estilo(Color(AZUL, 0.3), 12, AZUL, 3, 0))


func _pintar_especiales() -> void:
	for id in _cartas_esp:
		var b: Button = _cartas_esp[id]
		var si: bool = id == especial_sel
		b.button_pressed = si
		b.add_theme_stylebox_override("normal", _estilo(Color(0.36, 0.2, 0.08, 0.97) if si else Color(0.14, 0.06, 0.3, 0.95), 12,
			ORO if si else Color(1, 1, 1, 0.15), 3 if si else 1, 0))
		b.add_theme_stylebox_override("hover", _estilo(Color(ORO, 0.28), 12, ORO, 2, 0))
		b.add_theme_stylebox_override("pressed", b.get_theme_stylebox("normal"))
		b.add_theme_stylebox_override("hover_pressed", _estilo(Color(ORO, 0.28), 12, ORO, 3, 0))


func _elegir(id: String) -> void:
	if id == elegido:
		return
	elegido = id
	_pintar_yo()
	_mover_selector(true)
	if _yo_bicho and _yo_bicho.ap and _yo_bicho.ap.has_animation("idle_action"):
		_yo_bicho.reproducir("idle_action", 1.0, 0.2)     # sale a escena luciendose
	_t_accion = 5.0


func _elegir_especial(id: String) -> void:
	especial_sel = id
	_pintar_especiales()
	_mover_a(_selector_esp, _cartas_esp, especial_sel, true)


## Rueda del raton: pasa de un Luminimal tuyo al siguiente (arriba, al anterior)
func _input(ev: InputEvent) -> void:
	if ev is InputEventMouseButton and ev.pressed and mios.size() > 1 \
			and ev.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		var paso := 1 if ev.button_index == MOUSE_BUTTON_WHEEL_DOWN else -1
		_elegir(mios[posmod(mios.find(elegido) + paso, mios.size())])
		get_viewport().set_input_as_handled()


func _cambiar_musica(paso: int) -> void:
	musica_sel = posmod(musica_sel + paso, MUSICAS.size())
	_poner_musica_lbl()
	_sonar_musica()


## Pone a sonar (en bucle, con un fundido) la musica elegida
func _sonar_musica() -> void:
	var path := base_dir.path_join("musica/" + String(MUSICAS[musica_sel][0]))
	if not FileAccess.file_exists(path):
		return
	var st := AudioStreamMP3.new()
	st.data = FileAccess.get_file_as_bytes(path)
	st.loop = true
	_musica.stream = st
	_musica.volume_db = -30.0
	_musica.play()
	create_tween().tween_property(_musica, "volume_db", -8.0, 0.8)


func _unhandled_input(ev: InputEvent) -> void:
	if ev is InputEventKey and ev.pressed and not ev.echo:
		if ev.keycode in [KEY_ENTER, KEY_KP_ENTER]:
			_a_luchar()
		elif ev.keycode == KEY_ESCAPE:
			_abandonar()
		elif ev.keycode == KEY_TAB:
			_alternar_fichas()


func _a_luchar() -> void:
	if _saliendo:
		return
	Engine.set_meta("luchador", elegido)
	Engine.set_meta("torneo_especial", especial_sel)
	Engine.set_meta("torneo_musica", String(MUSICAS[musica_sel][0]))
	Engine.set_meta("torneo", ronda)
	_salir("res://combate.tscn")


## Dejar el torneo: vuelve a donde se vino (el mapa), sin torneo a medias
func _abandonar() -> void:
	if _saliendo:
		return
	for k in ["torneo", "torneo_especial", "torneo_musica", "torneo_id"]:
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
	tw.parallel().tween_property(_musica, "volume_db", -40.0, 0.6)
	tw.tween_callback(func(): get_tree().change_scene_to_file(escena))


# ------------------------------------------------------------- escenario 3D ----
func _escenario() -> void:
	var cont := SubViewportContainer.new()
	cont.stretch = true
	cont.set_anchors_preset(Control.PRESET_FULL_RECT)       # a pantalla completa: las criaturas lo ocupan casi todo
	cont.mouse_filter = Control.MOUSE_FILTER_IGNORE
	cont.z_index = -1                                    # detras de los textos y las cartas (el fondo va a -2)
	add_child(cont)
	_vista = SubViewport.new()
	_vista.transparent_bg = true
	_vista.own_world_3d = true
	_vista.msaa_3d = Viewport.MSAA_4X
	cont.add_child(_vista)
	_mundo = Node3D.new()
	_vista.add_child(_mundo)
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	var cielo := Sky.new()                              # solo para los reflejos (escamas, metal)
	var csm := ProceduralSkyMaterial.new()
	csm.sky_top_color = Color("#6f8fc4"); csm.sky_horizon_color = Color("#d8c8b0")
	csm.ground_bottom_color = Color("#1a1f2a"); csm.ground_horizon_color = Color("#8a8f99")
	cielo.sky_material = csm
	env.sky = cielo
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#c8d4e8")
	env.ambient_light_energy = 0.6
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	_mundo.add_child(we)
	var sol := DirectionalLight3D.new()
	sol.rotation_degrees = Vector3(-40, 20, 0)
	sol.light_energy = 1.2
	sol.shadow_enabled = true
	_mundo.add_child(sol)
	for lado in [-1.0, 1.0]:                            # contraluz de su color: azul tu lado, rojo el del rival
		var l := OmniLight3D.new()
		l.position = Vector3(lado * (SEPARA + 1.0), 2.2, -1.2)
		l.light_color = AZUL if lado < 0 else ROJO
		l.light_energy = 2.5
		l.omni_range = 5.0
		_mundo.add_child(l)
	var cam := Camera3D.new()
	cam.fov = 30.0
	cam.position = Vector3(0, 0.7, 5.6)
	_mundo.add_child(cam)
	cam.look_at(Vector3(0, 0.46, 0))                     # las peanas quedan justo encima de las cartas
	_peana_yo = _peana(-SEPARA, AZUL, 62.0)
	_peana_rival = _peana(SEPARA, ROJO, -62.0)


## Peana con un aro de luz; la criatura va encima mirando hacia el centro (y algo hacia la camara)
func _peana(x: float, col: Color, giro: float) -> Node3D:
	var p := Node3D.new()
	p.position = Vector3(x, 0, 0)
	_mundo.add_child(p)
	var disco := MeshInstance3D.new()
	var cy := CylinderMesh.new()
	cy.top_radius = 0.95; cy.bottom_radius = 0.98; cy.height = 0.05; cy.radial_segments = 64
	disco.mesh = cy
	disco.position.y = -0.025
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
uniform vec3 col;
void fragment() {
	vec2 uv = UV * 2.0 - 1.0;
	float r = length((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xz - NODE_POSITION_WORLD.xz);
	float aro = smoothstep(0.05, 0.0, abs(r - 0.85)) + 0.5 * smoothstep(0.04, 0.0, abs(r - 0.58));
	float pulso = 0.6 + 0.4 * sin(TIME * 2.5 - r * 3.0);
	ALBEDO = vec3(0.06, 0.07, 0.1);
	EMISSION = col * aro * pulso * 1.6;
	ROUGHNESS = 0.5;
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	m.set_shader_parameter("col", Vector3(col.r, col.g, col.b))
	disco.material_override = m
	p.add_child(disco)
	var giro_n := Node3D.new()
	giro_n.name = "giro"
	giro_n.rotation_degrees.y = giro
	p.add_child(giro_n)
	return giro_n


## Carga una criatura (o la reutiliza), la escala para caber en LARGO x ALTO y la centra en su peana
func _bicho(clave: String, glb: String, color: Dictionary, peana: Node3D) -> Node3D:
	var b = _bichos.get(clave)
	if b == null:
		b = Luchador.new()
		b.gain_db = -16.0
		peana.add_child(b)
		if not b.cargar(base_dir.path_join(glb)):
			push_error("No se pudo cargar " + glb)
			return b
		b.colorear(color)
		var bb_ = b
		b.ap.animation_finished.connect(func(n):           # tras su idle action vuelve al idle
			if String(n) != "idle" and is_instance_valid(bb_):
				bb_.reproducir("idle", 1.0, 0.3))
		var caja := AABB()
		var primera := true
		for mi in b.model.find_children("*", "MeshInstance3D", true, false):
			var bb: AABB = b.global_transform.affine_inverse() * (mi as MeshInstance3D).global_transform * (mi as MeshInstance3D).get_aabb()
			caja = bb if primera else caja.merge(bb)
			primera = false
		var k := minf(LARGO / maxf(caja.size.z, 0.01), ALTO / maxf(caja.size.y, 0.01))
		k = minf(k, LARGO / maxf(caja.size.x, 0.01))
		b.scale = Vector3.ONE * k
		var c := caja.get_center()
		b.position = Vector3(-c.x * k, -caja.position.y * k, -c.z * k)
		_bichos[clave] = b
	elif b.get_parent() == null:
		peana.add_child(b)                                 # vuelve a escena (empieza otra vez en su idle)
		b.reproducir("idle", 1.0, 0.0)
	return b


func _poner_yo() -> void:
	if _peana_yo == null:
		return
	var clave := elegido + ("_oscuro" if DatosCombate.es_oscuro(elegido, progreso) else "")
	for k in _bichos:
		var b: Node3D = _bichos[k]
		if b != _rival_bicho and k != clave and b.get_parent() != null:
			# fuera de la escena (no basta con ocultarlo: sus rayos van sueltos, "top_level", y se quedarian ahi)
			b.get_parent().remove_child(b)
	_yo_bicho = _bicho(clave, DatosCombate.glb_de(elegido, progreso), DatosCombate.color_de(elegido, progreso), _peana_yo)


## SELECTOR: una MIRA DE VISOR hexagonal (como el escaner de caza) sobre la carta elegida. Hexagono holografico de
## doble linea con nodos en los vertices que laten, dos chispas que lo recorren, un barrido de luz y dos chevrones
## a los lados que se cierran sobre la carta. Se desliza de una carta a otra (la elegida crece, las otras se apagan).
const SHADER_SEL := """
shader_type canvas_item;
uniform vec2 tam = vec2(300.0);
uniform float r = 100.0;          // radio interior del hexagono (px), de punta arriba
uniform vec4 col : source_color = vec4(0.3, 0.7, 1.0, 1.0);
float sd_hex(vec2 p, float ri) {
	const vec3 k = vec3(-0.866025404, 0.5, 0.577350269);
	p = abs(p.yx);                      // de punta arriba
	p -= 2.0 * min(dot(k.xy, p), 0.0) * k.xy;
	p -= vec2(clamp(p.x, -k.z * ri, k.z * ri), ri);
	return length(p) * sign(p.y);
}
float tri(vec2 p, vec2 a, vec2 b, vec2 c) {     // 1 dentro del triangulo abc
	vec2 e0 = b - a, e1 = c - b, e2 = a - c;
	float s0 = e0.x * (p.y - a.y) - e0.y * (p.x - a.x);
	float s1 = e1.x * (p.y - b.y) - e1.y * (p.x - b.x);
	float s2 = e2.x * (p.y - c.y) - e2.y * (p.x - c.x);
	return step(0.0, s0) * step(0.0, s1) * step(0.0, s2) + step(s0, 0.0) * step(s1, 0.0) * step(s2, 0.0);
}
void fragment() {
	vec2 p = (UV - 0.5) * tam;
	float pulso = 0.5 + 0.5 * sin(TIME * 4.0);
	float R = r / 0.866025404;                         // radio de los vertices
	float d = sd_hex(p, r);
	float linea = smoothstep(2.4, 0.4, abs(d));
	float linea2 = smoothstep(1.4, 0.2, abs(d + 7.0)) * 0.55;   // segunda linea, por dentro
	float halo = (1.0 - step(d, 0.0)) * exp(-max(d, 0.0) / 7.0) * 0.6;
	// chispas que recorren el hexagono (por el angulo), en sentidos opuestos
	float ang = atan(p.x, p.y);
	float s1 = pow(0.5 + 0.5 * cos(ang - TIME * 2.4), 26.0);
	float s2 = pow(0.5 + 0.5 * cos(ang + TIME * 1.6 + 2.5), 26.0);
	float chispa = (s1 + s2) * smoothstep(8.0, 0.0, abs(d));
	// nodos en los 6 vertices (de punta arriba: a 90 + 60k grados)
	float nodos = 0.0;
	for (int k = 0; k < 6; k++) {
		float a = radians(90.0 + 60.0 * float(k));
		vec2 v = vec2(cos(a), sin(a)) * R;
		float dv = length(p - v);
		nodos += smoothstep(4.5 + 1.5 * pulso, 2.5, dv) + 0.35 * smoothstep(11.0, 4.0, dv) * pulso;
	}
	// barrido de luz que baja por dentro del hexagono
	float dentro = step(d, 0.0);
	float barrido = dentro * smoothstep(14.0, 0.0, abs(fract(p.y / (2.0 * R) + 0.5 - TIME * 0.35) - 0.5) * 2.0 * R) * 0.16;
	// chevrones a izquierda y derecha que se cierran hacia la carta
	float ch = 0.0;
	for (int lado = -1; lado <= 1; lado += 2) {
		float x0 = float(lado) * (r + 10.0 + 7.0 * pulso);
		float sx = float(lado);
		ch += tri(p, vec2(x0, 0.0), vec2(x0 + sx * 13.0, -13.0), vec2(x0 + sx * 13.0, 13.0));
		ch += 0.5 * tri(p, vec2(x0 + sx * 11.0, 0.0), vec2(x0 + sx * 21.0, -10.0), vec2(x0 + sx * 21.0, 10.0));
	}
	vec3 rgb = col.rgb * (linea * (0.8 + 0.2 * pulso) + linea2 + halo + barrido) + vec3(1.0) * (chispa + nodos * 0.9 + ch * 0.85)
		+ col.rgb * ch * 0.4;
	float alfa = clamp(linea + linea2 + halo + barrido + chispa + nodos + ch, 0.0, 1.0);
	COLOR = vec4(rgb, alfa);
}
"""


func _crear_selector(col: Color) -> ColorRect:
	var rc := ColorRect.new()
	rc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	rc.color = Color(1, 1, 1, 1)
	var sh := Shader.new()
	sh.code = SHADER_SEL
	var m := ShaderMaterial.new()
	m.shader = sh
	m.set_shader_parameter("col", col)
	rc.material = m
	rc.z_index = -1                                       # detras de las cartas (el fondo va a -2): la carta se monta encima
	add_child(rc)
	return rc


## Lleva un selector a una carta (deslizandose, o de golpe al empezar); la carta elegida crece y las otras se apagan
func _mover_a(sel: ColorRect, cartas: Dictionary, clave: String, animar: bool) -> void:
	if sel == null or not cartas.has(clave):
		return
	var carta: Control = cartas[clave]
	if carta.size.x < 30.0:                               # aun sin colocar: al frame siguiente
		_mover_a.call_deferred(sel, cartas, clave, animar)
		return
	for k in cartas:
		var c: Control = cartas[k]
		c.pivot_offset = c.size * 0.5
		var si: bool = k == clave
		var tw := create_tween().set_parallel().set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		tw.tween_property(c, "scale", Vector2.ONE * (1.06 if si else 0.94), 0.25 if animar else 0.01)
		tw.tween_property(c, "modulate", Color(1, 1, 1) if si else Color(0.6, 0.64, 0.74), 0.25 if animar else 0.01)
	var ri := carta.size.x * 1.06 * 0.5 + 7.0             # el hexagono, detras de la carta (ya crecida), asoma por los lados
	var lado := 2.0 * (ri / 0.866 + 26.0)
	(sel.material as ShaderMaterial).set_shader_parameter("r", ri)
	(sel.material as ShaderMaterial).set_shader_parameter("tam", Vector2(lado, lado))
	var rr := Rect2(carta.get_global_rect().get_center() - Vector2(lado, lado) * 0.5, Vector2(lado, lado))
	if not animar:
		sel.position = rr.position
		sel.size = rr.size
		return
	var tw2 := create_tween().set_parallel().set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw2.tween_property(sel, "position", rr.position, 0.3)
	tw2.tween_property(sel, "size", rr.size, 0.3)


func _mover_selector(animar: bool) -> void:
	_mover_a(_selector, _cartas, elegido, animar)


## De vez en cuando, uno de los dos hace su idle action (se pican antes del combate)
func _process(delta: float) -> void:
	_sel_t += delta
	_t_accion -= delta
	if _t_accion > 0.0:
		return
	_t_accion = randf_range(4.0, 7.0)
	var b: Node3D = _yo_bicho if randf() < 0.5 else _rival_bicho
	if b and b.ap and b.ap.has_animation("idle_action") and b.ap.current_animation == "idle":
		b.reproducir("idle_action", 1.0, 0.25)


## Los que estaban fuera de la escena no los libera nadie: se liberan aqui
func _exit_tree() -> void:
	for k in _bichos:
		var b: Node3D = _bichos[k]
		if is_instance_valid(b) and b.get_parent() == null:
			b.free()
