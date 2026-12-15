extends Node3D
## BESTIARIO (la base): fichas de nuestras criaturas. La seleccionada se ve en 3D sobre un pedestal.
##   Lightdrog Pup (fase 1) · Lightdrog Colt (fase 2, bloqueado hasta evolucionar) · ??? (fase 3, Max)
## Desde aqui se va al combate: el boton Combatir lleva a la criatura de la pestaña abierta (Engine meta
## "luchador"). Al venir del mapa a pelear (meta "elegir_luchador" = escena de vuelta) el titulo pide elegir.

const Luchador := preload("res://scripts/luchador.gd")
const Glifo := preload("res://scripts/glifo.gd")
const DatosCombate := preload("res://scripts/datos_combate.gd")
const RunaOscura := preload("res://scripts/runa_oscura.gd")
const Colores := preload("res://scripts/colores.gd")
const PROGRESO := "user://progreso.json"
const ACCENT := Color("#5ad1a0")
const AZUL := Color("#4fb3ff")
const PANEL_BG := Color(0.06, 0.07, 0.1, 0.88)

const FICHAS := [
	{"id": "pup", "nombre": "Lightdrog Pup", "fase": "Fase 1", "glb": "criaturas/propias/perro_dragon1.glb",
	 "retrato": "retratos/lightdrog_pup.png", "retrato_escala": 0.72, "tipo": "Eléctrico",
	 "texto": "Un cachorro de dragón eléctrico, juguetón y algo asustadizo: a veces sus propias descargas le pillan por sorpresa. Lo que le falta de tamaño lo compensa con energía."},
	{"id": "colt", "nombre": "Lightdrog Colt", "fase": "Fase 2", "glb": "criaturas/propias/lightdrog_colt.glb",
	 "retrato": "retratos/lightdrog_colt.png", "tipo": "Eléctrico",
	 "texto": "La evolución del Lightdrog. Fiero, enorme y arrogante: invoca el rayo sobre sí mismo y se ríe de sus rivales. Un aura de electricidad le corona la cabeza."},
	{"id": "max", "nombre": "Lightdrog Max", "fase": "Fase 3", "glb": "criaturas/propias/lightdrog_max.glb",
	 "retrato": "retratos/lightdrog_max.png", "tipo": "Eléctrico",
	 "texto": "La forma definitiva del Lightdrog: una bestia colosal que domina el rayo por completo. Su cola acaba en una maza de pinchos cargada de electricidad y sus rugidos hacen temblar el suelo."},
]

const FICHAS_SKY := [
	{"id": "sky_pup", "nombre": "Skylance Pup", "fase": "Fase 1", "glb": "criaturas/propias/skylance_pup.glb",
	 "retrato": "retratos/skylance_pup.png", "retrato_escala": 0.8, "tipo": "Agua",
	 "texto": "Un pez volador joven, tímido y rapidísimo. Cuando se asusta salta del agua y planea sobre las olas dejando aros de luz. Como todavía es una cría, aún no tiene todo su color: el morro y la cara conservan manchas blancas que se le irán volviendo azules al crecer."},
	{"id": "sky_colt", "nombre": "Skylance Colt", "fase": "Fase 2", "glb": "criaturas/propias/skylance_colt.glb",
	 "retrato": "retratos/skylance_colt.png", "tipo": "Agua",
	 "texto": "Su evolución: aletas como velas y una cresta afilada. Corta las olas a tanta velocidad que los pescadores lo confunden con un relámpago azul."},
	{"id": "sky_max", "nombre": "Skylance Max", "fase": "Fase 3", "glb": "criaturas/propias/skylance_max.glb",
	 "retrato": "retratos/skylance_max.png", "tipo": "Agua",
	 "texto": "La forma definitiva del Skylance. Sus alas son tan grandes que puede planear durante kilómetros sin tocar el agua."},
]

const FICHAS_ISO := [
	{"id": "iso_pup", "nombre": "Isopod Pup", "fase": "Fase 1", "glb": "criaturas/propias/isopod_pup.glb",
	 "retrato": "retratos/isopod_pup.png", "retrato_escala": 0.8, "tipo": "Agua",
	 "texto": "Un isópodo marino que vive bajo las piedras de las pozas de marea. Si se asusta se enrosca en una bola acorazada y no hay quien lo abra; con paciencia, sale a curiosear con sus antenas."},
	{"id": "iso_colt", "nombre": "Isopod Colt", "fase": "Fase 2", "glb": "criaturas/propias/isopod_colt.glb",
	 "retrato": "retratos/isopod_colt.png", "retrato_escala": 0.8, "tipo": "Agua",
	 "texto": "Al crecer se alarga y le salen pinzas junto a la boca y diez patas largas de araña. Corre por las rocas como un cangrejo, escupe chorros de agua de mar y, si lo acorralan, se cierra en una bola de púas."},
	{"id": "iso_max", "nombre": "Isopod Max", "fase": "Fase 3", "glb": "criaturas/propias/isopod_max.glb",
	 "retrato": "retratos/isopod_max.png", "retrato_escala": 0.8, "tipo": "Agua",
	 "texto": "La forma definitiva: un gigante de las profundidades, largo como un ciempiés, con catorce patas y dos garras. Las manchas rosas de su coraza brillan en la oscuridad del fondo marino. Si se enrolla, es una rueda acorazada imparable."},
]

## Pestañas del bestiario: una por linea de criatura (id = clave de DatosCombate.LUCHADORES).
##   lugar: donde se caza (se le dice al jugador mientras no la tengas) · giro: el modelo, de 3/4 en el pedestal
const LINEAS := [
	{"id": "lightdrog", "tab": "⚡  Lightdrog", "fichas": FICHAS, "col": Color("#5ad1a0"), "lugar": "", "giro": 0.0},
	{"id": "skylance", "tab": "≈  Skylance", "fichas": FICHAS_SKY, "col": Color("#7ec8ff"), "lugar": "el Arrecife de Belice", "giro": 0.75},
	{"id": "isopod", "tab": "◉  Isopod", "fichas": FICHAS_ISO, "col": Color("#c9a6ff"), "lugar": "la costa de Bretaña", "giro": 0.6},
]

var base_dir := ""
var linea := 0                   # pestaña abierta (indice de LINEAS)
var tiene: Dictionary = {}       # id de linea -> ya la has cazado
var formas: Dictionary = {}      # id de linea -> su forma actual (1 Pup, 2 Colt, 3 Max)
var _eligiendo := ""             # se vino a elegir luchador (desde el mapa): a donde vuelve el combate
var columna: VBoxContainer
var familia_lbl: Label          # nombre de la familia abierta, entre las flechas ◀ ▶
var chispas := 0
var especiales: Array = []       # ataques especiales comprados en la tienda (sirven para todas)
var ficha_panel: PanelContainer
var ficha_caja: VBoxContainer
var cartas: Array = []
var sel := 0
var _sel_ini := -1               # ficha con la que se abre (la elegida en el catalogo, meta "ver_ficha")
var bicho = null
var soporte: Node3D
var _giro := 0.0                 # giro objetivo del pedestal (lo mueve el jugador arrastrando)
var _giro_ini := 0.0             # pruebas: --giro=grados (ver la criatura de lado)
var _arrastrando := false
var _movido := 0.0               # pixeles arrastrados (si casi no se mueve, es un clic sobre la criatura)
var nombre_lbl: Label
var fase_lbl: Label
var texto_lbl: Label
var combatir: Button
var oscuro_btn: Button          # en la ficha Max: usar la RUNA OSCURA (volverse oscuro para siempre); si ya es oscuro,
                                # alterna entre ver su forma oscura y la normal
var _vista_normal := false      # la ficha Max de un oscuro se esta viendo en su forma NORMAL (solo para verla: se combate con la oscura)
var runa_lbl: Label             # arriba, bajo las chispas: tienes una Runa Oscura
var _dialogo: Control = null    # confirmacion de la runa abierta
var _ceremonia := false         # la transformacion en marcha
var _prog: Dictionary = {}     # la partida guardada
var cam: Camera3D
var _capturas: Array = []
var _t := 0.0
var fundido: ColorRect
var _tocar_en := -1.0
# COLOR PROPIO (estilo resonante): un color por criatura (linea), para todas sus formas
var color_panel: PanelContainer
var _sl_tono: HSlider
var _sl_sat: HSlider
var _sl_luz: HSlider
var _muestras: Array = []      # [boton, tono] (tono -1 = Original)
var _retratos: Array = []      # [TextureRect, Image] de las fichas desbloqueadas (se tinen con el color)
var _guardar_t := -1.0         # cuenta atras para guardar el color (no escribir en cada paso del deslizador)


func _ready() -> void:
	base_dir = ProjectSettings.globalize_path("res://") if OS.has_feature("editor") \
		else OS.get_executable_path().get_base_dir() + "/"
	for k in LINEAS.size():                                # se abre en la pestaña de la ultima criatura con la que luchaste
		if LINEAS[k].id == String(Engine.get_meta("luchador", "")):
			linea = k
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--tocar="):
			_tocar_en = float(a.get_slice("=", 1))
		if a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
		if a.begins_with("--giro="):
			_giro_ini = deg_to_rad(float(a.get_slice("=", 1)))
		if a.begins_with("--runa="):                       # pruebas: abre la confirmacion de la runa y transforma
			var tr_ := float(a.get_slice("=", 1))
			get_tree().create_timer(tr_).timeout.connect(_pedir_runa)
			get_tree().create_timer(tr_ + 1.5).timeout.connect(_usar_runa)
		if a.begins_with("--linea="):                      # pruebas: abre la pestaña 0 Lightdrog / 1 Skylance / 2 Isopod
			linea = clampi(int(a.get_slice("=", 1)), 0, LINEAS.size() - 1)
		if a == "--ver_normal":                            # pruebas: el Max de un oscuro, en su forma normal
			_vista_normal = true
		if a.begins_with("--ficha="):                      # pruebas: abre esa forma (0 Pup / 1 Colt / 2 Max)
			_sel_ini = int(a.get_slice("=", 1))
	var d = {}
	if FileAccess.file_exists(PROGRESO):
		d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if d is Dictionary:
			chispas = int(d.get("chispas", 0))
			especiales = DatosCombate.especiales_de(d)
	if not d is Dictionary:
		d = {}
	if DatosCombate.revisar_runa(d):                       # ganaste el torneo antes de que hubiera runa
		var fw := FileAccess.open(PROGRESO, FileAccess.WRITE)
		if fw:
			fw.store_string(JSON.stringify(d))
	_prog = d
	for l in LINEAS:
		tiene[l.id] = DatosCombate.tiene(l.id, d)
		formas[l.id] = DatosCombate.fase_de(l.id, d)
	if Engine.has_meta("ver_ficha"):                   # viene del catalogo: abre esa criatura y esa forma
		var vf: Array = Engine.get_meta("ver_ficha")
		Engine.remove_meta("ver_ficha")
		linea = clampi(int(vf[0]), 0, LINEAS.size() - 1)
		_sel_ini = int(vf[1])
		_vista_normal = vf.size() > 2 and not bool(vf[2])   # del catalogo normal: su Max, en su forma normal
	if Engine.has_meta("volver_a"):
		Engine.remove_meta("volver_a")             # desde aqui, combate y tienda vuelven al bestiario
	if Engine.has_meta("elegir_luchador"):
		_eligiendo = String(Engine.get_meta("elegir_luchador"))
		Engine.remove_meta("elegir_luchador")
	elif Engine.has_meta("torneo"):
		Engine.remove_meta("torneo")                # sin venir del coliseo no hay torneo
	# musica propia de tus criaturas, en bucle (sigue por donde iba al volver)
	add_child(load("res://scripts/musica_menu.gd").crear("bestiario.mp3", -10.0))
	_escena()
	_ui()
	_elegir(_sel_ini if _sel_ini >= 0 and _desbloqueada(_sel_ini) else formas[_id()] - 1)


func _id() -> String:
	return LINEAS[linea].id


func _fichas() -> Array:
	return LINEAS[linea].fichas


## La ficha i de la pestaña abierta; la del Max, en su FORMA OSCURA si la has activado (salvo que estes viendo
## su forma normal: _vista_normal)
func _ficha(i: int) -> Dictionary:
	var f: Dictionary = _fichas()[i]
	if i == _fichas().size() - 1 and _oscura_a_la_vista():
		var o: Dictionary = DatosCombate.OSCUROS[_id()]
		f = f.duplicate()
		f.glb = o.glb
		f.nombre = o.nombre
		f.texto = o.texto
		f.tipo = o.tipo
		if FileAccess.file_exists(base_dir.path_join(o.retrato)):
			f.retrato = o.retrato
	return f


## El Max de la pestaña es oscuro y se esta viendo su forma oscura
func _oscura_a_la_vista() -> bool:
	return DatosCombate.es_oscuro(_id(), _prog) and not _vista_normal


func _desbloqueada(i: int) -> bool:
	return tiene[_id()] and i < formas[_id()]


# ------------------------------------------------------------------ escena 3D ----
func _escena() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#0d1220")
	# cielo SOLO para los reflejos (escamas metalicas, ojos humedos); el fondo sigue siendo liso
	var cielo_r := Sky.new()
	var csm := ProceduralSkyMaterial.new()
	csm.sky_top_color = Color("#6f8fc4"); csm.sky_horizon_color = Color("#d8c8b0")
	csm.ground_bottom_color = Color("#1a1f2a"); csm.ground_horizon_color = Color("#8a8f99")
	cielo_r.sky_material = csm
	env.sky = cielo_r
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#c8d4e8")
	env.ambient_light_energy = 0.6
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	env.glow_intensity = 0.4
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sol := DirectionalLight3D.new()
	sol.rotation_degrees = Vector3(-40, 30, 0)
	sol.light_energy = 1.2
	sol.shadow_enabled = true
	add_child(sol)
	var foco := SpotLight3D.new()
	foco.position = Vector3(0, 5, 1.5)
	foco.rotation_degrees = Vector3(-75, 0, 0)
	foco.light_energy = 3.0
	foco.spot_range = 9.0
	foco.spot_angle = 30.0
	foco.light_color = Color("#bfe8ff")
	add_child(foco)
	# pedestal con un circuito que late
	var ped := MeshInstance3D.new()
	var cy := CylinderMesh.new()
	cy.top_radius = 2.2; cy.bottom_radius = 2.35; cy.height = 0.25; cy.radial_segments = 64
	ped.mesh = cy
	ped.position.y = -0.125
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
void fragment() {
	vec3 w = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float r = length(w.xz);
	float aro = smoothstep(0.46, 0.49, abs(fract(r / 0.7) - 0.5));
	float pulso = 0.5 + 0.5 * sin(r * 4.0 - TIME * 2.0);
	vec3 c = vec3(0.35, 0.82, 0.63);
	ALBEDO = mix(vec3(0.08, 0.1, 0.14), c * 0.5, aro * 0.6);
	EMISSION = c * aro * (0.3 + 0.9 * pulso);
	ROUGHNESS = 0.6;
}
"""
	var m := ShaderMaterial.new(); m.shader = sh
	ped.material_override = m
	add_child(ped)
	soporte = Node3D.new()
	add_child(soporte)
	cam = Camera3D.new()
	cam.fov = 38
	add_child(cam)
	cam.current = true
	cam.position = Vector3(-1.9, 1.9, 6.2)
	cam.look_at(Vector3(-1.9, 0.6, 0))            # la criatura queda a la derecha, libre de las fichas
	if OS.get_cmdline_user_args().has("--cerca"):
		cam.position = Vector3(0.6, 1.2, 2.6); cam.look_at(Vector3(0, 0.55, 0))
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--cam="):                    # pruebas: --cam=x,y,z,mira_x,mira_y,mira_z
			var c := arg.get_slice("=", 1).split_floats(",")
			if c.size() == 6:
				cam.position = Vector3(c[0], c[1], c[2]); cam.look_at(Vector3(c[3], c[4], c[5]))


func _poner_criatura(i: int) -> void:
	if bicho:
		bicho.queue_free()
		bicho = null
	var f: Dictionary = _ficha(i)
	if f.glb == "":
		return                                   # el Max aun no existe: pedestal vacio con un "?"
	bicho = Luchador.new()
	soporte.add_child(bicho)
	bicho.gain_db = -12.0
	bicho.cargar(base_dir.path_join(f.glb))
	# empieza DE CARA a la camara (el modelo mira a +Z); el jugador luego lo gira arrastrando
	var a_cam := cam.global_position - soporte.global_position
	bicho.rotation.y = atan2(a_cam.x, a_cam.z)
	bicho.rotation.y += LINEAS[linea].giro          # de 3/4 (el pez de frente solo enseña las alas)
	_giro = _giro_ini
	soporte.rotation.y = 0.0
	bicho.ap.animation_finished.connect(func(n):
		if String(n) == "idle_action" and is_instance_valid(bicho):
			bicho.reproducir("idle", 1.0, 0.3))
	if not _desbloqueada(i):
		# silueta: todo negro, sin rayos ni aura
		for mi in bicho.model.find_children("*", "MeshInstance3D", true, false):
			var negro := StandardMaterial3D.new()
			negro.albedo_color = Color(0.02, 0.02, 0.04)
			negro.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			(mi as MeshInstance3D).material_override = negro
		bicho.rayos.process_mode = Node.PROCESS_MODE_DISABLED
		bicho.rayos.clear()
	else:
		bicho.colorear(_color())


# ------------------------------------------------------------------------- UI ----
func _estilo(col: Color, radio := 10, borde := Color(0, 0, 0, 0), ancho := 0) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = col
	sb.set_corner_radius_all(radio)
	sb.border_color = borde
	sb.set_border_width_all(ancho)
	sb.set_content_margin_all(12)
	return sb


func _ui() -> void:
	var capa := CanvasLayer.new()
	add_child(capa)
	var ui := Control.new()
	ui.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(ui)
	var th := Theme.new()
	th.default_font_size = 16
	th.set_color("font_color", "Label", Color(0.93, 0.95, 0.98))
	ui.theme = th

	var titulo := Label.new()
	titulo.text = ("ELIGE TU LUCHADOR PARA EL TORNEO" if Engine.has_meta("torneo") else "ELIGE TU LUCHADOR") 		if _eligiendo != "" else "BESTIARIO"
	titulo.add_theme_font_size_override("font_size", 40)
	titulo.add_theme_color_override("font_color", ACCENT)
	titulo.position = Vector2(36, 24)
	ui.add_child(titulo)
	if _eligiendo == "":                                # salir del visor de la familia al catalogo general
		var volver := Button.new()
		volver.text = "←  Volver al catálogo   Esc"
		volver.tooltip_text = "Todas tus criaturas de un vistazo"
		volver.position = Vector2(262, 32)
		volver.custom_minimum_size = Vector2(0, 40)
		volver.focus_mode = Control.FOCUS_NONE
		volver.add_theme_font_size_override("font_size", 16)
		volver.add_theme_color_override("font_color", Color(1, 1, 1, 0.8))
		for est in ["normal", "pressed"]:
			volver.add_theme_stylebox_override(est, _estilo(Color(0.07, 0.08, 0.12, 0.9), 10, Color(1, 1, 1, 0.14), 1))
		volver.add_theme_stylebox_override("hover", _estilo(Color(0.12, 0.15, 0.22, 0.95), 10, Color(ACCENT, 0.6), 1))
		volver.pressed.connect(_volver_catalogo)
		ui.add_child(volver)
	var ch := Label.new()
	ch.text = "✦ %d chispas" % chispas
	ch.add_theme_font_size_override("font_size", 22)
	ch.add_theme_color_override("font_color", Color("#ffe27a"))
	ch.anchor_left = 1; ch.anchor_right = 1
	ch.offset_left = -260; ch.offset_right = -36; ch.offset_top = 34
	ch.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	ui.add_child(ch)
	runa_lbl = Label.new()
	runa_lbl.add_theme_font_size_override("font_size", 17)
	runa_lbl.add_theme_color_override("font_color", Color("#b9a8ff"))
	runa_lbl.anchor_left = 1; runa_lbl.anchor_right = 1
	runa_lbl.offset_left = -260; runa_lbl.offset_right = -36; runa_lbl.offset_top = 66
	runa_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	ui.add_child(runa_lbl)
	_poner_runa_lbl()
	var pista := Label.new()
	pista.text = "Arrastra con el ratón (o ← →) para girar  ·  Clic sobre la criatura para verla en acción  ·  Q / E: otra familia"
	pista.add_theme_color_override("font_color", Color(1, 1, 1, 0.45))
	pista.add_theme_font_size_override("font_size", 15)
	pista.anchor_top = 1; pista.anchor_bottom = 1
	pista.offset_left = 36; pista.offset_top = -40
	ui.add_child(pista)
	# vuelta al menu de inicio (Continuar / Nueva partida)
	var menu := Button.new()
	menu.text = "☰  Menú"
	menu.tooltip_text = "Menú de inicio (Continuar / Nueva partida)"
	menu.anchor_left = 1; menu.anchor_right = 1
	menu.offset_left = -400; menu.offset_right = -280; menu.offset_top = 28; menu.offset_bottom = 66
	menu.pressed.connect(func(): get_tree().change_scene_to_file("res://menu.tscn"))
	ui.add_child(menu)
	var tienda := Button.new()
	tienda.text = "✦  Tienda"
	tienda.tooltip_text = "Gasta tus chispas en ataques especiales"
	tienda.anchor_left = 1; tienda.anchor_right = 1
	tienda.offset_left = -540; tienda.offset_right = -410; tienda.offset_top = 28; tienda.offset_bottom = 66
	tienda.add_theme_color_override("font_color", Color("#ffe27a"))
	tienda.pressed.connect(func(): get_tree().change_scene_to_file("res://tienda.tscn"))
	ui.add_child(tienda)
	var mapa := Button.new()
	mapa.text = "◉  Mapa"
	mapa.tooltip_text = "Mapa del mundo: historia y combates"
	mapa.anchor_left = 1; mapa.anchor_right = 1
	mapa.offset_left = -670; mapa.offset_right = -550; mapa.offset_top = 28; mapa.offset_bottom = 66
	mapa.add_theme_color_override("font_color", Color("#7fe8ff"))
	mapa.pressed.connect(func(): get_tree().change_scene_to_file("res://mapa.tscn"))
	ui.add_child(mapa)
	var catalogo := Button.new()
	catalogo.text = "▦  Catálogo"
	catalogo.tooltip_text = "Todas tus criaturas (y las formas oscuras) de un vistazo"
	catalogo.anchor_left = 1; catalogo.anchor_right = 1
	catalogo.offset_left = -820; catalogo.offset_right = -680; catalogo.offset_top = 28; catalogo.offset_bottom = 66
	catalogo.add_theme_color_override("font_color", Color("#ffe23a"))
	catalogo.pressed.connect(_volver_catalogo)
	ui.add_child(catalogo)

	# FICHA DE COMBATE (stats y ataques de la criatura seleccionada), en el hueco central
	ficha_panel = PanelContainer.new()
	ficha_panel.position = Vector2(450, 100)
	ficha_panel.custom_minimum_size = Vector2(440, 0)
	ficha_panel.add_theme_stylebox_override("panel", _estilo(PANEL_BG, 14, Color(1, 1, 1, 0.08), 1))
	ui.add_child(ficha_panel)
	ficha_caja = VBoxContainer.new()
	ficha_caja.add_theme_constant_override("separation", 8)
	ficha_panel.add_child(ficha_caja)

	# familia abierta: ◀ nombre ▶ (se pasa de una a otra hacia delante o hacia atras; teclas Q / E)
	var tabs := HBoxContainer.new()
	tabs.position = Vector2(36, 96)
	tabs.custom_minimum_size = Vector2(380, 40)
	tabs.add_theme_constant_override("separation", 8)
	ui.add_child(tabs)
	for paso in [-1, 1]:
		var fl := Button.new()
		fl.text = "◀" if paso < 0 else "▶"
		fl.custom_minimum_size = Vector2(44, 40)
		fl.focus_mode = Control.FOCUS_NONE
		fl.add_theme_font_size_override("font_size", 16)
		for est in ["normal", "pressed"]:
			fl.add_theme_stylebox_override(est, _estilo(Color(0.07, 0.08, 0.12, 0.9), 10, Color(1, 1, 1, 0.12), 1))
		fl.add_theme_stylebox_override("hover", _estilo(Color(0.12, 0.15, 0.22, 0.95), 10, Color(ACCENT, 0.6), 1))
		fl.pressed.connect(_pasar_linea.bind(paso))
		tabs.add_child(fl)
		if paso < 0:
			familia_lbl = Label.new()
			familia_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			familia_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			familia_lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
			familia_lbl.add_theme_font_size_override("font_size", 20)
			tabs.add_child(familia_lbl)
	columna = VBoxContainer.new()
	columna.position = Vector2(36, 148)
	columna.add_theme_constant_override("separation", 14)
	ui.add_child(columna)
	_cartas()

	# ficha seleccionada (abajo a la derecha)
	var info := PanelContainer.new()
	info.add_theme_stylebox_override("panel", _estilo(PANEL_BG, 14, Color(ACCENT, 0.4), 2))
	info.anchor_left = 1; info.anchor_right = 1; info.anchor_top = 1; info.anchor_bottom = 1
	info.offset_left = -560; info.offset_right = -36; info.offset_top = -250; info.offset_bottom = -36
	info.grow_vertical = Control.GROW_DIRECTION_BEGIN     # si crece (boton de forma oscura), crece hacia arriba
	ui.add_child(info)
	var iv := VBoxContainer.new()
	iv.add_theme_constant_override("separation", 8)
	info.add_child(iv)
	nombre_lbl = Label.new(); nombre_lbl.add_theme_font_size_override("font_size", 28); iv.add_child(nombre_lbl)
	fase_lbl = Label.new(); fase_lbl.add_theme_color_override("font_color", ACCENT); iv.add_child(fase_lbl)
	texto_lbl = Label.new(); texto_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD; texto_lbl.custom_minimum_size.x = 490
	texto_lbl.add_theme_color_override("font_color", Color(1, 1, 1, 0.8)); iv.add_child(texto_lbl)
	var botones := HBoxContainer.new()
	botones.add_theme_constant_override("separation", 10)
	iv.add_child(botones)
	combatir = Button.new()
	combatir.text = "⚔  Combatir"
	combatir.custom_minimum_size = Vector2(220, 48)
	combatir.add_theme_font_size_override("font_size", 20)
	combatir.add_theme_stylebox_override("normal", _estilo(Color(ACCENT, 0.25), 10, ACCENT, 2))
	combatir.add_theme_stylebox_override("hover", _estilo(Color(ACCENT, 0.45), 10, ACCENT, 2))
	combatir.pressed.connect(_ir_combate)
	botones.add_child(combatir)
	oscuro_btn = Button.new()
	oscuro_btn.custom_minimum_size = Vector2(190, 48)
	oscuro_btn.add_theme_font_size_override("font_size", 17)
	var violeta := Color("#8f7bff")
	oscuro_btn.add_theme_stylebox_override("normal", _estilo(Color(0.1, 0.06, 0.2, 0.9), 10, violeta, 2))
	oscuro_btn.add_theme_stylebox_override("hover", _estilo(Color(0.2, 0.12, 0.4, 0.95), 10, violeta, 2))
	oscuro_btn.add_theme_color_override("font_color", Color("#cfc4ff"))
	oscuro_btn.add_theme_stylebox_override("disabled", _estilo(Color(0.07, 0.06, 0.1, 0.8), 10, Color(1, 1, 1, 0.12), 1))
	oscuro_btn.add_theme_color_override("font_disabled_color", Color(1, 1, 1, 0.45))
	oscuro_btn.pressed.connect(_boton_oscuro)
	oscuro_btn.visible = false
	iv.add_child(oscuro_btn)                     # su propia fila, encima de Combatir
	iv.move_child(oscuro_btn, botones.get_index())
	var lab := Button.new()
	lab.text = "Laboratorio"
	lab.custom_minimum_size = Vector2(150, 48)
	lab.pressed.connect(func(): get_tree().change_scene_to_file("res://main.tscn"))
	botones.add_child(lab)

	_ui_color(ui)

	fundido = ColorRect.new()
	fundido.set_anchors_preset(Control.PRESET_FULL_RECT)
	fundido.color = Color(0, 0, 0, 1)
	fundido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui.add_child(fundido)
	create_tween().tween_property(fundido, "color:a", 0.0, 0.8)


## Las fichas de la linea elegida (se rehacen al cambiar de pestaña)
func _cartas() -> void:
	for c in columna.get_children():
		columna.remove_child(c)
		c.queue_free()
	cartas.clear()
	_retratos.clear()
	familia_lbl.text = "%s   %d / %d" % [LINEAS[linea].tab, linea + 1, LINEAS.size()]
	familia_lbl.add_theme_color_override("font_color", LINEAS[linea].col)
	for i in _fichas().size():
		var f: Dictionary = _ficha(i)
		var b := Button.new()
		b.custom_minimum_size = Vector2(380, 150)
		b.focus_mode = Control.FOCUS_NONE
		b.pressed.connect(func(): _elegir(i))
		columna.add_child(b)
		var h := HBoxContainer.new()
		h.set_anchors_preset(Control.PRESET_FULL_RECT)
		h.offset_left = 12; h.offset_top = 10; h.offset_right = -12; h.offset_bottom = -10
		h.add_theme_constant_override("separation", 14)
		h.mouse_filter = Control.MOUSE_FILTER_IGNORE
		b.add_child(h)
		var marco := PanelContainer.new()
		marco.custom_minimum_size = Vector2(130, 130)
		marco.add_theme_stylebox_override("panel", _estilo(Color(0.05, 0.07, 0.11), 10, Color(1, 1, 1, 0.1), 1))   # retratos recortados: fondo oscuro
		marco.mouse_filter = Control.MOUSE_FILTER_IGNORE
		h.add_child(marco)
		var desbloq := _desbloqueada(i)
		if f.retrato != "":
			var tr := TextureRect.new()
			var img := Image.load_from_file(base_dir.path_join(f.retrato))
			img.generate_mipmaps()                       # al reducir a ficha, sin dientes de sierra
			tr.texture = ImageTexture.create_from_image(img)
			tr.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
			tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
			# tamano del retrato dentro del marco (el Pup, mas pequeno: es el cachorro)
			var m_ := 65.0 * (1.0 - float(f.get("retrato_escala", 1.0)))
			var hueco := MarginContainer.new()
			hueco.mouse_filter = Control.MOUSE_FILTER_IGNORE
			for lado in ["left", "right", "top", "bottom"]:
				hueco.add_theme_constant_override("margin_" + lado, int(m_))
			marco.add_child(hueco)
			if not desbloq:
				tr.modulate = Color(0, 0, 0, 1)          # silueta negra
			else:
				tr.material = Colores.material_retrato(img, _color())     # con su color propio
				_retratos.append([tr, img])
			hueco.add_child(tr)
		if f.retrato == "" or not desbloq:
			var q := Label.new()
			q.text = "?"
			q.add_theme_font_size_override("font_size", 84)
			q.add_theme_color_override("font_color", AZUL if f.retrato == "" else Color(1, 1, 1, 0.9))
			q.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
			q.add_theme_constant_override("outline_size", 8)
			q.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			q.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
			q.mouse_filter = Control.MOUSE_FILTER_IGNORE
			marco.add_child(q)
			if f.retrato == "":
				marco.add_theme_stylebox_override("panel", _estilo(Color(0.08, 0.1, 0.16), 10, AZUL, 2))
		var v := VBoxContainer.new()
		v.alignment = BoxContainer.ALIGNMENT_CENTER
		v.mouse_filter = Control.MOUSE_FILTER_IGNORE
		h.add_child(v)
		var n := Label.new()
		n.text = f.nombre if desbloq else "???"
		n.add_theme_font_size_override("font_size", 22)
		v.add_child(n)
		var fa := Label.new()
		fa.text = f.fase + ("" if desbloq else "  ·  Bloqueado")
		fa.add_theme_color_override("font_color", Color(1, 1, 1, 0.55))
		v.add_child(fa)
		cartas.append(b)


## Al catalogo general, con la casilla de la criatura que estabas viendo seleccionada (la oscura, en su pagina)
func _volver_catalogo() -> void:
	var max_ := _fichas().size() - 1
	Engine.set_meta("cat_sel", [linea, sel, sel == max_ and _oscura_a_la_vista()])
	get_tree().change_scene_to_file("res://catalogo.tscn")


## Flechas ◀ ▶ (o Q / E): la familia anterior o la siguiente, dando la vuelta
func _pasar_linea(paso: int) -> void:
	_cambiar_linea((linea + paso + LINEAS.size()) % LINEAS.size())


func _cambiar_linea(k: int) -> void:
	if k == linea:
		return
	linea = k
	_vista_normal = false                               # cada pestaña empieza enseñando la forma que tiene
	_cartas()
	_elegir(formas[_id()] - 1)


func _elegir(i: int) -> void:
	sel = i
	var f: Dictionary = _ficha(i)
	var desbloq := _desbloqueada(i)
	for k in cartas.size():
		var b: Button = cartas[k]
		var on := k == i
		var sb := _estilo(Color(0.1, 0.14, 0.2, 0.95) if on else Color(0.07, 0.08, 0.12, 0.9), 14,
			ACCENT if on else Color(1, 1, 1, 0.08), 3 if on else 1)
		for est in ["normal", "hover", "pressed"]:
			b.add_theme_stylebox_override(est, sb)
	nombre_lbl.text = f.nombre if desbloq else "???"
	fase_lbl.text = "%s  ·  Tipo %s" % [f.fase, f.tipo if desbloq else "???"]
	var datos: Dictionary = DatosCombate.LUCHADORES[_id()]
	var lugar: String = LINEAS[linea].lugar
	texto_lbl.text = f.texto
	if not desbloq and f.glb != "":
		texto_lbl.text = "Búscalo en %s (mapa del mundo)." % lugar if i == 0 and lugar != "" \
			else "Todavía no lo has visto. Quizá algún día tu %s..." % datos.nombre[0]
	# se combate con la forma actual de la criatura de la pestaña (cuando ya la tengas; el Lightdrog, si
	# aun no lo tienes, te lleva a cazarlo)
	combatir.visible = tiene[_id()] or _id() == "lightdrog"
	combatir.text = "⚔  Combatir con %s" % (DatosCombate.nombre_de(_id(), _prog) if DatosCombate.es_oscuro(_id(), _prog)
		else datos.forma[formas[_id()] - 1])
	# en la ficha de tu Max (aun no oscuro): usar la runa, o la pista de donde se consigue
	var runa := DatosCombate.tiene_runa(_prog)
	oscuro_btn.visible = DatosCombate.puede_oscuro(_id(), _prog) and i == formas[_id()] - 1
	if DatosCombate.es_oscuro(_id(), _prog):            # ya es oscuro: ver su otra forma
		oscuro_btn.disabled = false
		oscuro_btn.text = "🌑  Ver su forma oscura" if _vista_normal else "☀  Ver su forma normal"
	else:
		oscuro_btn.disabled = not runa
		oscuro_btn.text = "🌑  Usar la Runa Oscura" if runa else "🔒  Runa Oscura: gana el torneo del Coliseo de Roma"
	if not tiene[_id()]:
		combatir.text = "◎  Cazar un Lightdrog"
	_poner_criatura(i)
	_ficha_combate(desbloq and f.glb != "")
	color_panel.visible = desbloq and f.glb != ""
	_sync_color()


## Boton de la ficha Max: usar la runa o, si ya es oscuro, alternar entre su forma oscura y la normal
func _boton_oscuro() -> void:
	if _ceremonia or _dialogo:
		return
	if not DatosCombate.es_oscuro(_id(), _prog):
		_pedir_runa()
		return
	_vista_normal = not _vista_normal
	_cartas()
	_elegir(sel)


## Usar la RUNA OSCURA: primero se pide confirmacion (es para siempre)
func _pedir_runa() -> void:
	if _dialogo or not DatosCombate.puede_oscuro(_id(), _prog) or not DatosCombate.tiene_runa(_prog) \
			or DatosCombate.es_oscuro(_id(), _prog):
		return
	var ui_ := fundido.get_parent()
	_dialogo = Control.new()
	_dialogo.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_.add_child(_dialogo)
	var velo := ColorRect.new()
	velo.set_anchors_preset(Control.PRESET_FULL_RECT)
	velo.color = Color(0.02, 0.01, 0.06, 0.75)
	_dialogo.add_child(velo)
	var panel := PanelContainer.new()
	var sb := _estilo(Color(0.05, 0.04, 0.1, 0.96), 16, Color("#8f7bff"), 2)
	sb.content_margin_left = 30; sb.content_margin_right = 30; sb.content_margin_top = 8; sb.content_margin_bottom = 22
	panel.add_theme_stylebox_override("panel", sb)
	panel.anchor_left = 0.5; panel.anchor_right = 0.5; panel.anchor_top = 0.5; panel.anchor_bottom = 0.5
	panel.offset_left = -250; panel.offset_right = 250; panel.offset_top = -230; panel.offset_bottom = 230
	_dialogo.add_child(panel)
	var v := VBoxContainer.new()
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", 8)
	panel.add_child(v)
	var vista: Control = RunaOscura.vista(Vector2(200, 200))
	vista.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	v.add_child(vista)
	var t := _lbl("RUNA OSCURA", 28, Color("#b9a8ff"))
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(t)
	var o: Dictionary = DatosCombate.OSCUROS[_id()]
	var d := _lbl("Tu %s %s y se convertirá en %s.\nEs PARA SIEMPRE: no podrá volver a la luz. La runa se consume." % [
		DatosCombate.LUCHADORES[_id()].forma[-1], o.get("efecto", "se llenará de oscuridad"), o.nombre], 16, Color(1, 1, 1, 0.85))
	d.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	d.custom_minimum_size.x = 430
	v.add_child(d)
	var h := HBoxContainer.new()
	h.alignment = BoxContainer.ALIGNMENT_CENTER
	h.add_theme_constant_override("separation", 14)
	v.add_child(h)
	var si := Button.new()
	si.text = "🌑  Transformar"
	si.custom_minimum_size = Vector2(190, 46)
	si.add_theme_font_size_override("font_size", 18)
	si.add_theme_stylebox_override("normal", _estilo(Color(0.2, 0.12, 0.4, 0.95), 10, Color("#8f7bff"), 2))
	si.add_theme_stylebox_override("hover", _estilo(Color(0.3, 0.18, 0.55, 1.0), 10, Color("#b9a8ff"), 2))
	si.pressed.connect(_usar_runa)
	h.add_child(si)
	var no := Button.new()
	no.text = "Cancelar"
	no.custom_minimum_size = Vector2(150, 46)
	no.pressed.connect(_cerrar_dialogo)
	h.add_child(no)
	_dialogo.modulate.a = 0.0
	create_tween().tween_property(_dialogo, "modulate:a", 1.0, 0.25)


func _cerrar_dialogo() -> void:
	if _dialogo:
		_dialogo.queue_free()
		_dialogo = null


## La transformacion: se gasta la runa y se guarda; la runa baja girando sobre la criatura, se enciende
## y entra en su pecho; destello azul y aparece el Oscuro rugiendo
func _usar_runa() -> void:
	_cerrar_dialogo()
	if not DatosCombate.puede_oscuro(_id(), _prog) or not DatosCombate.tiene_runa(_prog):
		return
	var d = {}
	if FileAccess.file_exists(PROGRESO):                       # se relee: no pisar nada guardado por otra escena
		d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
	if not d is Dictionary:
		d = _prog.duplicate()
	d[DatosCombate.OSCUROS[_id()].clave] = true
	d[DatosCombate.RUNA] = maxi(int(d.get(DatosCombate.RUNA, 0)) - 1, 0)
	var fw := FileAccess.open(PROGRESO, FileAccess.WRITE)
	if fw:
		fw.store_string(JSON.stringify(d))
	fw = null
	_prog = d
	oscuro_btn.visible = false
	_poner_runa_lbl()
	_ceremonia = true
	_vista_normal = false
	var caja := _caja_criatura() if bicho else AABB(Vector3(-0.5, 0, -0.5), Vector3(1, 1.5, 1))
	var runa = RunaOscura.new()
	add_child(runa)
	# delante de la cabeza (hacia la camara) y de un tamano a juego con la criatura
	var h := caja.size.y
	var centro := caja.get_center()
	var a_cam := cam.global_position - centro
	a_cam.y = 0.0
	a_cam = a_cam.normalized() * caja.size.z * 0.35
	var flota := centro + a_cam + Vector3(0, h * 0.55, 0)
	var tam := h * 0.42
	runa.position = flota + Vector3(0, h * 0.35, 0)
	runa.scale = Vector3.ONE * tam * 0.1
	var tw := create_tween()
	tw.tween_property(runa, "position", flota, 1.0).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	tw.parallel().tween_property(runa, "scale", Vector3.ONE * tam, 1.0).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_property(runa, "brillo", 3.0, 1.0)                 # se enciende
	tw.tween_property(runa, "position", centro + a_cam * 0.5, 0.35).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.parallel().tween_property(runa, "scale", Vector3.ONE * tam * 0.3, 0.35)
	var flash := ColorRect.new()
	flash.set_anchors_preset(Control.PRESET_FULL_RECT)
	flash.color = Color(0.3, 0.45, 1.0, 0.0)
	flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	fundido.get_parent().add_child(flash)
	tw.tween_property(flash, "color:a", 0.95, 0.15)
	tw.tween_callback(func():
		runa.queue_free()
		_cartas()
		_elegir(sel)
		if bicho and bicho.ap and bicho.ap.has_animation("idle_action"):
			bicho.reproducir("idle_action"))     # sale rugiendo
	tw.tween_property(flash, "color:a", 0.0, 1.2)
	tw.tween_callback(func():
		flash.queue_free()
		_ceremonia = false)


func _poner_runa_lbl() -> void:
	var n := int(_prog.get(DatosCombate.RUNA, 0))
	runa_lbl.visible = n > 0
	runa_lbl.text = "🌑 Runa Oscura" + (" ×%d" % n if n > 1 else "")


func _ir_combate() -> void:
	if not combatir.visible:
		return                                     # pestaña de una criatura que aun no has cazado
	Engine.set_meta("luchador", _id())
	if _eligiendo != "":
		Engine.set_meta("volver_a", _eligiendo)    # el combate vuelve a donde se eligio (el mapa)
	var tw := create_tween()
	tw.tween_property(fundido, "color:a", 1.0, 0.8)
	# sin Lightdrog todavia: primero hay que cazarlo
	var escena := "res://combate.tscn" if tiene[_id()] else "res://caza.tscn"
	tw.tween_callback(func(): get_tree().change_scene_to_file(escena))


func _process(delta: float) -> void:
	_t += delta
	# el pedestal NO gira solo: sigue (suave) el giro que le da el jugador
	if Input.is_key_pressed(KEY_LEFT) or Input.is_key_pressed(KEY_A):
		_giro -= delta * 2.2
	if Input.is_key_pressed(KEY_RIGHT) or Input.is_key_pressed(KEY_D):
		_giro += delta * 2.2
	soporte.rotation.y = lerp_angle(soporte.rotation.y, _giro, clampf(delta * 12.0, 0.0, 1.0))
	if _guardar_t > 0.0:
		_guardar_t -= delta
		if _guardar_t <= 0.0:
			_guardar_color()
	if _tocar_en > 0.0 and _t >= _tocar_en:
		_tocar_en = -1.0
		var c := _caja_criatura().get_center()
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = true; ev.position = cam.unproject_position(c)
		_unhandled_input(ev)
		var ev2 := ev.duplicate() as InputEventMouseButton
		ev2.pressed = false
		_unhandled_input(ev2)
	if not _capturas.is_empty() and _t >= _capturas[0]:
		var dir := base_dir.path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("best_%05.1f.png" % _capturas[0]))
		_capturas.pop_front()
		if OS.get_cmdline_user_args().has("--recorrer") and _capturas.size() > 0:
			_elegir((sel + 1) % _fichas().size())


# ------------------------------------------------------------------- COLOR ----
func _color() -> Dictionary:
	return DatosCombate.color_de(_id(), _prog)


## Panel del COLOR PROPIO (arriba a la derecha): Original, muestras rapidas y tono / intensidad / brillo
func _ui_color(ui: Control) -> void:
	color_panel = PanelContainer.new()
	color_panel.add_theme_stylebox_override("panel", _estilo(PANEL_BG, 14, Color(1, 1, 1, 0.08), 1))
	color_panel.anchor_left = 1; color_panel.anchor_right = 1
	color_panel.offset_left = -330; color_panel.offset_right = -36; color_panel.offset_top = 100
	ui.add_child(color_panel)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	color_panel.add_child(v)
	var cab := HBoxContainer.new()
	v.add_child(cab)
	var t := _lbl("🎨  Color", 19, Color.WHITE)
	t.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	cab.add_child(t)
	var orig := Button.new()
	orig.text = "Original"
	orig.focus_mode = Control.FOCUS_NONE
	orig.pressed.connect(func(): _cambiar_color({}))
	cab.add_child(orig)
	_muestras = [[orig, -1.0]]
	var rejilla := HBoxContainer.new()
	rejilla.add_theme_constant_override("separation", 5)
	v.add_child(rejilla)
	for m in Colores.MUESTRAS:
		var b := Button.new()
		b.custom_minimum_size = Vector2(26, 26)
		b.focus_mode = Control.FOCUS_NONE
		b.tooltip_text = m[0]
		var c := Color.from_hsv(m[1], 0.75, 0.95)
		b.add_theme_stylebox_override("normal", _estilo(c, 13))
		b.add_theme_stylebox_override("hover", _estilo(c.lightened(0.25), 13, Color.WHITE, 2))
		b.add_theme_stylebox_override("pressed", _estilo(c, 13, Color.WHITE, 2))
		b.pressed.connect(func():
			_sl_tono.set_value_no_signal(m[1])
			_desde_deslizadores())
		rejilla.add_child(b)
		_muestras.append([b, m[1]])
	_sl_tono = _deslizador(v, "Tono", 0.0, 1.0, 0.5)
	var arcoiris := Gradient.new()                     # la barra del tono pinta el arcoiris
	arcoiris.offsets = PackedFloat32Array([0.0, 1.0 / 6.0, 2.0 / 6.0, 0.5, 4.0 / 6.0, 5.0 / 6.0, 1.0])
	arcoiris.colors = PackedColorArray([Color.RED, Color.YELLOW, Color.GREEN, Color.CYAN, Color.BLUE, Color.MAGENTA, Color.RED])
	var gt := GradientTexture2D.new()
	gt.gradient = arcoiris
	gt.width = 256; gt.height = 8
	var barra := StyleBoxTexture.new()
	barra.texture = gt
	barra.content_margin_top = 4; barra.content_margin_bottom = 4
	_sl_tono.add_theme_stylebox_override("slider", barra)
	_sl_sat = _deslizador(v, "Intensidad", 0.3, 1.6, 1.0)
	_sl_luz = _deslizador(v, "Brillo", 0.6, 1.35, 1.0)


func _deslizador(padre: Control, nombre: String, a: float, b: float, val: float) -> HSlider:
	var h := HBoxContainer.new()
	padre.add_child(h)
	var l := _lbl(nombre, 15, Color(1, 1, 1, 0.7))
	l.custom_minimum_size.x = 84
	h.add_child(l)
	var s := HSlider.new()
	s.min_value = a; s.max_value = b; s.step = 0.005; s.value = val
	s.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	s.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	s.focus_mode = Control.FOCUS_NONE
	s.value_changed.connect(func(_x): _desde_deslizadores())
	h.add_child(s)
	return s


func _desde_deslizadores() -> void:
	_cambiar_color({"tono": snappedf(_sl_tono.value, 0.001), "sat": snappedf(_sl_sat.value, 0.001),
		"luz": snappedf(_sl_luz.value, 0.001)})


## Pone los deslizadores con el color guardado de esta criatura (Original: su propio tono, sin cambios)
func _sync_color() -> void:
	var a := _color()
	var tono := float(a.get("tono", -1.0))
	if a.is_empty():
		tono = 0.5
		for r in _retratos:                            # el tono principal de la criatura, sacado de su retrato
			var d := Colores.dominante_img(r[1])
			if d >= 0.0:
				tono = d
				break
	_sl_tono.set_value_no_signal(tono)
	_sl_sat.set_value_no_signal(float(a.get("sat", 1.0)))
	_sl_luz.set_value_no_signal(float(a.get("luz", 1.0)))
	for m in _muestras:                                # la muestra elegida, marcada
		var on: bool = a.is_empty() if m[1] < 0.0 else (not a.is_empty() and absf(tono - m[1]) < 0.003)
		m[0].modulate = Color.WHITE if on or a.is_empty() else Color(1, 1, 1, 0.75)
		if m[1] < 0.0:
			m[0].add_theme_color_override("font_color", ACCENT if on else Color(1, 1, 1, 0.8))


func _cambiar_color(ajuste: Dictionary) -> void:
	var c = _prog.get("colores", {})
	if not c is Dictionary:
		c = {}
	if ajuste.is_empty():
		c.erase(_id())
	else:
		c[_id()] = ajuste
	_prog["colores"] = c
	if bicho and is_instance_valid(bicho) and _desbloqueada(sel):
		bicho.colorear(ajuste)
	for r in _retratos:
		r[0].material = Colores.material_retrato(r[1], ajuste)
	if ajuste.is_empty():
		_sync_color()
	else:
		for m in _muestras:
			m[0].modulate = Color.WHITE if m[1] >= 0.0 and absf(float(ajuste.tono) - m[1]) < 0.003 else Color(1, 1, 1, 0.75)
			if m[1] < 0.0:
				m[0].add_theme_color_override("font_color", Color(1, 1, 1, 0.8))
	_guardar_t = 0.3


## Se relee el progreso y solo se cambian los colores: no pisar nada guardado por otra escena
func _guardar_color() -> void:
	_guardar_t = -1.0
	var d = {}
	if FileAccess.file_exists(PROGRESO):
		d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
	if not d is Dictionary:
		d = _prog.duplicate()
	d["colores"] = _prog.get("colores", {})
	var fw := FileAccess.open(PROGRESO, FileAccess.WRITE)
	if fw:
		fw.store_string(JSON.stringify(d))


func _exit_tree() -> void:
	if _guardar_t > 0.0:
		_guardar_color()


## Clic sobre la criatura del pedestal: hace su idle action (solo si esta desbloqueada)
func _caja_criatura() -> AABB:
	var caja := AABB()
	var primera := true
	for mi in bicho.model.find_children("*", "MeshInstance3D", true, false):
		var b: AABB = (mi as MeshInstance3D).global_transform * (mi as MeshInstance3D).get_aabb()
		caja = b if primera else caja.merge(b)
		primera = false
	return caja


func _tocar_criatura() -> void:
	if bicho == null or not _desbloqueada(sel) or not bicho.ap.has_animation("idle_action"):
		return
	if bicho.ap.current_animation == "idle_action":
		return                                         # ya la esta haciendo
	bicho.reproducir("idle_action", 1.0, 0.2)


func _unhandled_input(event: InputEvent) -> void:
	if _dialogo or _ceremonia:
		return
	# ARRASTRAR (izquierdo o derecho) = girar el pedestal; un clic sin arrastrar sobre la criatura = idle action
	var mm := event as InputEventMouseMotion
	if mm and _arrastrando:
		_giro += mm.relative.x * 0.01
		_movido += absf(mm.relative.x) + absf(mm.relative.y)
		return
	var mb := event as InputEventMouseButton
	if mb == null or not (mb.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]):
		return
	if mb.pressed:
		_arrastrando = true
		_movido = 0.0
		return
	_arrastrando = false
	if mb.button_index != MOUSE_BUTTON_LEFT or _movido > 6.0 or bicho == null:
		return
	var o := cam.project_ray_origin(mb.position)
	var d := cam.project_ray_normal(mb.position)
	if _caja_criatura().grow(0.1).intersects_ray(o, d) != null:
		_tocar_criatura()
		get_viewport().set_input_as_handled()


func _unhandled_key_input(event: InputEvent) -> void:
	if _dialogo or _ceremonia:
		var esc := event as InputEventKey
		if esc and esc.pressed and esc.keycode == KEY_ESCAPE:
			_cerrar_dialogo()
		return
	var k := event as InputEventKey
	if k and k.pressed and not k.echo:
		if k.keycode == KEY_UP:
			_elegir((sel + _fichas().size() - 1) % _fichas().size())
		elif k.keycode == KEY_DOWN:
			_elegir((sel + 1) % _fichas().size())
		elif k.keycode == KEY_Q:
			_pasar_linea(-1)
		elif k.keycode == KEY_E:
			_pasar_linea(1)
		elif k.keycode == KEY_ENTER:
			_ir_combate()
		elif k.keycode == KEY_ESCAPE and _eligiendo == "":
			_volver_catalogo()


# --------------------------------------------------------- ficha de combate ----
func _lbl(t: String, tam: int, col: Color) -> Label:
	var l := Label.new()
	l.text = t
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", col)
	return l


## Stats y ataques: lo mismo que usa el duelo (y los especiales comprados en la tienda)
func _ficha_combate(visible_: bool) -> void:
	for c in ficha_caja.get_children():
		c.queue_free()
	ficha_caja.add_child(_lbl("FICHA DE COMBATE", 18, ACCENT))
	if not visible_:
		ficha_caja.add_child(_lbl("???  Captura o evoluciona a esta criatura para ver sus ataques.", 15, Color(1, 1, 1, 0.5)))
		return
	var stats := GridContainer.new()
	stats.columns = 2
	stats.add_theme_constant_override("h_separation", 26)
	stats.add_theme_constant_override("v_separation", 4)
	var oscura: bool = sel == _fichas().size() - 1 and _oscura_a_la_vista()
	var st: Dictionary = DatosCombate.stats_de(sel + 1, oscura)      # la ficha oscura, con su bonus
	var filas := [
		["♥  Vida", "%d" % int(st.vida), Color("#ff7a8a")],
		["⚡  Energía", "%d máx.  ·  recarga %.1f/s" % [int(st.energia), float(st.regen)], Color("#7fe8ff")],
		["✊  Fuerza", "daño ×%.1f" % float(st.fuerza), Color("#ffd24d")],
		["◎  Esquiva perfecta", "cuesta %d  ·  ventana %.2f s" % [int(DatosCombate.COSTE_ESQUIVA), DatosCombate.VENTANA_PERFECTA], Color("#b58cff")],
	]
	for fila in filas:
		stats.add_child(_lbl(fila[0], 15, fila[2]))
		stats.add_child(_lbl(fila[1], 15, Color(1, 1, 1, 0.85)))
	ficha_caja.add_child(stats)
	var sep := HSeparator.new()
	ficha_caja.add_child(sep)
	ficha_caja.add_child(_lbl("ATAQUES", 16, ACCENT))
	for atk in DatosCombate.ataques_de(_id(), sel + 1):
		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 12)
		var g = Glifo.new()
		g.tipo = atk.get("glifo", atk.tipo)
		g.pips = atk.pips
		g.tecla = OS.get_keycode_string(atk.tecla)
		g.custom_minimum_size = Vector2(54, 54)
		h.add_child(g)
		var v := VBoxContainer.new()
		v.add_theme_constant_override("separation", 0)
		v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		v.add_child(_lbl(atk.nombre, 17, Color.WHITE))
		var d := _lbl(atk.desc, 12, Color(1, 1, 1, 0.55))
		d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		d.custom_minimum_size.x = 230
		v.add_child(d)
		h.add_child(v)
		var num := VBoxContainer.new()
		num.add_theme_constant_override("separation", 0)
		var dl := _lbl("%d daño" % roundi(float(atk.dano) * float(st.fuerza)), 17, Color("#ffd24d"))
		dl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		num.add_child(dl)
		var cl := _lbl("%s s · %d energía" % [String.num(DatosCombate.golpe_en(atk), 1).replace(".", ","), int(DatosCombate.coste(atk))], 14, Color("#7fe8ff"))
		cl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		num.add_child(cl)
		h.add_child(num)
		ficha_caja.add_child(h)
	for id in especiales:                         # los especiales de la tienda: una linea compacta
		var e := DatosCombate.especial(id)
		var col: Color = e.color
		ficha_caja.add_child(_lbl("%s  ESPECIAL · %s  [%s]   %d-%d daño · uno por duelo" % [e.icono, e.nombre,
			OS.get_keycode_string(e.tecla), int(e.dano_min), int(e.dano_max)], 14, col))
