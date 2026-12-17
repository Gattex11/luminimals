extends Node3D
## CAZA del primer Lightdrog (tras la intro de la doctora Sole), vista en primera persona por el VISOR:
##   1. RASTREO: mueves el visor con el raton; la senal (barras + pitidos) sube cuanto mas apuntas a la
##      criatura invisible. Con senal fuerte, MANTEN el clic para escanear y se materializa.
##   2. DEBILITAR: el Lightdrog salvaje salta de un sitio a otro y te ataca. Cuando su carga BRILLA (anillo
##      cian) haz clic sobre el para darle una descarga. Si va a atacarte, mantén ESPACIO (escudo) o el visor
##      pierde bateria. 3 descargas = debilitado. Bateria a 0 = se escapa y vuelves a rastrear.
##   3. CAPTURA: un clic sobre el y se deshace en luz: ¡LUMINIMAL CAPTURADO! (captura_luz.gd)
## La primera vez, una sola tarjeta al empezar lo explica todo (TUTORIAL); despues la caza no se para.
## Al capturarlo se guarda en el progreso ("capturado": true) y se vuelve al mapa del mundo.
## Pruebas: --autocaza (juega sola) --captura=t1,t2,... (capturas/caza_XX.png)

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const FiltroPsp := preload("res://scripts/filtro_psp.gd")
const Luchador := preload("res://scripts/luchador.gd")
const CapturaLuz := preload("res://scripts/captura_luz.gd")
## Todo lo que hay que saber, en una sola tarjeta al empezar (la primera vez); luego la caza no se para
const TUTORIAL := "PRIMERA CAZA · CÓMO SE HACE\n\n1 · RASTREO — Mueve el ratón para buscarlo. Cuando la señal se ponga VERDE, mantén el clic hasta llenar el círculo y aparecerá.\n\n2 · COMBATE — Cuando su anillo brille en CIAN («¡CLIC AHORA!»), haz clic sobre él: 3 descargas lo debilitan. Bordes ROJOS = va a atacarte: mantén ESPACIO para cubrirte. Si la batería llega a 0, se escapa.\n\n3 · CAPTURA — Cuando esté débil, haz clic sobre él y ¡es tuyo!"
const PUP := "criaturas/propias/perro_dragon1.glb"
const PROGRESO := "user://progreso.json"
const CIAN := Color("#7fe8ff")
const GOLPES := 3
const ALTURA_OJO := 1.55

var base_dir := ""
var cam: Camera3D
var bicho                                  # Luchador (el Lightdrog salvaje)
var fase := "rastreo"                      # rastreo -> aparicion -> debilitar -> captura -> capturado | huida
var yaw := 0.0
var pitch := -8.0
var objetivo := Vector3.ZERO               # donde se esconde
var senal := 0.0
var escaneo := 0.0
var vida_salvaje := GOLPES
var bateria := 100.0
var captura := 0.0
var _beep_t := 0.0
var _t := 0.0
var _estado_t := 0.0                       # temporizador del comportamiento del salvaje
var _carga := 0.0                          # 0..1: ventana en la que se le puede dar la descarga
var _en_ventana := false
var _ventana_usada := false
var _pausa := false                         # tarjeta de tutorial abierta: la caza espera
var _tutorial := true                       # primera caza: hay que leer las mecanicas de cada fase
var _vistas: Dictionary = {}                # fases cuyo tutorial ya se ha leido
var tarjeta: PanelContainer
var tarjeta_txt: Label
var tarjeta_btn: Button
var _al_cerrar: Callable
var ayuda: Label
var ayuda_panel: PanelContainer
var _atacando := false
var _pulsado := false
## CAPTURA EXIGENTE: hay que mantener el clic sobre el Luminimal mientras forcejea hasta llenar el anillo
## (soltar y volver a pulsar: no vale el clic que ya tenias pulsado). Si te sales o sueltas, el anillo baja.
const DRENA_CAPTURA := 0.35                     # lo que baja el anillo por segundo fuera de el
var _cap_listo := false
const TIEMPO_CAPTURA := 4.0                     # s manteniendo el clic encima
var _auto := false
var _capturas: Array = []
var _rng := RandomNumberGenerator.new()
var _sitios: Array[Vector3] = []
var _overlay_mats: Array = []
var _overlay_sh: Shader

# UI
var visor                                   # Visor (dibujo del HUD)
var ruido: ColorRect
var flash: ColorRect
var fundido: ColorRect
var titulo: Label
var guia: Label
var doctora: Label
var sfx_beep: AudioStreamPlayer
var sfx_escaneo: AudioStreamPlayer
var sfx_descarga: AudioStreamPlayer
var sfx_captura: AudioStreamPlayer
var musica: AudioStreamPlayer
var _nuevo := false                     # es la primera vez que lo capturas (luego se va a su ficha del catalogo)


# ======================================================================= HUD ====
class Visor extends Control:
	var senal := 0.0
	var escaneo := 0.0
	var bateria := 100.0
	var vida := 3
	var vida_max := 3
	var fase := "rastreo"
	var punto := Vector2(-999, -999)       # criatura en pantalla
	var radio := 90.0
	var carga := 0.0
	var pre := 0.0                          # anticipacion (0..1) antes de la ventana
	var captura := 0.0
	var aviso := 0.0                        # ataque entrante
	var escudo := false
	var t := 0.0

	func _draw() -> void:
		var s := size
		var c := s * 0.5
		var col := Color(0.5, 0.92, 1.0, 0.85)
		# esquinas del visor
		var m := 40.0
		var l := 70.0
		for p in [Vector2(m, m), Vector2(s.x - m, m), Vector2(m, s.y - m), Vector2(s.x - m, s.y - m)]:
			var dx := l if p.x < c.x else -l
			var dy := l if p.y < c.y else -l
			draw_line(p, p + Vector2(dx, 0), col, 4)
			draw_line(p, p + Vector2(0, dy), col, 4)
		# texto de estado
		var f := ThemeDB.fallback_font
		draw_string_outline(f, Vector2(m + 14, m + 60), {"rastreo": "RASTREO", "aparicion": "CONTACTO",
			"debilitar": "COMBATE", "captura": "CAPTURA", "capturado": "CAPTURADO", "huida": "SIN SEÑAL"}.get(fase, ""), HORIZONTAL_ALIGNMENT_LEFT, -1, 52, 8, Color(0, 0, 0, 0.6))
		draw_string(f, Vector2(m + 14, m + 60), {"rastreo": "RASTREO", "aparicion": "CONTACTO",
			"debilitar": "COMBATE", "captura": "CAPTURA", "capturado": "CAPTURADO", "huida": "SIN SEÑAL"}.get(fase, ""), HORIZONTAL_ALIGNMENT_LEFT, -1, 52, col)   # el modo del visor, a 52
		# bateria
		var bw := 180.0
		var bp := Vector2(s.x - m - 10 - bw, m + 18)
		draw_rect(Rect2(bp, Vector2(bw, 16)), Color(col, 0.35), false, 2)
		var bc := col if bateria > 35 else Color(1, 0.4, 0.3)
		draw_rect(Rect2(bp + Vector2(3, 3), Vector2((bw - 6) * bateria / 100.0, 10)), bc)
		if fase == "rastreo":
			# reticula central
			draw_arc(c, 34, 0, TAU, 48, Color(col, 0.6), 2)
			draw_line(c - Vector2(50, 0), c - Vector2(20, 0), col, 2)
			draw_line(c + Vector2(20, 0), c + Vector2(50, 0), col, 2)
			draw_line(c - Vector2(0, 50), c - Vector2(0, 20), col, 2)
			draw_line(c + Vector2(0, 20), c + Vector2(0, 50), col, 2)
			# barras de senal
			var bx := m + 10.0
			var by := s.y - m - 20.0
			for i in 10:
				var on := senal * 10.0 > i
				var h := 12.0 + i * 8.0
				var cc := Color(0.4, 1.0, 0.6) if senal > 0.85 else col
				draw_rect(Rect2(Vector2(bx + i * 16, by - h), Vector2(11, h)), cc if on else Color(col, 0.15))
			if escaneo > 0.0:
				draw_arc(c, 46, -PI / 2, -PI / 2 + TAU * escaneo, 64, Color(0.4, 1.0, 0.6), 6)
		elif fase in ["debilitar", "captura"] and punto.x > -900:
			# anillo sobre la criatura
			if fase == "debilitar":
				if carga > 0.4:
					# VENTANA: ¡ahora! anillo grande que late, rayos alrededor y cartel
					var lat := 0.5 + 0.5 * sin(t * 22.0)
					for k in 3:
						draw_arc(punto, radio * (1.0 + 0.12 * k + 0.06 * lat), 0, TAU, 72,
							Color(CIAN_BRILLO, (0.9 - 0.25 * k) * carga), 10.0 - 3.0 * k)
					for k in 10:
						var an := TAU * k / 10.0 + t * 1.5
						var d0 := Vector2(cos(an), sin(an))
						draw_line(punto + d0 * radio * 1.45, punto + d0 * radio * (1.75 + 0.15 * lat), Color(1, 1, 0.7, carga), 4)
					var txt := "¡CLIC!"
					var tam := 64
					var w := f.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, tam).x
					var tp := punto + Vector2(-w * 0.5, radio * 1.95 + 40)
					draw_string_outline(f, tp, txt, HORIZONTAL_ALIGNMENT_LEFT, -1, tam, 10, Color(0, 0, 0, 0.8 * carga))
					draw_string(f, tp, txt, HORIZONTAL_ALIGNMENT_LEFT, -1, tam, Color(1.0, 0.95, 0.45, carga))
				else:
					# CARGANDO: un anillo discontinuo se va cerrando sobre el (anticipa la ventana)
					var rr := radio * (2.3 - 1.1 * pre)
					for k in 16:
						var a0 := TAU * k / 16.0 + t * 0.8
						draw_arc(punto, rr, a0, a0 + TAU / 32.0, 6, Color(col, 0.25 + 0.5 * pre), 3)
					draw_arc(punto, radio, 0, TAU, 64, Color(col, 0.3), 2)
				for i in vida_max:
					var pc := punto + Vector2((i - (vida_max - 1) * 0.5) * 26, -radio - 26)
					draw_circle(pc, 8, Color(1, 0.85, 0.3) if i < vida else Color(1, 1, 1, 0.15))
			else:
				draw_arc(punto, radio, 0, TAU, 64, Color(col, 0.3), 3)
				draw_arc(punto, radio, -PI / 2, -PI / 2 + TAU * captura, 64, Color(0.4, 1.0, 0.6), 9)
		if aviso > 0.0:
			# aviso de ataque: bordes rojos
			var a2 := aviso * (0.5 + 0.5 * sin(t * 30.0))
			draw_rect(Rect2(Vector2.ZERO, s), Color(1, 0.25, 0.2, 0.5 * a2), false, 18)
		if escudo:
			draw_arc(c, min(s.x, s.y) * 0.42, 0, TAU, 96, Color(0.45, 0.85, 1.0, 0.5), 10)

	const CIAN_BRILLO := Color(0.55, 0.95, 1.0)


# ===================================================================== inicio ====
func _ready() -> void:
	_rng.randomize()
	base_dir = ProjectSettings.globalize_path("res://") if OS.has_feature("editor") \
		else OS.get_executable_path().get_base_dir() + "/"
	for a in OS.get_cmdline_user_args():
		if a == "--autocaza":
			_auto = true
		elif a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
	_mundo()
	_ui()
	bicho = Luchador.new()
	add_child(bicho)
	bicho.gain_db = -3.0
	bicho.cargar(base_dir.path_join(PUP))
	bicho.visible = false
	_esconder()
	if FileAccess.file_exists(PROGRESO):
		var dp = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if dp is Dictionary:
			_tutorial = not bool(dp.get("tutorial_caza", false))
	_decir("Rastrea la señal con el visor", "Mueve el ratón para mirar. Cuanto más apuntes hacia él, más fuerte será la señal.")
	_doctora("«Está cerca. Sigue los pitidos: cuanto más rápidos, más cerca.»")
	_ayuda_fase("rastreo")
	_leer("rastreo", func():
		if not _auto:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED)


func _mundo() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color("#070b18")
	sm.sky_horizon_color = Color("#1d2a44")
	sm.ground_bottom_color = Color("#05070c")
	sm.ground_horizon_color = Color("#1d2a44")
	sky.sky_material = sm
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 1.6
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.fog_enabled = true
	env.fog_light_color = Color("#1a2640")
	env.fog_density = 0.025
	env.glow_enabled = true
	env.glow_intensity = 0.9
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var luna := DirectionalLight3D.new()
	luna.light_color = Color("#9fb6ff")
	luna.light_energy = 0.9
	luna.shadow_enabled = true
	luna.rotation_degrees = Vector3(-50, 30, 0)
	add_child(luna)
	# suelo: patio de noche
	var suelo := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(60, 60)
	suelo.mesh = pm
	var ms := StandardMaterial3D.new()
	ms.albedo_color = Color("#2a3d30")
	ms.roughness = 1.0
	suelo.material_override = ms
	add_child(suelo)
	# cajas, bidones y un poste de luz con su caja electrica (donde le gusta esconderse)
	var mat_caja := StandardMaterial3D.new()
	mat_caja.albedo_color = Color("#5a4632")
	var mat_metal := StandardMaterial3D.new()
	mat_metal.albedo_color = Color("#3a4450")
	mat_metal.metallic = 0.6
	mat_metal.roughness = 0.4
	for d in [[Vector3(-3.2, 0.4, -5.5), Vector3(0.8, 0.8, 0.8), mat_caja], [Vector3(-2.4, 0.3, -6.2), Vector3(0.6, 0.6, 0.6), mat_caja],
			[Vector3(3.5, 0.5, -6.8), Vector3(1.2, 1.0, 0.9), mat_caja], [Vector3(1.2, 0.45, -8.5), Vector3(0.7, 0.9, 0.7), mat_metal],
			[Vector3(-5.5, 0.6, -3.0), Vector3(1.0, 1.2, 1.0), mat_metal], [Vector3(5.5, 0.35, -3.6), Vector3(0.7, 0.7, 0.7), mat_caja]]:
		var b := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = d[1]
		b.mesh = bm
		b.material_override = d[2]
		b.position = d[0]
		add_child(b)
	var poste := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.08; cm.bottom_radius = 0.1; cm.height = 4.5
	poste.mesh = cm
	poste.material_override = mat_metal
	poste.position = Vector3(2.2, 2.25, -4.8)
	add_child(poste)
	var farola := OmniLight3D.new()
	farola.light_color = Color("#ffcf8a")
	farola.light_energy = 2.4
	farola.omni_range = 9.0
	farola.shadow_enabled = true
	farola.position = Vector3(2.2, 4.3, -4.8)
	add_child(farola)
	var caja_luz := MeshInstance3D.new()
	var cb := BoxMesh.new()
	cb.size = Vector3(0.5, 0.7, 0.3)
	caja_luz.mesh = cb
	caja_luz.material_override = mat_metal
	caja_luz.position = Vector3(2.2, 1.2, -4.6)
	add_child(caja_luz)
	cam = Camera3D.new()
	cam.fov = 62
	cam.position = Vector3(0, ALTURA_OJO, 0)
	add_child(cam)
	cam.current = true
	# sitios donde puede estar (por delante, en un abanico de ~150 grados)
	for i in 9:
		var ang := deg_to_rad(-75.0 + i * 150.0 / 8.0)
		var dist := _rng.randf_range(2.4, 3.6)
		_sitios.append(Vector3(sin(ang) * dist, 0, -cos(ang) * dist))


func _ui() -> void:
	var capa := CanvasLayer.new()
	add_child(capa)
	# ruido / lineas del visor (mas fuerte con la senal)
	ruido = ColorRect.new()
	ruido.set_anchors_preset(Control.PRESET_FULL_RECT)
	ruido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var sh := Shader.new()
	sh.code = """
shader_type canvas_item;
uniform float k = 0.2;
uniform float tiempo = 0.0;
float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + tiempo) * 43758.5453); }
void fragment() {
	float lineas = 0.5 + 0.5 * sin(UV.y * 700.0 + tiempo * 8.0);
	float n = h(floor(UV * vec2(320.0, 180.0)));
	vec2 d = UV - 0.5;
	float vig = smoothstep(0.35, 0.85, length(d * vec2(1.6, 1.0)));
	vec3 col = vec3(0.45, 0.9, 1.0) * n;
	COLOR = vec4(mix(col, vec3(0.0, 0.03, 0.06), vig), clamp(k * (0.35 * n + 0.15 * lineas) + vig * 0.55, 0.0, 1.0));
}
"""
	var rm := ShaderMaterial.new()
	rm.shader = sh
	ruido.material = rm
	capa.add_child(ruido)
	visor = Visor.new()
	visor.set_anchors_preset(Control.PRESET_FULL_RECT)
	visor.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(visor)
	titulo = _label(capa, 0.16, 64, CIAN)
	guia = _label(capa, 0.16, 20, Color(1, 1, 1, 0.85))
	guia.add_to_group("ayuda")                    # la explicacion de cada fase, en la ayuda (F1)
	guia.visible = FiltroPsp.en_ayuda(self)
	guia.offset_top = 56
	doctora = _label(capa, 0.86, 20, Color("#ffe2a8"))
	doctora.add_to_group("ayuda")                 # la radio de la Dra. Soler, en la ayuda (F1)
	doctora.visible = FiltroPsp.en_ayuda(self)
	# CÓMO SE HACE: panel fijo con las acciones de la fase actual
	ayuda_panel = PanelContainer.new()
	ayuda_panel.anchor_left = 1; ayuda_panel.anchor_right = 1; ayuda_panel.anchor_top = 0.5; ayuda_panel.anchor_bottom = 0.5
	ayuda_panel.offset_left = -470; ayuda_panel.offset_right = -60; ayuda_panel.offset_top = -40
	ayuda_panel.grow_vertical = Control.GROW_DIRECTION_BOTH
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.02, 0.06, 0.1, 0.72)
	sb.border_color = Color(CIAN, 0.5)
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(10)
	sb.content_margin_left = 18; sb.content_margin_right = 18; sb.content_margin_top = 14; sb.content_margin_bottom = 14
	ayuda_panel.add_theme_stylebox_override("panel", sb)
	ayuda = Label.new()
	ayuda.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	ayuda.custom_minimum_size.x = 370
	ayuda.add_theme_font_size_override("font_size", 17)
	ayuda.add_theme_constant_override("line_spacing", 6)
	ayuda_panel.add_child(ayuda)
	capa.add_child(ayuda_panel)
	# TARJETA de tutorial (primera caza): tapa la pantalla hasta pulsar «¡Entendido!»
	tarjeta = PanelContainer.new()
	tarjeta.set_anchors_preset(Control.PRESET_CENTER)
	tarjeta.grow_horizontal = Control.GROW_DIRECTION_BOTH
	tarjeta.grow_vertical = Control.GROW_DIRECTION_BOTH
	var tsb := StyleBoxFlat.new()
	tsb.bg_color = Color(0.02, 0.05, 0.09, 0.96)
	tsb.border_color = CIAN
	tsb.set_border_width_all(3)
	tsb.set_corner_radius_all(14)
	tsb.content_margin_left = 34; tsb.content_margin_right = 34; tsb.content_margin_top = 26; tsb.content_margin_bottom = 26
	tsb.shadow_color = Color(0, 0, 0, 0.6)
	tsb.shadow_size = 30
	tarjeta.add_theme_stylebox_override("panel", tsb)
	var tv := VBoxContainer.new()
	tv.add_theme_constant_override("separation", 18)
	tarjeta.add_child(tv)
	tarjeta_txt = Label.new()
	tarjeta_txt.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tarjeta_txt.custom_minimum_size.x = 640
	tarjeta_txt.add_theme_font_size_override("font_size", 21)
	tarjeta_txt.add_theme_constant_override("line_spacing", 8)
	tv.add_child(tarjeta_txt)
	tarjeta_btn = Button.new()
	tarjeta_btn.custom_minimum_size = Vector2(0, 80)
	tarjeta_btn.add_theme_font_size_override("font_size", 52)
	var bsb := StyleBoxFlat.new()
	bsb.bg_color = Color(CIAN, 0.2)
	bsb.border_color = CIAN
	bsb.set_border_width_all(2)
	bsb.set_corner_radius_all(10)
	tarjeta_btn.add_theme_stylebox_override("normal", bsb)
	var bsh := bsb.duplicate() as StyleBoxFlat
	bsh.bg_color = Color(CIAN, 0.38)
	tarjeta_btn.add_theme_stylebox_override("hover", bsh)
	var bsd := bsb.duplicate() as StyleBoxFlat
	bsd.bg_color = Color(1, 1, 1, 0.05)
	bsd.border_color = Color(1, 1, 1, 0.2)
	tarjeta_btn.add_theme_stylebox_override("disabled", bsd)
	tarjeta_btn.pressed.connect(_cerrar_tarjeta)
	tv.add_child(tarjeta_btn)
	tarjeta.visible = false
	capa.add_child(tarjeta)
	flash = ColorRect.new()
	flash.set_anchors_preset(Control.PRESET_FULL_RECT)
	flash.color = Color(1, 1, 1, 0)
	flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(flash)
	fundido = ColorRect.new()
	fundido.set_anchors_preset(Control.PRESET_FULL_RECT)
	fundido.color = Color(0, 0, 0, 1)
	fundido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(fundido)
	create_tween().tween_property(fundido, "color:a", 0.0, 1.0)
	sfx_beep = _player("sfx/beep.wav", -8.0)
	sfx_escaneo = _player("sfx/escaneo.wav", -6.0)
	sfx_descarga = _player("sfx/descarga.wav", -4.0)
	sfx_captura = _player("sfx/captura.wav", -3.0)
	var mp := base_dir.path_join("musica/beat_loop.mp3")
	if FileAccess.file_exists(mp):
		musica = AudioStreamPlayer.new()
		var st := AudioStreamMP3.load_from_file(mp)
		st.loop = true
		musica.stream = st
		musica.volume_db = -80.0
		add_child(musica)


func _player(rel: String, db: float) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	var path := base_dir.path_join(rel)
	if FileAccess.file_exists(path):
		p.stream = AudioStreamWAV.load_from_file(path)
	p.volume_db = db
	add_child(p)
	return p


func _label(capa: CanvasLayer, y: float, tam: int, col: Color) -> Label:
	var l := Label.new()
	l.anchor_left = 0.5; l.anchor_right = 0.5; l.anchor_top = y; l.anchor_bottom = y
	l.grow_horizontal = Control.GROW_DIRECTION_BOTH
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	l.add_theme_constant_override("outline_size", 10)
	capa.add_child(l)
	return l


## Primera caza: tarjeta obligatoria con las mecanicas de la fase. La caza queda en pausa hasta que se
## pulsa «¡Entendido!» (al momento: quien ya lo sabe, lo salta)
func _leer(f: String, despues: Callable) -> void:
	if not _tutorial or f != "rastreo" or _vistas.has(f):    # todo se explica de una vez, al empezar
		despues.call()
		return
	_vistas[f] = true
	_pausa = true
	_al_cerrar = despues
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	tarjeta_txt.text = TUTORIAL
	tarjeta.visible = true
	tarjeta.modulate.a = 0.0
	create_tween().tween_property(tarjeta, "modulate:a", 1.0, 0.35)
	ayuda_panel.visible = false
	tarjeta_btn.disabled = false               # se puede saltar al momento (clic, Enter o Espacio)
	tarjeta_btn.text = Ic.OK
	FiltroPsp.ayuda_auto(self, true)            # el tutorial se lee sin el filtro PSP
	tarjeta_btn.grab_focus()
	if _auto:
		get_tree().create_timer(0.6).timeout.connect(_cerrar_tarjeta)


func _cerrar_tarjeta() -> void:
	if not tarjeta.visible:
		return
	FiltroPsp.ayuda_auto(self, false)
	tarjeta_btn.release_focus()                # que Espacio vuelva a ser del juego
	var tw := create_tween()
	tw.tween_property(tarjeta, "modulate:a", 0.0, 0.25)
	tw.tween_callback(func(): tarjeta.visible = false)
	ayuda_panel.visible = false
	_pausa = false
	_pulsado = false
	if _al_cerrar.is_valid():
		_al_cerrar.call()


## Panel «CÓMO SE HACE» con las acciones de cada fase
func _ayuda_fase(f: String) -> void:
	var t := ""
	match f:
		"rastreo":
			t = "CÓMO SE HACE · RASTREO\n\n[RATÓN]  Mueve el ratón para mirar alrededor.\n\n[SEÑAL]  Más barras y pitidos más rápidos = le estás apuntando.\n\n[CLIC]  Cuando las barras se pongan VERDES, MANTÉN pulsado el clic izquierdo hasta llenar el círculo."
		"debilitar":
			t = "CÓMO SE HACE · DEBILITAR\n\n[ESPERA]  Un anillo discontinuo se va cerrando sobre él: está cargando.\n\n[CLIC]  Cuando se ilumine en CIAN y salga «¡CLIC AHORA!», haz clic encima de él. 3 descargas lo dejan débil.\n\n[ESPACIO]  Bordes ROJOS = va a atacarte. Mantén Espacio para cubrirte.\n\n[BATERÍA]  Si llega a 0, se escapa y hay que volver a rastrearlo."
		"captura":
			t = "CÓMO SE HACE · CAPTURA\n\n[MANTÉN CLIC]  Deja el clic izquierdo pulsado con el ratón encima de él.\n\n[SIGUE]  Se sacude para escapar: síguelo con el ratón. Si te sales, el anillo verde baja.\n\n[LLENO]  Cuando el anillo se complete, ¡es tuyo!"
		_:
			t = ""
	ayuda.text = t
	ayuda_panel.visible = false                  # sin carteles por fase: no cortan el ritmo de la caza
	if t != "":
		ayuda_panel.modulate.a = 0.0
		create_tween().tween_property(ayuda_panel, "modulate:a", 1.0, 0.5)


func _decir(t1: String, t2 := "") -> void:
	titulo.text = t1
	guia.text = t2
	titulo.modulate.a = 0.0
	guia.modulate.a = 0.0
	var tw := create_tween().set_parallel()
	tw.tween_property(titulo, "modulate:a", 1.0, 0.4)
	tw.tween_property(guia, "modulate:a", 1.0, 0.6)


func _doctora(t: String) -> void:
	doctora.text = "Dra. Soler (radio): " + t
	doctora.modulate.a = 0.0
	create_tween().tween_property(doctora, "modulate:a", 1.0, 0.5)


func _esconder() -> void:
	objetivo = _sitios[_rng.randi() % _sitios.size()]
	bicho.position = objetivo
	_mirar_camara()


func _mirar_camara() -> void:
	var d: Vector3 = cam.global_position - bicho.position
	bicho.rotation.y = atan2(d.x, d.z)


func _centro_bicho() -> Vector3:
	return bicho.position + Vector3(0, 0.32 * bicho.escala, 0)


# ===================================================================== bucle ====
func _process(delta: float) -> void:
	_t += delta
	(ruido.material as ShaderMaterial).set_shader_parameter("tiempo", _t)
	visor.t = _t
	match "" if _pausa else fase:
		"rastreo":
			_rastreo(delta)
		"debilitar":
			_debilitar(delta)
		"captura":
			_capturar(delta)
	# camara: en rastreo la mueve el jugador; luego sigue a la criatura
	if fase == "rastreo":
		cam.rotation_degrees = Vector3(pitch, yaw, 0)
	elif fase in ["aparicion", "debilitar", "captura", "capturado"]:
		var mira := cam.global_transform.looking_at(_centro_bicho() + Vector3(0, 0.15, 0), Vector3.UP)
		cam.global_transform = cam.global_transform.interpolate_with(mira, clampf(delta * 3.0, 0, 1))
	var p := cam.unproject_position(_centro_bicho())
	visor.punto = p if not cam.is_position_behind(_centro_bicho()) else Vector2(-999, -999)
	visor.radio = clampf(260.0 / maxf(cam.global_position.distance_to(_centro_bicho()), 0.5), 50.0, 160.0)
	visor.fase = fase
	visor.senal = senal
	visor.escaneo = escaneo
	visor.bateria = bateria
	visor.vida = vida_salvaje
	visor.vida_max = GOLPES
	visor.carga = _carga
	visor.captura = captura
	visor.escudo = Input.is_key_pressed(KEY_SPACE)
	visor.queue_redraw()
	if not _capturas.is_empty() and _t >= _capturas[0]:
		var dir := base_dir.path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("caza_%04.1f.png" % _capturas[0]))
		_capturas.pop_front()


func _rastreo(delta: float) -> void:
	var fwd := -cam.global_transform.basis.z
	var a := rad_to_deg(fwd.angle_to((_centro_bicho() - cam.global_position).normalized()))
	senal = clampf(1.0 - a / 55.0, 0.0, 1.0)
	(ruido.material as ShaderMaterial).set_shader_parameter("k", 0.1 + 0.35 * senal)
	if _auto:
		# piloto automatico para las pruebas: gira hacia la senal y escanea
		var d: Vector3 = _centro_bicho() - cam.global_position
		var yaw_obj := rad_to_deg(atan2(-d.x, -d.z))
		yaw = move_toward(yaw, yaw_obj, 35.0 * delta)
		var pitch_obj := rad_to_deg(atan2(d.y, Vector2(d.x, d.z).length()))
		pitch = move_toward(pitch, pitch_obj, 20.0 * delta)
		_pulsado = senal > 0.85
	# pitidos: mas rapidos y agudos cuanto mas cerca
	_beep_t -= delta
	if _beep_t <= 0.0:
		_beep_t = lerpf(1.1, 0.09, pow(senal, 1.4))
		sfx_beep.pitch_scale = 0.8 + 0.7 * senal
		sfx_beep.play()
	if senal > 0.85:
		if guia.text.begins_with("Mueve"):
			_decir("¡Señal fuerte!", "Mantén pulsado el clic para escanear.")
		if _pulsado:
			if escaneo == 0.0:
				sfx_escaneo.play()
			escaneo = minf(1.0, escaneo + delta / 1.4)
			if escaneo >= 1.0:
				_aparecer()
		else:
			escaneo = maxf(0.0, escaneo - delta)
	else:
		escaneo = maxf(0.0, escaneo - delta * 1.5)


func _aparecer() -> void:
	fase = "aparicion"
	escaneo = 0.0
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	(ruido.material as ShaderMaterial).set_shader_parameter("k", 0.1)
	flash.color.a = 0.9
	create_tween().tween_property(flash, "color:a", 0.0, 0.7)
	bicho.visible = true
	_poner_brillo()
	_brillo(0.0)
	bicho.cuerpo.scale = Vector3.ONE * 0.01
	_mirar_camara()
	create_tween().tween_property(bicho.cuerpo, "scale", Vector3.ONE * bicho.escala, 0.6).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	bicho._sfx("cortocircuito_1", 0.0)
	bicho._sfx("ladrido", 0.0)
	bicho.reproducir("idle_action" if bicho.ap.has_animation("idle_action") else "idle")
	_decir("¡Un Lightdrog salvaje!", "")
	_ayuda_fase("")
	_doctora("«¡Ahí está! Tienes que debilitarlo antes de poder capturarlo.»")
	if musica:
		musica.play()
		create_tween().tween_property(musica, "volume_db", -5.0, 1.5)
	get_tree().create_timer(2.4).timeout.connect(func():
		fase = "debilitar"
		bicho.reproducir("idle")
		_decir("Debilítalo", "Haz clic sobre él cuando se ilumine en cian  ·  Mantén ESPACIO si los bordes se ponen rojos")
		_ayuda_fase("debilitar")
		_leer("debilitar", func(): _estado_t = 1.2))


func _debilitar(delta: float) -> void:
	_estado_t -= delta
	# la ventana de descarga: el anillo se carga y brilla un momento
	var ciclo := fmod(_t, 2.6)
	var dv := absf(ciclo - 1.9)
	var bruta := (1.0 - smoothstep(0.32, 0.5, dv)) if not _atacando else 0.0
	var ventana := bruta > 0.4
	if ventana and not _en_ventana:
		_ventana_usada = false                 # ventana nueva: una sola descarga por brillo
		sfx_beep.pitch_scale = 2.2
		sfx_beep.play()
	_en_ventana = ventana
	_carga = 0.0 if _ventana_usada else bruta
	visor.pre = smoothstep(0.3, 1.45, ciclo) if ciclo < 1.9 else 0.0
	# el Lightdrog se ilumina en cian durante la ventana
	_brillo(0.28 * _carga)
	if _auto and _carga > 0.8 and not _atacando and fmod(_t, 5.2) > 2.6:   # pruebas: deja pasar una ventana de cada dos
		_clic(visor.punto)
	if _estado_t <= 0.0 and not _atacando:
		if _rng.randf() < 0.45:
			_atacar()
		else:
			_saltar()
		_estado_t = _rng.randf_range(2.4, 3.6)


func _saltar() -> void:
	var nuevo: Vector3 = _sitios[_rng.randi() % _sitios.size()]
	if nuevo.distance_to(bicho.position) < 1.0:
		return
	bicho.reproducir("dodge", 1.0, 0.05)
	bicho._sfx("sacudida", -4.0)
	var tw := create_tween()
	tw.tween_property(bicho, "position", nuevo, 0.45).set_trans(Tween.TRANS_SINE)
	tw.tween_callback(func():
		_mirar_camara()
		bicho.reproducir("idle", 1.0, 0.2))


func _atacar() -> void:
	_atacando = true
	_mirar_camara()
	bicho.reproducir("attack0", 1.0, 0.1)
	bicho._sfx("grunido_ataque", 0.0)
	var golpe_t: float = bicho.tiempo_golpe("attack0") if bicho.ap.has_animation("attack0") else 0.8
	var tw := create_tween()
	tw.tween_property(visor, "aviso", 1.0, maxf(golpe_t - 0.2, 0.1))
	tw.tween_callback(func():
		visor.aviso = 0.0
		var cubierto := Input.is_key_pressed(KEY_SPACE) or (_auto and _rng.randf() < 0.7)
		if cubierto:
			_decir("¡Bloqueado!", "")
			sfx_descarga.pitch_scale = 1.6
			sfx_descarga.play()
		else:
			bateria = maxf(0.0, bateria - 25.0)
			flash.color = Color(1, 0.3, 0.2, 0.45)
			create_tween().tween_property(flash, "color:a", 0.0, 0.5)
			_temblor()
			_decir("¡Te ha dado!", "El visor pierde batería. Mantén ESPACIO cuando los bordes se pongan rojos.")
			if bateria <= 0.0:
				_huida()
				return
		get_tree().create_timer(0.9).timeout.connect(func():
			_atacando = false
			if fase == "debilitar":
				bicho.reproducir("idle", 1.0, 0.25)))


func _temblor() -> void:
	var base := cam.position
	var tw := create_tween()
	for i in 6:
		tw.tween_property(cam, "position", base + Vector3(_rng.randf_range(-0.06, 0.06), _rng.randf_range(-0.05, 0.05), 0), 0.04)
	tw.tween_property(cam, "position", base, 0.05)


func _clic(pos: Vector2) -> void:
	if fase != "debilitar" or _atacando:
		return
	if pos.distance_to(visor.punto) > visor.radio * 1.2:
		return
	if _carga < 0.4:
		_decir("¡Demasiado pronto!", "Espera a que se ilumine en cian y salga «¡CLIC AHORA!».")
		bicho._sfx("eh_idle", -2.0)
		return
	# DESCARGA
	_ventana_usada = true
	_carga = 0.0
	_brillo(0.0)
	vida_salvaje -= 1
	sfx_descarga.pitch_scale = 1.0
	sfx_descarga.play()
	flash.color = Color(0.6, 0.95, 1.0, 0.5)
	create_tween().tween_property(flash, "color:a", 0.0, 0.35)
	bicho.reproducir("impact", 1.0, 0.05)
	bicho._sfx("quejido", 0.0)
	_estado_t = maxf(_estado_t, 1.6)
	if vida_salvaje <= 0:
		_debilitado()
	else:
		_decir("¡Descarga!", "Le quedan %d." % vida_salvaje)
		get_tree().create_timer(1.0).timeout.connect(func():
			if fase == "debilitar" and not _atacando:
				bicho.reproducir("idle", 1.0, 0.2))


func _debilitado() -> void:
	fase = "captura"
	_brillo(0.0)
	captura = 0.0
	bicho.reproducir("defeat", 0.7, 0.1)
	bicho._sfx("gimoteo", 0.0)
	_decir("¡Está débil!", "¡Mantén el clic sobre él hasta llenar el anillo!")
	_ayuda_fase("captura")
	_doctora("«¡Ahora! ¡Captúralo!»")
	_pulsado = false
	_cap_listo = false
	_leer("captura", func(): pass)


func _capturar(delta: float) -> void:
	var raton := get_viewport().get_mouse_position()
	var dentro: bool = raton.distance_to(visor.punto) < visor.radio * 0.9
	if _auto:
		dentro = true
		_pulsado = true
		_cap_listo = true
	if not _pulsado:
		_cap_listo = true                         # hay que SOLTAR y volver a pulsar: el clic de antes no vale
	if _cap_listo and _pulsado and dentro:        # MANTENER el clic encima: el anillo verde se llena
		captura = minf(1.0, captura + delta / TIEMPO_CAPTURA)
	else:                                         # si te sales o sueltas, baja
		captura = maxf(0.0, captura - delta * DRENA_CAPTURA)
	if captura >= 1.0:
		_capturado()
		return
	# forcejea: tirones fuertes a los lados (hay que seguirlo con el raton)
	if fmod(_t, 0.75) < delta:
		bicho._sfx("grunido_corto", -6.0)
		var tw := create_tween()
		tw.tween_property(bicho.cuerpo, "position", Vector3(_rng.randf_range(-0.55, 0.55), 0, _rng.randf_range(-0.25, 0.25)), 0.14)
		tw.tween_interval(0.3)
		tw.tween_property(bicho.cuerpo, "position", Vector3.ZERO, 0.25)


func _capturado() -> void:
	fase = "capturado"
	_pulsado = false
	captura = 1.0
	sfx_captura.play()
	# se ilumina entero y se deshace en luz
	_poner_brillo()
	CapturaLuz.transformar(self, bicho, _centro_bicho(), CIAN, _brillo, func():      # se transforma en luz y estalla
		bicho.visible = false
		flash.color = Color(1, 1, 1, 0.8)
		create_tween().tween_property(flash, "color:a", 0.0, 0.9)
		CapturaLuz.cartel(flash.get_parent(), "Lightdrog", "Ahora es tu compañero  ·  +25 chispas")
		_decir("", "")
		_ayuda_fase("")
		_doctora("«¡Increíble! Cuídalo bien… Mira el mapa: hay nuevas señales.»"))
	_guardar()
	var fin := create_tween()
	fin.tween_interval(6.5)                          # la transformacion en luz (~1,8 s) y el cartel
	fin.tween_property(fundido, "color:a", 1.0, 1.0)
	if musica:                                       # la musica sigue hasta el fundido
		fin.parallel().tween_property(musica, "volume_db", -80.0, 1.0)
	fin.tween_callback(func():
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		if _nuevo:                                   # NUEVO Luminimal: a su ficha del catalogo, con la musica de captura
			Engine.set_meta("cat_nuevo", "lightdrog")
			get_tree().change_scene_to_file("res://catalogo.tscn")
		else:
			get_tree().change_scene_to_file("res://mapa.tscn"))


func _poner_brillo() -> void:
	if not _overlay_mats.is_empty():
		return
	if _overlay_sh == null:
		_overlay_sh = Shader.new()
		_overlay_sh.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never;
uniform float k = 0.0;
void fragment() {
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 1.5);
	ALBEDO = mix(vec3(0.55, 0.9, 1.0), vec3(1.0), k) * (k * 1.6 + rim * k * 2.0);
}
"""
	for mi in bicho.model.find_children("*", "MeshInstance3D", true, false):
		var m := ShaderMaterial.new()
		m.shader = _overlay_sh
		(mi as MeshInstance3D).material_overlay = m
		_overlay_mats.append(m)


func _brillo(k: float) -> void:
	for m in _overlay_mats:
		m.set_shader_parameter("k", k)


func _huida() -> void:
	fase = "huida"
	visor.aviso = 0.0
	bicho.reproducir("dodge", 1.0, 0.05)
	bicho._sfx("ladrido2", 0.0)
	var tw := create_tween()
	tw.tween_property(bicho.cuerpo, "scale", Vector3.ONE * 0.01, 0.4)
	tw.tween_callback(func(): bicho.visible = false)
	_decir("Se ha escapado…", "El visor se ha quedado sin batería. Recargando…")
	_ayuda_fase("")
	_doctora("«No pasa nada. Respira, recarga y vuelve a buscarlo.»")
	if musica:
		create_tween().tween_property(musica, "volume_db", -80.0, 1.5)
	get_tree().create_timer(3.5).timeout.connect(func():
		bateria = 100.0
		vida_salvaje = GOLPES
		_atacando = false
		bicho.cuerpo.scale = Vector3.ONE * bicho.escala
		bicho.reproducir("idle")
		_esconder()
		fase = "rastreo"
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if not _auto else Input.MOUSE_MODE_VISIBLE
		_decir("Rastrea la señal con el visor", "Mueve el ratón para mirar. Cuanto más apuntes hacia él, más fuerte será la señal.")
		_ayuda_fase("rastreo"))


func _guardar() -> void:
	var d := {}
	if FileAccess.file_exists(PROGRESO):
		var p = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if p is Dictionary:
			d = p
	_nuevo = not bool(d.get("capturado", false))
	d["capturado"] = true
	d["tutorial_caza"] = true                  # las siguientes cazas ya no paran a explicar
	d["fase"] = int(d.get("fase", 1))
	d["chispas"] = int(d.get("chispas", 0)) + 25
	var f := FileAccess.open(PROGRESO, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(d))


# ==================================================================== entrada ====
func _unhandled_input(event: InputEvent) -> void:
	if _pausa:
		return
	if event is InputEventMouseMotion and fase == "rastreo" and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var mm := event as InputEventMouseMotion
		yaw -= mm.relative.x * 0.12
		pitch = clampf(pitch - mm.relative.y * 0.12, -40.0, 25.0)
	elif event is InputEventMouseButton and (event as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT:
		var mb := event as InputEventMouseButton
		_pulsado = mb.pressed
		if mb.pressed:
			_clic(mb.position)
	elif event is InputEventKey and (event as InputEventKey).pressed and (event as InputEventKey).keycode == KEY_ESCAPE:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		get_tree().change_scene_to_file("res://mapa.tscn")
