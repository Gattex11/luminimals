extends Control
## CATALOGO: todas las criaturas de un vistazo, en una rejilla de retratos sobre el fondo de consola.
##   Cada COLUMNA es una familia (Lightdrog, Skylance, Isopod... y huecos «?» para las que faltan por descubrir)
##   y cada FILA una forma (Pup, Colt, Max). Las que aun no tienes salen como silueta.
##   Dos paginas (flechas laterales, A / D): LUMINIMALS y OSCUROS (las formas oscuras, en su propia seccion).
## Teclas: flechas mover · Espacio ampliar (ficha grande) · Enter ver en el bestiario (3D, combatir) ·
##         Q / E pestanas de la consola (mapa / tienda) · M ir a cazar (mapa) · Esc menu
## Pruebas: --captura=t1,t2 (capturas/cat_XX.png) --pagina=1 (abre los Oscuros) --ampliar --nuevo=isopod
## Tras CAPTURAR un Luminimal nuevo (Engine meta "cat_nuevo" = id) se abre su ficha ampliada con musica/captura_completa.mp3

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const Bestiario := preload("res://scripts/bestiario.gd")
const DatosCombate := preload("res://scripts/datos_combate.gd")
const UI := preload("res://scripts/consola_ui.gd")
const Icono := preload("res://scripts/icono.gd")
const BarraStat := preload("res://scripts/barra_stat.gd")
const Luchador := preload("res://scripts/luchador.gd")
const FiltroPsp := preload("res://scripts/filtro_psp.gd")
const TIPO_ICONO := {"Eléctrico": "energia", "Agua": "agua", "Sombra": "sombra", "Tierra": "tierra", "Fuego": "fuego"}
const TIPO_COLOR := {"Eléctrico": Color("#ffe23a"), "Agua": Color("#5ab8ff"), "Sombra": Color("#b58cff"), "Tierra": Color("#f0b04a"), "Fuego": Color("#ff6a3a")}
const FondoHud := preload("res://scripts/fondo_hud.gd")
const PROGRESO := "user://progreso.json"
const COLUMNAS := 5
const FILAS := 3
const CELDA := Vector2(248, 180)
const PAGINAS := ["LUMINIMALS", "OSCUROS"]
## Retratos que salen demasiado grandes en su casilla (los muy rechonchos llenan toda la altura): su escala
const ESCALA_RETRATO := {"retratos/isopod_pup.png": 0.74}

var base_dir := ""
var _prog: Dictionary = {}
var pagina := 0
var sel := Vector2i(0, 0)
var celdas: Array = []            # [fila][col] -> {"boton", "retrato", "marco", "dato"}
var rejilla: Control
var pagina_lbl: Label
var nombre_lbl: Label
var ampliada: Control
var fundido: ColorRect
var _saliendo := false
var _t := 0.0
var _capturas: Array = []
var _imgs: Dictionary = {}        # ruta -> ImageTexture (cache)
var _giro: Node3D                 # ficha ampliada: la criatura en 3D gira sola; arrastrando con el raton, a mano
var _arrastrando := false
var _musica: AudioStreamPlayer     # la de captura, al cerrar su ficha, vuelve a ser la del catalogo


func _ready() -> void:
	base_dir = ProjectSettings.globalize_path("res://") if OS.has_feature("editor") \
		else OS.get_executable_path().get_base_dir() + "/"
	if FileAccess.file_exists(PROGRESO):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if d is Dictionary:
			_prog = d
	var abrir_ampliada := false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
		elif a.begins_with("--pagina="):
			pagina = clampi(int(a.get_slice("=", 1)), 0, PAGINAS.size() - 1)
		elif a == "--ampliar":
			abrir_ampliada = true
		elif a.begins_with("--nuevo="):
			Engine.set_meta("cat_nuevo", a.get_slice("=", 1))
	if Engine.has_meta("cat_sel"):                    # vuelves del bestiario: esa criatura seleccionada
		var cs: Array = Engine.get_meta("cat_sel")
		Engine.remove_meta("cat_sel")
		pagina = 1 if bool(cs[2]) else 0
		sel = Vector2i(int(cs[0]), FILAS - 1 if bool(cs[2]) else int(cs[1]))
	var pista := "bestiario.mp3"
	if Engine.has_meta("cat_nuevo"):                  # vienes de CAPTURAR un Luminimal nuevo: su ficha ampliada y la musica de captura
		var id := String(Engine.get_meta("cat_nuevo"))
		Engine.remove_meta("cat_nuevo")
		for c in Bestiario.LINEAS.size():
			if Bestiario.LINEAS[c].id == id:
				pagina = 0
				sel = Vector2i(c, 0)                      # se captura en forma Pup
				abrir_ampliada = true
		pista = "captura_completa.mp3"
		Engine.remove_meta("musica_pos_captura_completa")   # siempre desde el principio
	theme = Theme.new()
	theme.default_font = UI.fuente(800)
	_musica = load("res://scripts/musica_menu.gd").crear(pista, -8.0 if pista != "bestiario.mp3" else -10.0)
	add_child(_musica)
	var fondo := FondoHud.new()
	fondo.centro = Vector2(0.5, 0.52)
	add_child(fondo)
	UI.cabecera(self, "catalogo", _ir)
	pagina_lbl = UI.pie(self, [["M", "Ir a cazar", func(): _ir("res://mapa.tscn")]],
		[["Espacio", "Ampliar", _ampliar], ["Enter", "Ver Luminimal", _ver]])
	UI.flecha(self, true, func(): _pasar(-1))
	UI.flecha(self, false, func(): _pasar(1))
	nombre_lbl = UI.etiqueta("", 52, Color.WHITE, 900, 10, UI.TINTA)
	nombre_lbl.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	nombre_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	nombre_lbl.offset_left = -400; nombre_lbl.offset_right = 400
	nombre_lbl.offset_top = -164; nombre_lbl.offset_bottom = -96
	add_child(nombre_lbl)
	rejilla = Control.new()
	rejilla.set_anchors_preset(Control.PRESET_CENTER)
	add_child(rejilla)
	fundido = ColorRect.new()
	fundido.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	fundido.color = Color(0, 0, 0.05, 1)
	fundido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fundido)
	create_tween().tween_property(fundido, "color:a", 0.0, 0.4)
	_montar()
	if abrir_ampliada:
		_ampliar()
	if pista == "captura_completa.mp3" and ampliada:
		_cartel_capturado()


## «¡LUMINIMAL CAPTURADO!» encima de su ficha ampliada (entre la cabecera y la ficha), con un rebote
func _cartel_capturado() -> void:
	var c := UI.etiqueta("¡LUMINIMAL CAPTURADO!", 64, UI.AMARILLO, 900, 12, UI.TINTA)
	c.set_anchors_preset(Control.PRESET_CENTER_TOP)
	c.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	c.offset_left = -600; c.offset_right = 600; c.offset_top = 98; c.offset_bottom = 172
	c.pivot_offset = Vector2(600, 37)
	c.scale = Vector2(0.2, 0.2)
	ampliada.add_child(c)
	var tw := create_tween()
	tw.tween_interval(0.35)
	tw.tween_property(c, "scale", Vector2.ONE, 0.5).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


# ------------------------------------------------------------------ datos ----
## Lo que hay en la casilla (fila = forma, col = familia) de la pagina actual
func _dato(fila: int, col: int) -> Dictionary:
	if col >= Bestiario.LINEAS.size():
		return {}                                     # familia aun por descubrir
	var linea: Dictionary = Bestiario.LINEAS[col]
	var id: String = linea.id
	var fichas: Array = linea.fichas
	if pagina == 1:                                   # OSCUROS: solo hay una forma oscura por familia (la del Max)
		if fila != FILAS - 1 or not DatosCombate.OSCUROS.has(id):
			return {}
		var o: Dictionary = DatosCombate.OSCUROS[id]
		return {"nombre": o.nombre, "retrato": o.retrato, "tipo": o.tipo, "fase": "Forma oscura", "texto": o.texto,
			"tiene": DatosCombate.es_oscuro(id, _prog), "linea": col, "ficha": fichas.size() - 1, "oscuro": true}
	if fila >= fichas.size():
		return {}
	var f: Dictionary = fichas[fila]
	var tiene: bool = DatosCombate.tiene(id, _prog) and fila < DatosCombate.fase_de(id, _prog)
	if fila == fichas.size() - 1 and DatosCombate.es_oscuro(id, _prog):
		tiene = true                                  # se volvio oscuro: el Max lo tuviste
	return {"nombre": f.nombre, "retrato": f.retrato, "tipo": f.tipo, "fase": f.fase, "texto": f.texto, "tiene": tiene,
		"linea": col, "ficha": fila, "oscuro": false}


## En el catalogo todas van de CUERPO ENTERO: si el retrato es solo la cabeza (los Lightdrog), hay un
## <retrato>_cuerpo.png al lado y se usa ese
func _textura(ruta: String) -> Texture2D:
	var cuerpo := ruta.get_basename() + "_cuerpo.png"
	if FileAccess.file_exists(base_dir.path_join(cuerpo)):
		ruta = cuerpo
	if not _imgs.has(ruta):
		var p := base_dir.path_join(ruta)
		_imgs[ruta] = ImageTexture.create_from_image(Image.load_from_file(p)) if FileAccess.file_exists(p) else null
	return _imgs[ruta]


# ------------------------------------------------------------------ rejilla ----
func _montar() -> void:
	for h in rejilla.get_children():
		h.queue_free()
	celdas.clear()
	var total := Vector2(COLUMNAS * CELDA.x, FILAS * CELDA.y)
	for fila in FILAS:
		var fila_c: Array = []
		for col in COLUMNAS:
			fila_c.append(_celda(fila, col, Vector2(col * CELDA.x, fila * CELDA.y + 20) - total * 0.5))
		celdas.append(fila_c)
	pagina_lbl.text = Ic.PUNTO.repeat(pagina + 1) + Ic.PUNTO_VACIO.repeat(PAGINAS.size() - pagina - 1) if pagina == 0 \
		else Ic.PUNTO_VACIO.repeat(pagina) + Ic.PUNTO                    # en que pagina estas, en puntos
	pagina_lbl.tooltip_text = PAGINAS[pagina]
	if _dato(sel.y, sel.x).is_empty():                 # en los Oscuros solo hay fila de abajo
		sel = _primera()
	_mover(Vector2i.ZERO)


func _primera() -> Vector2i:
	for fila in FILAS:
		for col in COLUMNAS:
			if not _dato(fila, col).is_empty():
				return Vector2i(col, fila)
	return Vector2i.ZERO


func _celda(fila: int, col: int, pos: Vector2) -> Dictionary:
	var d := _dato(fila, col)
	var b := Button.new()
	b.position = pos + Vector2(14, 10)
	b.size = CELDA - Vector2(28, 20)
	b.focus_mode = Control.FOCUS_NONE
	var vacio := StyleBoxEmpty.new()
	for est in ["normal", "hover", "pressed", "focus"]:
		b.add_theme_stylebox_override(est, vacio)
	rejilla.add_child(b)
	# plato de cristal detras del retrato
	var plato := Panel.new()
	plato.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	plato.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.55, 0.7, 1.0, 0.10 if not d.is_empty() else 0.04)
	sb.set_corner_radius_all(22)
	sb.border_color = Color(0.8, 0.9, 1.0, 0.18)
	sb.set_border_width_all(2)
	plato.add_theme_stylebox_override("panel", sb)
	b.add_child(plato)
	var ret := TextureRect.new()
	ret.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	# el retrato asoma un poco por arriba: asi los bichos rechonchos (que se ajustan por altura) salen tan
	# grandes como los alargados (que se ajustan por anchura)
	ret.offset_left = 0; ret.offset_right = 0; ret.offset_top = -24; ret.offset_bottom = -2
	ret.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ret.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	ret.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(ret)
	if not d.is_empty():
		ret.texture = _textura(d.retrato)
		var k: float = ESCALA_RETRATO.get(d.retrato, 1.0)
		if k < 1.0:                                       # mas pequeno, con los pies donde estaban
			var alto := b.size.y + 22.0
			ret.offset_left = b.size.x * (1.0 - k) * 0.5; ret.offset_right = -ret.offset_left
			ret.offset_top = -24.0 + alto * (1.0 - k)
		if not d.tiene:
			ret.modulate = Color(0.12, 0.04, 0.25, 0.92)          # silueta: aun no la tienes
		if pagina == 0:                                   # su forma, en grande, en la esquina
			var marca := UI.etiqueta(["PUP", "COLT", "MAX"][fila], 52,
				Color.WHITE if d.tiene else Color(1, 1, 1, 0.45), 900, 8, UI.TINTA)
			marca.position = Vector2(b.size.x - 170, b.size.y - 66)
			marca.size = Vector2(160, 64)
			marca.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			b.add_child(marca)
		else:                                             # forma oscura: la luna
			var luna := Icono.crear("sombra", Color("#b58cff") if d.tiene else Color(1, 1, 1, 0.45), 52.0)
			luna.position = Vector2(b.size.x - 62, b.size.y - 62)
			b.add_child(luna)
	if d.is_empty() or not d.tiene:
		var q := UI.etiqueta("?", 64, Color(1, 1, 1, 0.35 if d.is_empty() else 0.6), 900)
		q.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		q.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		q.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		q.mouse_filter = Control.MOUSE_FILTER_IGNORE
		b.add_child(q)
	# marco de seleccion: esquinas verde-amarillo que laten
	var marco := Control.new()
	marco.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	marco.mouse_filter = Control.MOUSE_FILTER_IGNORE
	marco.visible = false
	marco.draw.connect(func(): _dibujar_marco(marco))
	b.add_child(marco)
	b.mouse_entered.connect(func():
		if not d.is_empty() and ampliada == null:
			sel = Vector2i(col, fila)
			_mover(Vector2i.ZERO))
	b.pressed.connect(func():
		if not d.is_empty():
			sel = Vector2i(col, fila)
			_ver())
	return {"boton": b, "retrato": ret, "marco": marco, "dato": d}


func _dibujar_marco(m: Control) -> void:
	var s := m.size
	var k := 0.5 + 0.5 * sin(_t * 6.0)
	var col := UI.VERDE.lerp(UI.AMARILLO, k)
	var e := 34.0 + 6.0 * k                        # largo de cada esquina
	var g := 6.0
	var o := -6.0 - 3.0 * k
	for c in [Vector2(o, o), Vector2(s.x - o, o), Vector2(o, s.y - o), Vector2(s.x - o, s.y - o)]:
		var dx := e if c.x < s.x * 0.5 else -e
		var dy := e if c.y < s.y * 0.5 else -e
		m.draw_line(c, c + Vector2(dx, 0), col, g)
		m.draw_line(c, c + Vector2(0, dy), col, g)
	m.draw_rect(Rect2(Vector2.ZERO, s), Color(col, 0.10 + 0.08 * k))


func _mover(d: Vector2i) -> void:
	if d != Vector2i.ZERO:
		var p := sel
		for i in COLUMNAS * FILAS:                     # salta los huecos vacios en esa direccion
			p = Vector2i(posmod(p.x + d.x, COLUMNAS), posmod(p.y + d.y, FILAS))
			if not _dato(p.y, p.x).is_empty():
				sel = p
				break
	for fila in FILAS:
		for col in COLUMNAS:
			var c: Dictionary = celdas[fila][col]
			var on := Vector2i(col, fila) == sel
			c.marco.visible = on
			c.boton.scale = Vector2.ONE * (1.06 if on else 1.0)
			c.boton.pivot_offset = c.boton.size * 0.5
	var d_: Dictionary = _dato(sel.y, sel.x)
	nombre_lbl.text = "" if d_.is_empty() else (d_.nombre if d_.tiene else "???")


func _pasar(k: int) -> void:
	if ampliada:
		return
	pagina = posmod(pagina + k, PAGINAS.size())
	_montar()


# ---------------------------------------------------------------- acciones ----
## Ficha grande sobre el catalogo (Espacio / Esc para cerrar)
func _ampliar() -> void:
	if ampliada:
		_cerrar_ampliada()
		return
	var d := _dato(sel.y, sel.x)
	if d.is_empty():
		return
	ampliada = Control.new()
	ampliada.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(ampliada)
	move_child(ampliada, fundido.get_index())
	var velo := ColorRect.new()
	velo.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	velo.color = Color(0.08, 0.02, 0.18, 0.7)
	velo.gui_input.connect(func(e): if e is InputEventMouseButton and e.pressed: _cerrar_ampliada())
	ampliada.add_child(velo)
	var p := Panel.new()
	p.set_anchors_preset(Control.PRESET_CENTER)
	p.offset_left = -560; p.offset_right = 560; p.offset_top = -280; p.offset_bottom = 300
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.2, 0.08, 0.42, 0.96)
	sb.set_corner_radius_all(26)
	sb.border_color = UI.AMARILLO
	sb.set_border_width_all(3)
	sb.shadow_color = Color(0, 0, 0.1, 0.5)
	sb.shadow_size = 24
	p.add_theme_stylebox_override("panel", sb)
	ampliada.add_child(p)
	if d.tiene:
		p.add_child(_vista_3d(d))                     # las que tienes, en 3D con su animacion
	else:
		var ret := TextureRect.new()                  # las que no: su silueta
		ret.position = Vector2(30, 30); ret.size = Vector2(520, 520)
		ret.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		ret.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		ret.texture = _textura(d.retrato)
		ret.modulate = Color(0.12, 0.04, 0.25, 0.92)
		p.add_child(ret)
	var tit := UI.etiqueta(d.nombre if d.tiene else "???", 52, UI.AMARILLO, 900, 8, UI.TINTA)
	tit.position = Vector2(580, 40)
	p.add_child(tit)
	# todo grafico: puntos de fase, icono de tipo y barras de stats; la descripcion, en el modo ayuda (F1)
	var info := VBoxContainer.new()
	info.position = Vector2(582, 112)
	info.custom_minimum_size = Vector2(500, 0)
	info.add_theme_constant_override("separation", 12)
	p.add_child(info)
	var fila := HBoxContainer.new()
	fila.add_theme_constant_override("separation", 14)
	info.add_child(fila)
	var forma := int(d.ficha) + 1
	var pips := UI.etiqueta(Ic.PUNTO.repeat(forma) + Ic.PUNTO_VACIO.repeat(3 - forma) if not d.oscuro else (Ic.PUNTO + Ic.PUNTO + Ic.PUNTO), 52, UI.AMARILLO, 900)
	pips.tooltip_text = String(d.fase)
	fila.add_child(pips)
	if d.tiene:
		for t in String(d.tipo).split("·"):
			var tt := t.strip_edges()
			var ic := Icono.crear(TIPO_ICONO.get(tt, "chispa"), TIPO_COLOR.get(tt, Color.WHITE), 52.0)
			ic.tooltip_text = tt
			ic.mouse_filter = Control.MOUSE_FILTER_PASS
			fila.add_child(ic)
		var st: Dictionary = DatosCombate.stats_de(forma, bool(d.oscuro))
		info.add_child(BarraStat.crear("vida", "%d" % int(st.vida), BarraStat.parte("vida", st.vida), Color("#ff7a8a"), "Vida"))
		info.add_child(BarraStat.crear("energia", "%d" % int(st.energia), BarraStat.parte("energia", st.energia),
			Color("#7fe8ff"), "Energía"))
		info.add_child(BarraStat.crear("fuerza", "×%s" % String.num(float(st.fuerza), 1).replace(".", ","),
			BarraStat.parte("fuerza", st.fuerza), Color("#ffd24d"), "Fuerza"))
	var txt := FiltroPsp.texto_ayuda(d.texto if d.tiene else "Aún no lo tienes. Sigue explorando el mapa del mundo para encontrarlo.", 18)
	txt.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	txt.custom_minimum_size = Vector2(500, 0)
	info.add_child(txt)
	if d.tiene:
		var ver := UI.atajo("Enter", "Ver Luminimal", _ver)
		ver.position = Vector2(582, 500)
		ver.add_theme_color_override("font_color", UI.AMARILLO)
		p.add_child(ver)
	ampliada.modulate.a = 0.0
	create_tween().tween_property(ampliada, "modulate:a", 1.0, 0.15)


func _cerrar_ampliada() -> void:
	if ampliada:
		ampliada.queue_free()
		ampliada = null
		_giro = null
		_arrastrando = false
		if _musica and _musica.clave == "musica_pos_captura_completa":   # sales de "¡LUMINIMAL CAPTURADO!": musica normal
			var vieja := _musica
			_musica = load("res://scripts/musica_menu.gd").crear("bestiario.mp3", -10.0)
			add_child(_musica)
			var tw := create_tween()
			tw.tween_property(vieja, "volume_db", -40.0, 0.8)
			tw.tween_callback(vieja.queue_free)


## La criatura de la ficha ampliada EN 3D: su modelo con su idle (y de vez en cuando su idle action), girando
## despacio sobre un aro de luz; se puede girar arrastrando con el raton
func _vista_3d(d: Dictionary) -> Control:
	var id: String = Bestiario.LINEAS[int(d.linea)].id
	var glb: String = DatosCombate.OSCUROS[id].glb if d.oscuro else Bestiario.LINEAS[int(d.linea)].fichas[int(d.ficha)].glb
	var cont := SubViewportContainer.new()
	cont.stretch = true
	cont.position = Vector2(20, 20); cont.size = Vector2(540, 540)
	cont.gui_input.connect(func(e):
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
			_arrastrando = e.pressed
		elif e is InputEventMouseMotion and _arrastrando and _giro:
			_giro.rotation.y += e.relative.x * 0.01)
	var vista := SubViewport.new()
	vista.transparent_bg = true
	vista.own_world_3d = true
	vista.msaa_3d = Viewport.MSAA_4X
	cont.add_child(vista)
	var mundo := Node3D.new()
	vista.add_child(mundo)
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	var cielo := Sky.new()                            # solo para los reflejos (escamas, piel mojada)
	var csm := ProceduralSkyMaterial.new()
	csm.sky_top_color = Color("#8a6fd4"); csm.sky_horizon_color = Color("#f0c8a0")
	csm.ground_bottom_color = Color("#1a0f2a"); csm.ground_horizon_color = Color("#8a7f99")
	cielo.sky_material = csm
	env.sky = cielo
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#d8cff0")
	env.ambient_light_energy = 0.6
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	mundo.add_child(we)
	var sol := DirectionalLight3D.new()
	sol.rotation_degrees = Vector3(-40, 25, 0)
	sol.light_energy = 1.2
	mundo.add_child(sol)
	var contra := OmniLight3D.new()                   # contraluz naranja del tema
	contra.position = Vector3(0, 2.0, -2.2)
	contra.light_color = Color("#ff8a1a")
	contra.light_energy = 2.5
	contra.omni_range = 5.0
	mundo.add_child(contra)
	var cam := Camera3D.new()
	cam.fov = 30.0
	var desde := Vector3(0, 1.7, 4.9)                 # (look_at no vale aqui: aun no esta en la escena)
	cam.transform = Transform3D(Basis.looking_at(Vector3(0, 0.85, 0) - desde), desde)
	mundo.add_child(cam)
	var aro := MeshInstance3D.new()                   # peana: aro de luz amarillo
	var tor := TorusMesh.new()
	tor.inner_radius = 1.12; tor.outer_radius = 1.2
	aro.mesh = tor
	var ma := StandardMaterial3D.new()
	ma.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ma.albedo_color = UI.AMARILLO
	aro.material_override = ma
	aro.scale = Vector3(1, 0.3, 1)
	mundo.add_child(aro)
	_giro = Node3D.new()
	_giro.rotation.y = 0.6
	mundo.add_child(_giro)
	var b = Luchador.new()
	b.gain_db = -16.0
	_giro.add_child(b)
	if not b.cargar(base_dir.path_join(glb)):
		push_error("No se pudo cargar " + glb)
		return cont
	var lu: Dictionary = DatosCombate.LUCHADORES[id]
	if lu.has("escala_combate"):                      # su TAMANO REAL: el de la arena (sin ajustes a mano)
		var ec: Array = lu.escala_combate
		b.escala = float(DatosCombate.OSCUROS[id].get("escala", ec[-1]) if d.oscuro else ec[int(d.ficha)])
		b.cuerpo.scale = Vector3.ONE * b.escala
	var bb_ = b
	b.ap.animation_finished.connect(func(n):          # tras su idle action vuelve al idle
		if String(n) != "idle" and is_instance_valid(bb_):
			bb_.reproducir("idle", 1.0, 0.3))
	var t := Timer.new()                              # de vez en cuando, su idle action
	t.wait_time = 5.0
	t.autostart = true
	t.timeout.connect(func():
		if is_instance_valid(bb_) and bb_.ap.has_animation("idle_action") and bb_.ap.current_animation == "idle":
			bb_.reproducir("idle_action", 1.0, 0.3))
	b.add_child(t)
	b.visible = false
	_encajar.call_deferred(b)                         # cuando ya esta en la escena (antes no hay transformadas globales)
	return cont


## MISMA ESCALA PARA TODOS, pensada para los Pup: cada uno con su TAMANO REAL (el de la arena) x K_FICHA, y el
## estandar es el LIGHTDROG PUP, que llena el aro (1,87 m de largo -> 2,6). Asi el Skylance Pup (1,16 m) y el
## Isopod Pup (1,13 m) salen en su proporcion. Solo lo que no cabe en la caja de 2,6 x 1,65 (Colt, Max) se encoge.
## Se mide con los HUESOS ya en su pose de idle (la caja de la malla con piel no lleva la escala del esqueleto)
const K_FICHA := 1.39
func _encajar(b: Node3D) -> void:
	if not is_instance_valid(b) or not b.is_inside_tree():
		return
	await get_tree().process_frame                    # un fotograma: el idle ya ha movido el esqueleto
	if not is_instance_valid(b) or not b.is_inside_tree():
		return
	var inv := b.global_transform.affine_inverse()
	var caja := AABB()
	var primera := true
	if b.skel and b.skel.get_bone_count() > 0:
		for i in b.skel.get_bone_count():
			var q: Vector3 = inv * (b.skel.global_transform * b.skel.get_bone_global_pose(i).origin)
			caja = AABB(q, Vector3.ZERO) if primera else caja.expand(q)
			primera = false
		caja = caja.grow(caja.size.length() * 0.08)   # los huesos van por dentro: algo de margen por la piel
		caja.position.y = maxf(caja.position.y, 0.0)  # pero las patas pisan el suelo
	else:
		for mi in b.model.find_children("*", "MeshInstance3D", true, false):
			var c: AABB = inv * (mi as MeshInstance3D).global_transform * (mi as MeshInstance3D).get_aabb()
			caja = c if primera else caja.merge(c)
			primera = false
	var k := minf(K_FICHA, minf(2.6 / maxf(maxf(caja.size.z, caja.size.x), 0.01), 1.65 / maxf(caja.size.y, 0.01)))
	b.scale = Vector3.ONE * k
	var cc := caja.get_center()
	b.position = Vector3(-cc.x * k, -caja.position.y * k, -cc.z * k)
	b.visible = true


## Abre esa criatura en el bestiario (3D, ataques, combatir)
func _ver() -> void:
	var d := _dato(sel.y, sel.x)
	if d.is_empty() or not d.tiene:
		return
	Engine.set_meta("ver_ficha", [int(d.linea), int(d.ficha), bool(d.oscuro)])   # la normal se ve en normal
	_ir("res://bestiario.tscn")


func _ir(escena: String) -> void:
	if _saliendo:
		return
	_saliendo = true
	var tw := create_tween()
	tw.tween_property(fundido, "color:a", 1.0, 0.35)
	tw.tween_callback(func(): get_tree().change_scene_to_file(escena))


# ------------------------------------------------------------------- bucle ----
func _process(delta: float) -> void:
	_t += delta
	if _giro and not _arrastrando:
		_giro.rotation.y += delta * 0.45
	for fila in celdas:
		for c in fila:
			if c.marco.visible:
				c.marco.queue_redraw()
	if not _capturas.is_empty() and _t >= _capturas[0]:
		var dir := base_dir.path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("cat_%04.1f.png" % _capturas[0]))
		_capturas.pop_front()
		if _capturas.is_empty():
			get_tree().quit()


func _unhandled_input(e: InputEvent) -> void:
	if not (e is InputEventKey and e.pressed and not e.echo):
		return
	match e.keycode:
		KEY_LEFT:
			if not ampliada: _mover(Vector2i(-1, 0))
		KEY_RIGHT:
			if not ampliada: _mover(Vector2i(1, 0))
		KEY_UP:
			if not ampliada: _mover(Vector2i(0, -1))
		KEY_DOWN:
			if not ampliada: _mover(Vector2i(0, 1))
		KEY_A:
			_pasar(-1)
		KEY_D:
			_pasar(1)
		KEY_SPACE:
			_ampliar()
		KEY_ENTER, KEY_KP_ENTER:
			_ver()
		KEY_Q:
			_ir("res://mapa.tscn")
		KEY_E:
			_ir("res://tienda.tscn")
		KEY_M:
			_ir("res://mapa.tscn")
		KEY_ESCAPE:
			if ampliada:
				_cerrar_ampliada()
			else:
				_ir("res://menu.tscn")
