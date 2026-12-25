extends Node3D
## DUELO DE CRIATURAS: tu criatura (Lightdrog o Skylance, se elige en el bestiario) contra un Lightdrog salvaje.
##   1-4 / clic   ataques (cuestan energía y tienen recarga)
##   Espacio      guardia (mantener): bloquea el 70 % del daño, gasta energía
##   Espacio (toque justo antes del golpe): ESQUIVA PERFECTA (corre hacia atras y vuelve)
##   T            TERREMOTO (ataque especial comprado en la tienda, uno por duelo): mueve el raton arriba y
##                abajo para sacudir la arena; el rival espera a que acabes
##   R            revancha      ·   Esc   salir
## TORNEO (Engine meta "torneo" = ronda; pruebas: --torneo=N): el rival es una forma Max o una Oscura. Cual de los torneos: DatosCombate.torneo_actual().
## Antes de cada ronda, la pantalla TU VS RIVAL (torneo_vs.tscn) elige tu luchador ("luchador") y el especial que
## llevas ("torneo_especial", "" = ninguno). Al ganar se vuelve a ella con la siguiente; ganar la ultima completa el capitulo.

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const FiltroPsp := preload("res://scripts/filtro_psp.gd")
const Luchador := preload("res://scripts/luchador.gd")
const Glifo := preload("res://scripts/glifo.gd")
const Hud := preload("res://scripts/hud_luchador.gd")
const ChispaUI := preload("res://scripts/chispa_ui.gd")
const Chispa3D := preload("res://scripts/chispa3d.gd")
const Proyectil := preload("res://scripts/proyectil.gd")
const Agua := preload("res://scripts/agua.gd")
## ATAQUES QUE LLEGAN: los fisicos se lanzan contra el rival (embestida) y vuelven a su sitio; los de distancia
## disparan un proyectil que vuela los ultimos VUELO segundos y llega justo cuando conecta el golpe.
const VUELO := 0.55
const GOLPE_DB := 5.0             # volumen de la biblioteca de impactos (vienen a -10,7 dB): casi a la par del sonido mas
                                  # fuerte de cada ataque, que nivelar_eventos.py deja en -4 dB
const MARGEN_CONTACTO := 0.12     # m que se quedan los morros al embestir (se tocan sin atravesarse)
var _casa: Dictionary = {}        # luchador -> z de su sitio
var _frente: Dictionary = {}      # luchador -> m del centro al morro
var _alto: Dictionary = {}        # luchador -> altura del cuerpo
var _estilo_proy: Dictionary = {}      # luchador -> estilo de su proyectil
var _embestida: Dictionary = {}   # luchador -> Tween de ida o vuelta
var _proy: Dictionary = {}        # luchador -> {"nodo", "desde", "hasta", "atk"}
var _golpes_sfx: Dictionary = {}  # "<tipo>_<n>" -> AudioStreamWAV (biblioteca criaturas/golpes, ver DatosCombate.GOLPES)
var _golpes_pl: Array = []        # reproductores para los impactos (pueden solaparse)
var _golpes_n := 0
var _carga_pl: Dictionary = {}    # luchador -> AudioStreamPlayer de su sonido de anticipacion (carga_<tipo>.wav)
const CARGA_DUR := 2.4            # lo que dura cada carga (herramientas/sonido/sfx_carga.py): acaba en el climax
const CARGA_DB := {"rival": 1.0, "jugador": -6.0}   # la del rival se oye mas: es la que te avisa
const PROGRESO := "user://progreso.json"
const CRIATURA := "criaturas/propias/perro_dragon1.glb"      # el rival: un Lightdrog salvaje

const SEPARACION_MIN := 2.6      # m del centro a cada luchador (los pequenos)
const HUECO := 1.5                # m entre el centro de la arena y el morro de cada uno (los grandes se echan atras)
const ARENA_MIN := 4.2            # radio minimo de la arena
var _suelo: MeshInstance3D
var _suelo_mat: ShaderMaterial
const BLOQUEO_ESQUIVA := 0.5      # s sin poder hacer esquiva perfecta tras usar el escudo o fallar un toque (anti-spam)
var _sin_esquiva_hasta := 0.0
const ESCUDO_RETARDO := 0.3       # s que el escudo sigue arriba despues de soltar (no se baja de golpe)
var _escudo_hasta := 0.0
const ACCENT := Color("#ffe23a")                 # tema de consola: morado y naranja
const AZUL := Color("#4fb3ff")
const ROJO := Color("#ff6b5a")
const PANEL_BG := Color(0.17, 0.07, 0.36, 0.86)

const DatosCombate := preload("res://scripts/datos_combate.gd")
var torneo: Dictionary = DatosCombate.TORNEO     # el que se esta jugando (si ronda >= 0)
var ataques_rival: Array = DatosCombate.ATAQUES   # los del rival (un Lightdrog salvaje, o el del torneo)
var ronda := -1
var _inicio_lucha := 0.0       # _reloj cuando acaba la cuenta atras (para medir lo que dura un duelo)                # ronda del torneo (0..2); -1 = duelo normal
var luchador := "lightdrog"                # con quien luchas: Engine meta "luchador" (lo pone el bestiario)
var ataques: Array = DatosCombate.ATAQUES  # los de tu criatura (tabla compartida con el bestiario: datos_combate.gd)

var base_dir := ""
var jugador
var rival
var cam: Camera3D
var _cam_base := Transform3D()
var _temblor := 0.0
var estado := "cuenta"        # cuenta -> lucha -> fin
var _cuenta := 3.6
var _rng := RandomNumberGenerator.new()

# IA del rival
var _ia_t := 1.5
var _ia_guardia_hasta := 0.0
var _ia_meta: Dictionary = {}      # el ataque gordo para el que esta ahorrando energia (no spamea el basico)
# LECTURA DEL JUGADOR: si repites el mismo ataque, el rival se lo aprende y lo esquiva cada vez mas
const ESQUIVA_BASE := 0.2         # probabilidad de esquiva perfecta ante un ataque nuevo
const ESQUIVA_POR_REPETICION := 0.15  # +15 % por cada vez seguida que repites el mismo ataque
const ESQUIVA_MAX := 0.75         # tope: nunca lo esquiva siempre
const BLOQUEO_PROB := 0.7         # probabilidad de cubrirse con el escudo si no esquiva (bloquea mucho)
var _ultimo_ataque_jugador := ""
var _repeticiones := 0            # veces SEGUIDAS que el jugador ha usado el mismo ataque (0 = primera vez)
var _ia_basicos := 0               # basicos seguidos (como mucho 2 y vuelve a ahorrar)
var _reloj := 0.0
var _auto := false              # --autojuego: el jugador tambien lo lleva la IA (pruebas)
var _auto_t := 1.0
var _auto_guardia_hasta := 0.0
var _auto_reacciono := false
var _vida_rival := -1.0         # --vida_rival=N: el rival empieza con esa vida (pruebas)
var _fin_reloj := -1.0          # en autojuego: revancha automatica tras el ragdoll (pruebas)
var _escudo_fijo := false       # --escudo: tu escudo siempre subido (pruebas: ver la pared de hexagonos)
var _solo := -1                 # --solo=N: en autojuego usa solo el ataque N (pruebas)
var _capturas: Array = []       # --captura=4,9.5,...: segundos en los que guardar una captura

# UI
var ui: Control
var barras: Dictionary = {}   # "jugador"/"rival" -> {vida, energia, vida_lbl}
var cartas: Array = []        # Button por ataque
var cartel: Label
var subcartel: Label
var ayuda: Label
var musica: AudioStreamPlayer
var musica_victoria: AudioStreamPlayer   # musica al ganar (sin bucle)
var voz_ganaste: AudioStreamPlayer       # locutor: "You won!"
var glifos: Array = []        # Glifo por ataque
var huds: Dictionary = {}     # "jugador"/"rival" -> HUD
var chispas_total := 0        # moneda guardada (para la tienda)
var forma := 1                # forma de TU criatura (1 Pup, 2 Colt, 3 Max): sube en la escena de evolucion
var _progreso: Dictionary = {}
var chispas_lbl: Label
var chispas_icono: Control
var chispas_suelo: Array = []   # chispas 3D en la arena esperando a que las recojas
var _chispa_hover = null
var _falta_energia_t := 0.0
var glifo_escudo
var boton_escudo: Button
var _escudo_ui := false       # el boton de escudo esta pulsado
var borde: ColorRect          # resplandor en los bordes de la pantalla (aviso de esquiva)
const AJUSTES := "user://ajustes.json"
var aviso_esquiva := false     # mostrar los AVISOS visuales de esquiva (anillo + bordes). La mecanica no cambia
var boton_aviso: Button
var _lento_hasta := 0         # ms (tiempo real) hasta los que dura la camara lenta de la esquiva

# ATAQUE ESPECIAL (Terremoto): estado "especial" mientras dura; el rival se queda esperando
var especial: Dictionary = {}  # el que tienes comprado (vacio: no hay boton)
var _esp_usado := false        # uno por duelo
var _esp_t := 0.0              # segundos que le quedan
var _esp_fuerza := 0.0         # 0..1: cuanto has sacudido
var _esp_dir := 0              # sentido del ultimo movimiento vertical del raton (-1 arriba, 1 abajo)
var _esp_recorrido := 0.0      # px recorridos en ese sentido
var _esp_auto_t := 0.0         # autojuego: siguiente sacudida simulada
var _esp_anim := {}            # que hace tu criatura mientras tiembla: {"anim", "vel"} (datos_combate.gd)
var _esp_boton: Button
var _esp_panel: VBoxContainer
var _esp_barra: ProgressBar
var _esp_tiempo: ProgressBar


func _ready() -> void:
	_rng.randomize()
	base_dir = ProjectSettings.globalize_path("res://") if OS.has_feature("editor") \
		else OS.get_executable_path().get_base_dir() + "/"
	_mundo()
	var path := base_dir.path_join(CRIATURA)
	_cargar_progreso()
	luchador = String(Engine.get_meta("luchador", "lightdrog"))
	ronda = int(Engine.get_meta("torneo", -1))
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--luchador="):                 # pruebas: --luchador=skylance
			luchador = a.get_slice("=", 1)
		elif a.begins_with("--torneo="):                 # pruebas: --torneo=0 (ronda)
			ronda = int(a.get_slice("=", 1))
	torneo = DatosCombate.torneo_actual()
	ronda = clampi(ronda, -1, torneo.rivales.size() - 1)
	if ronda >= 0 and bool(torneo.get("sombrio", false)):
		_arena_sombria()
	if not DatosCombate.LUCHADORES.has(luchador):
		luchador = "lightdrog"
	var datos: Dictionary = DatosCombate.LUCHADORES[luchador]
	forma = DatosCombate.fase_de(luchador, _progreso)
	ataques = DatosCombate.ataques_de(luchador, forma)
	jugador = Luchador.new()
	jugador.nombre = DatosCombate.nombre_de(luchador, _progreso)
	jugador.poner_forma(DatosCombate.stats_de(forma, DatosCombate.es_oscuro(luchador, _progreso)))   # el Oscuro, con bonus
	jugador.position = Vector3(0, 0, -1.75)
	add_child(jugador)
	rival = Luchador.new()
	rival.nombre = "Lightdrog salvaje"
	rival.poner_forma(DatosCombate.stats(1))              # el salvaje es un Pup
	var datos_rival: Dictionary = {}
	var rv: Dictionary = {}
	if ronda >= 0:                                      # torneo: una forma Max con sus propios ataques
		rv = DatosCombate.rival_de(torneo.rivales[ronda])
		datos_rival = DatosCombate.LUCHADORES[rv.id]
		path = base_dir.path_join(rv.glb)
		rival.nombre = rv.nombre
		rival.poner_forma(rv.stats)
		ataques_rival = rv.ataques
	rival.position = Vector3(0, 0, 1.75)
	rival.rotation_degrees.y = 180.0
	rival.gain_db = -10.0
	add_child(rival)
	if not jugador.cargar(base_dir.path_join(DatosCombate.glb_de(luchador, _progreso))) or not rival.cargar(path):
		push_error("No se pudo cargar " + path)
	jugador.colorear(DatosCombate.color_de(luchador, _progreso))     # su color propio (el rival, el de siempre)
	if datos.has("escala_combate"):                     # el pez es muy largo: tamano fijo por forma en la arena
		jugador.escala = float(datos.escala_combate[forma - 1])
		if DatosCombate.es_oscuro(luchador, _progreso):
			jugador.escala = float(DatosCombate.OSCUROS[luchador].get("escala", jugador.escala))
		jugador.cuerpo.scale = Vector3.ONE * jugador.escala
	if float(rv.get("escala", 0.0)) > 0.0:
		rival.escala = rv.escala
		rival.cuerpo.scale = Vector3.ONE * rival.escala
	_id[jugador] = luchador
	jugador.guardia_aleteando = bool(datos.get("guardia_aleteando", false))
	rival.guardia_aleteando = bool(datos_rival.get("guardia_aleteando", false))
	_id[rival] = String(rv.get("id", "lightdrog"))
	_estilo_proy[jugador] = String(datos.get("proyectil", "rayo"))
	if DatosCombate.es_oscuro(luchador, _progreso):
		_estilo_proy[jugador] = String(DatosCombate.OSCUROS[luchador].get("proyectil", _estilo_proy[jugador]))
	_estilo_proy[rival] = String(rv.get("proyectil", "rayo"))
	_colocar()
	jugador.rayos.objetivo = rival      # los rayos del cielo caen encima del rival
	rival.rayos.objetivo = jugador
	_aro(jugador, AZUL)
	_aro(rival, ROJO)
	for l in [jugador, rival]:
		l.golpe.connect(_on_golpe)
		l.empieza_ataque.connect(_on_empieza_ataque)
	_leer_ajustes()
	var mios := DatosCombate.especiales_de(_progreso)
	if OS.get_cmdline_user_args().has("--terremoto"):       # pruebas: como si ya lo hubieras comprado
		mios = ["terremoto"]
	if Engine.has_meta("torneo_especial") and not OS.get_cmdline_user_args().has("--terremoto"):
		var e := String(Engine.get_meta("torneo_especial"))   # el que elegiste en la pantalla VS ("" = ninguno)
		mios = [e] if mios.has(e) else []
	if not mios.is_empty():
		especial = DatosCombate.especial(mios[0])
	_ui()
	_musica()
	for a in OS.get_cmdline_user_args():
		if a == "--sin_aviso":
			_poner_aviso(false, false)
		elif a == "--autojuego":
			_auto = true
		elif a.begins_with("--vida_rival="):
			_vida_rival = float(a.get_slice("=", 1))
		elif a == "--escudo":
			_escudo_fijo = true
		elif a.begins_with("--solo="):
			_solo = int(a.get_slice("=", 1))
		elif a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
	_empezar()


# ------------------------------------------------------------------ mundo ----
func _mundo() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color("#0b1020")
	sm.sky_horizon_color = Color("#1d2a44")
	sm.ground_bottom_color = Color("#07090f")
	sm.ground_horizon_color = Color("#1d2a44")
	sky.sky_material = sm
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#c8ccd4")
	env.ambient_light_energy = 0.55
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.fog_enabled = true
	env.fog_light_color = Color("#1d2a44")
	env.fog_density = 0.02
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)

	var sol := DirectionalLight3D.new()
	sol.rotation_degrees = Vector3(-52, -30, 0)
	sol.light_energy = 1.2
	sol.shadow_enabled = true
	add_child(sol)
	var contra := DirectionalLight3D.new()
	contra.rotation_degrees = Vector3(-18, 150, 0)
	contra.light_energy = 0.35
	contra.light_color = Color("#bfe0ff")
	add_child(contra)

	# arena: disco con un circuito electrico que late
	var suelo := MeshInstance3D.new()
	var disco := CylinderMesh.new()
	disco.top_radius = ARENA_MIN
	disco.bottom_radius = ARENA_MIN + 0.2
	disco.height = 0.12
	disco.radial_segments = 96
	suelo.mesh = disco
	suelo.position.y = -0.06
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
uniform vec3 base_col : source_color = vec3(0.09, 0.11, 0.15);
uniform vec3 linea_col : source_color = vec3(0.35, 0.82, 0.63);
uniform float radio = 4.2;
void fragment() {
	vec3 w = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float r = length(w.xz);
	float ang = atan(w.z, w.x);
	float aros = smoothstep(0.465, 0.495, abs(fract(r / 1.4) - 0.5));
	float radios = smoothstep(0.475, 0.497, abs(fract(ang * 12.0 / 6.2832) - 0.5)) * step(1.2, r);
	float pulso = 0.5 + 0.5 * sin(r * 3.0 - TIME * 2.5);
	float borde = smoothstep(radio - 0.3, radio - 0.05, r);
	float centro = (1.0 - smoothstep(0.0, 0.02, abs(w.x))) * step(r, radio - 0.6) * 0.5;
	float l = max(max(aros, radios), centro) * (0.35 + 0.65 * pulso);
	ALBEDO = mix(base_col, linea_col * 0.6, l * 0.5 + borde * 0.4);
	EMISSION = linea_col * (l * 0.9 + borde * 0.6);
	ROUGHNESS = 0.85;
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = sh
	suelo.material_override = mat
	add_child(suelo)
	_suelo = suelo
	_suelo_mat = mat

	cam = Camera3D.new()
	cam.fov = 42.0
	cam.near = 0.05
	add_child(cam)
	cam.current = true
	cam.position = Vector3(3.6, 1.7, -3.3)
	cam.look_at(Vector3(0, 0.3, 0.35))
	if OS.get_cmdline_user_args().has("--cam_rival"):      # pruebas: camara de lado mirando al rival
		cam.position = Vector3(2.6, 1.0, 1.9)
		cam.look_at(Vector3(0, 0.25, 1.6))
	_cam_base = cam.transform


## TORNEO OSCURO: la misma arena, de noche y bajo un eclipse: cielo negro y morado, circuito violeta y contraluz lila
func _arena_sombria() -> void:
	for n in get_children():
		if n is WorldEnvironment:
			var e: Environment = n.environment
			var sm: ProceduralSkyMaterial = e.sky.sky_material
			sm.sky_top_color = Color("#050208")
			sm.sky_horizon_color = Color("#1c0a30")
			sm.ground_bottom_color = Color("#030105")
			sm.ground_horizon_color = Color("#1c0a30")
			e.fog_light_color = Color("#1c0a30")
			e.ambient_light_color = Color("#cdbfe0")
			e.glow_intensity = 0.5
		elif n is DirectionalLight3D and not n.shadow_enabled:      # el contraluz
			n.light_color = Color("#a86bff")
			n.light_energy = 1.1
	_suelo_mat.set_shader_parameter("base_col", Color("#120a1c"))
	_suelo_mat.set_shader_parameter("linea_col", Color("#8a4dff"))
	# el eclipse: un disco negro con la corona encendida, al fondo
	var luna := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2.ONE * 34.0
	luna.mesh = q
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode unshaded, fog_disabled, blend_add, shadows_disabled, depth_draw_never;
void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}
void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float r = length(p), a = atan(p.y, p.x);
	float rayos = 0.75 + 0.25 * sin(a * 9.0 + TIME * 0.2) * sin(a * 5.0 - TIME * 0.13);
	float corona = smoothstep(0.31, 0.33, r) * exp(-(r - 0.33) * 7.5) * rayos;
	float filo = smoothstep(0.31, 0.325, r) * smoothstep(0.36, 0.33, r);
	ALBEDO = (vec3(0.42, 0.16, 0.95) * corona + vec3(0.95, 0.80, 1.0) * filo * 0.9) * smoothstep(1.0, 0.7, r);
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	luna.material_override = m
	luna.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	luna.position = Vector3(-48, 5.5, 0)              # la camara mira desde +X
	add_child(luna)


func _aro(l: Node3D, col: Color) -> void:
	var mi := MeshInstance3D.new()
	var t := TorusMesh.new()
	t.inner_radius = 0.62
	t.outer_radius = 0.68
	t.rings = 48
	mi.mesh = t
	mi.position.y = 0.01
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = col
	m.emission_enabled = true
	m.emission = col
	mi.material_override = m
	mi.scale = Vector3(1, 0.15, 1)
	l.add_child(mi)


# --------------------------------------------------------------------- UI ----
func _estilo(col: Color, radio := 8) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = col
	sb.set_corner_radius_all(radio)
	return sb


func _barra(col: Color, alto: int) -> ProgressBar:
	var b := ProgressBar.new()
	b.show_percentage = false
	b.custom_minimum_size = Vector2(0, alto)
	b.add_theme_stylebox_override("background", _estilo(Color(1, 1, 1, 0.08), 5))
	b.add_theme_stylebox_override("fill", _estilo(col, 5))
	b.max_value = 100
	b.value = 100
	return b


func _panel_luchador(quien: String, l, col: Color, derecha: bool) -> void:
	var p := PanelContainer.new()
	var sb := _estilo(PANEL_BG, 12)
	sb.set_content_margin_all(14)
	sb.border_color = Color(col, 0.55)
	sb.set_border_width_all(2)
	p.add_theme_stylebox_override("panel", sb)
	p.custom_minimum_size = Vector2(430, 0)
	if derecha:
		p.anchor_left = 1; p.anchor_right = 1
		p.offset_left = -18 - 430; p.offset_right = -18
	else:
		p.offset_left = 18; p.offset_right = 18 + 430
	p.offset_top = 18
	ui.add_child(p)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	p.add_child(v)
	var h := HBoxContainer.new()
	v.add_child(h)
	var n := Label.new()
	n.text = l.nombre + ("   (tú)" if quien == "jugador" else "")
	n.add_theme_font_size_override("font_size", 20)
	n.add_theme_color_override("font_color", col.lightened(0.35))
	n.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(n)
	var vl := Label.new()
	vl.add_theme_font_size_override("font_size", 16)
	h.add_child(vl)
	var vida := _barra(Color("#57d977"), 18)
	v.add_child(vida)
	var e := _barra(Color("#5bc8ff"), 8)
	v.add_child(e)
	barras[quien] = {"vida": vida, "energia": e, "lbl": vl}


func _ui() -> void:
	var capa := CanvasLayer.new()
	add_child(capa)
	ui = Control.new()
	ui.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var th := Theme.new()
	th.default_font_size = 52                    # letra minima del juego (se lee con el filtro PSP)
	th.set_font_size("font_size", "TooltipLabel", 20)     # la ayuda del raton, a tamano normal
	th.set_color("font_color", "Label", Color(0.93, 0.95, 0.98))
	ui.theme = th
	capa.add_child(ui)
	# el jugador esta a la derecha de la pantalla y el rival a la izquierda: sus HUD igual
	for quien in ["jugador", "rival"]:
		var h = Hud.new()
		var l = jugador if quien == "jugador" else rival
		h.nombre = l.nombre
		var dl: Dictionary = DatosCombate.LUCHADORES[String(_id[l])]     # el emblema de su tipo
		h.agua = not dl.electrico
		h.tierra = String(dl.get("tipo", "")) == "Tierra"
		h.fuego = String(dl.get("tipo", "")) == "Fuego"
		h.color = AZUL if quien == "jugador" else ROJO
		h.derecha = quien == "jugador"
		if h.derecha:
			h.anchor_left = 1; h.anchor_right = 1
			h.offset_left = -18 - 470; h.offset_right = -18
		else:
			h.offset_left = 18; h.offset_right = 18 + 470
		h.offset_top = 14; h.offset_bottom = 14 + 118
		ui.add_child(h)
		huds[quien] = h
	# contador de chispas (arriba, en el centro)
	var caja := HBoxContainer.new()
	caja.anchor_left = 0.5; caja.anchor_right = 0.5
	caja.offset_top = 22
	caja.grow_horizontal = Control.GROW_DIRECTION_BOTH
	caja.alignment = BoxContainer.ALIGNMENT_CENTER
	caja.add_theme_constant_override("separation", 6)
	ui.add_child(caja)
	chispas_icono = ChispaUI.new()
	chispas_icono.custom_minimum_size = Vector2(60, 60)
	chispas_icono.radio = 19.0
	caja.add_child(chispas_icono)
	chispas_lbl = Label.new()
	chispas_lbl.add_theme_font_size_override("font_size", 52)
	chispas_lbl.add_theme_color_override("font_color", Color("#ffe27a"))
	chispas_lbl.add_theme_color_override("font_outline_color", Color(0.1, 0.06, 0.0, 0.9))
	chispas_lbl.add_theme_constant_override("outline_size", 8)
	caja.add_child(chispas_lbl)
	_cargar_progreso()

	var fila := HBoxContainer.new()
	fila.add_theme_constant_override("separation", 12)
	fila.anchor_left = 0.5; fila.anchor_right = 0.5; fila.anchor_top = 1; fila.anchor_bottom = 1
	fila.offset_top = -152; fila.offset_bottom = -22
	fila.grow_horizontal = Control.GROW_DIRECTION_BOTH
	ui.add_child(fila)
	for i in ataques.size():
		var b := Button.new()
		b.custom_minimum_size = Vector2(130, 130)
		b.focus_mode = Control.FOCUS_NONE
		b.add_theme_stylebox_override("normal", _carta(Color(0.2, 0.08, 0.42, 0.92), AZUL))
		b.add_theme_stylebox_override("hover", _carta(Color(0.3, 0.14, 0.56, 0.95), ACCENT))
		b.add_theme_stylebox_override("pressed", _carta(Color(0.4, 0.2, 0.7, 0.95), ACCENT))
		b.add_theme_stylebox_override("disabled", _carta(Color(0.12, 0.05, 0.24, 0.85), Color(1, 1, 1, 0.1)))
		b.pressed.connect(func(): _jugador_ataca(i))
		fila.add_child(b)
		cartas.append(b)
		var g := Glifo.new()
		g.tipo = ataques[i].get("glifo", ataques[i].tipo)
		g.pips = ataques[i].pips
		g.tecla = str(i + 1)
		g.set_anchors_preset(Control.PRESET_FULL_RECT)
		b.add_child(g)
		glifos.append(g)
	if not especial.is_empty():                  # ATAQUE ESPECIAL comprado en la tienda: carta dorada aparte
		var ce: Color = especial.color
		_esp_boton = Button.new()
		_esp_boton.custom_minimum_size = Vector2(170, 130)
		_esp_boton.focus_mode = Control.FOCUS_NONE
		_esp_boton.add_theme_stylebox_override("normal", _carta(Color(0.2, 0.12, 0.04, 0.92), ce))
		_esp_boton.add_theme_stylebox_override("hover", _carta(Color(0.3, 0.18, 0.06, 0.95), Color("#ffe27a")))
		_esp_boton.add_theme_stylebox_override("pressed", _carta(Color(0.4, 0.24, 0.08, 0.95), Color("#ffe27a")))
		_esp_boton.add_theme_stylebox_override("disabled", _carta(Color(0.12, 0.05, 0.24, 0.85), Color(1, 1, 1, 0.1)))
		_esp_boton.add_theme_font_size_override("font_size", 52)
		_esp_boton.tooltip_text = "%s (tecla %s)" % [especial.nombre, OS.get_keycode_string(especial.tecla)]
		_esp_boton.add_theme_color_override("font_color", ce)
		_esp_boton.add_theme_color_override("font_hover_color", Color("#ffe27a"))
		_esp_boton.add_theme_color_override("font_disabled_color", Color(1, 1, 1, 0.3))
		_esp_boton.pressed.connect(_especial_empieza)
		fila.add_child(_esp_boton)

	# boton de ESCUDO (mantener = escudo; toque justo antes del golpe = esquiva perfecta)
	boton_escudo = Button.new()
	boton_escudo.focus_mode = Control.FOCUS_NONE
	boton_escudo.anchor_left = 1; boton_escudo.anchor_right = 1; boton_escudo.anchor_top = 1; boton_escudo.anchor_bottom = 1
	boton_escudo.offset_left = -40 - 150; boton_escudo.offset_right = -40
	boton_escudo.offset_top = -40 - 150; boton_escudo.offset_bottom = -40
	var redondo := func(fondo: Color, bc: Color) -> StyleBoxFlat:
		var sb := _estilo(fondo, 75)
		sb.border_color = bc
		sb.set_border_width_all(3)
		return sb
	boton_escudo.add_theme_stylebox_override("normal", redondo.call(Color(0.08, 0.14, 0.22, 0.92), AZUL))
	boton_escudo.add_theme_stylebox_override("hover", redondo.call(Color(0.1, 0.2, 0.3, 0.95), Color("#7fe8ff")))
	boton_escudo.add_theme_stylebox_override("pressed", redondo.call(Color(0.15, 0.35, 0.5, 0.95), Color("#bff3ff")))
	boton_escudo.button_down.connect(func():
		_escudo_ui = true
		_escudo_toque())
	boton_escudo.button_up.connect(func(): _escudo_ui = false)
	ui.add_child(boton_escudo)
	glifo_escudo = Glifo.new()
	glifo_escudo.tipo = "escudo"
	glifo_escudo.tecla = Ic.ESPACIO
	glifo_escudo.set_anchors_preset(Control.PRESET_FULL_RECT)
	boton_escudo.add_child(glifo_escudo)

	# resplandor de bordes: avisa de que llega un golpe y de la ventana de esquiva perfecta
	borde = ColorRect.new()
	borde.set_anchors_preset(Control.PRESET_FULL_RECT)
	borde.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var bsh := Shader.new()
	bsh.code = """
shader_type canvas_item;
uniform float k = 0.0;
uniform vec4 col : source_color = vec4(0.5, 0.9, 1.0, 1.0);
void fragment() {
	vec2 d = min(UV, 1.0 - UV);
	float e = 1.0 - smoothstep(0.0, 0.09, min(d.x, d.y * 1.6));
	COLOR = vec4(col.rgb, e * k);
}
"""
	var bm := ShaderMaterial.new()
	bm.shader = bsh
	borde.material = bm
	ui.add_child(borde)
	ui.move_child(borde, 0)

	cartel = Label.new()
	cartel.anchor_left = 0.5; cartel.anchor_right = 0.5; cartel.anchor_top = 0.36; cartel.anchor_bottom = 0.36
	cartel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	cartel.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	cartel.add_theme_font_size_override("font_size", 78)
	cartel.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	cartel.add_theme_constant_override("outline_size", 14)
	ui.add_child(cartel)
	subcartel = Label.new()
	subcartel.anchor_left = 0.5; subcartel.anchor_right = 0.5; subcartel.anchor_top = 0.36; subcartel.anchor_bottom = 0.36
	subcartel.offset_top = 100
	subcartel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	subcartel.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	subcartel.add_theme_font_size_override("font_size", 52)
	subcartel.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	subcartel.add_theme_constant_override("outline_size", 8)
	ui.add_child(subcartel)

	_esp_panel = VBoxContainer.new()
	_esp_panel.anchor_left = 0.5; _esp_panel.anchor_right = 0.5; _esp_panel.anchor_top = 0.13; _esp_panel.anchor_bottom = 0.13
	_esp_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_esp_panel.alignment = BoxContainer.ALIGNMENT_CENTER
	_esp_panel.add_theme_constant_override("separation", 10)
	_esp_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_esp_panel.visible = false
	ui.add_child(_esp_panel)
	var et := Label.new()
	et.text = "¡TERREMOTO!"
	et.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	et.add_theme_font_size_override("font_size", 64)
	et.add_theme_color_override("font_color", Color("#ffb347"))
	et.add_theme_color_override("font_outline_color", Color(0.15, 0.06, 0.0, 0.9))
	et.add_theme_constant_override("outline_size", 14)
	_esp_panel.add_child(et)
	var ei := Label.new()
	ei.text = (Ic.ARRIBA_ABAJO + "  " + Ic.RATON + "  " + Ic.ARRIBA_ABAJO)                         # mueve el raton arriba y abajo, rapido
	ei.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ei.add_theme_font_size_override("font_size", 64)
	ei.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	ei.add_theme_constant_override("outline_size", 8)
	_esp_panel.add_child(ei)
	_esp_barra = _barra(Color("#ffb347"), 26)
	_esp_barra.custom_minimum_size.x = 560
	_esp_barra.max_value = 1.0
	_esp_barra.step = 0.0
	_esp_panel.add_child(_esp_barra)
	_esp_tiempo = _barra(Color(1, 1, 1, 0.55), 6)
	_esp_tiempo.max_value = 1.0
	_esp_tiempo.step = 0.0
	_esp_panel.add_child(_esp_tiempo)

	ayuda = Label.new()
	ayuda.text = "1-4 atacar   ·   Espacio o botón de escudo: mantener = escudo, tocar justo antes del golpe = esquiva perfecta   ·   V aviso de esquiva   ·   Esc salir"
	if not especial.is_empty():
		ayuda.text = ayuda.text.replace("1-4 atacar", "1-4 atacar   ·   %s %s" % [OS.get_keycode_string(especial.tecla), especial.nombre])
	ayuda.add_theme_color_override("font_color", Color(1, 1, 1, 0.9))     # solo en el modo ayuda (F1 / ?)
	ayuda.add_theme_font_size_override("font_size", 17)
	ayuda.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	ayuda.add_theme_constant_override("outline_size", 6)
	ayuda.add_to_group("ayuda")
	ayuda.visible = false
	ayuda.ready.connect(func(): ayuda.visible = FiltroPsp.en_ayuda(ayuda))
	ayuda.anchor_left = 0.5; ayuda.anchor_right = 0.5; ayuda.anchor_top = 1; ayuda.anchor_bottom = 1
	ayuda.offset_top = -190
	ayuda.grow_horizontal = Control.GROW_DIRECTION_BOTH
	ayuda.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ui.add_child(ayuda)

	# AVISO DE ESQUIVA opcional (tecla V): sin el, la esquiva perfecta se hace a ojo, mirando al rival
	boton_aviso = Button.new()
	boton_aviso.focus_mode = Control.FOCUS_NONE
	boton_aviso.anchor_left = 0; boton_aviso.anchor_right = 0; boton_aviso.anchor_top = 1; boton_aviso.anchor_bottom = 1
	boton_aviso.offset_left = 24 + 84; boton_aviso.offset_right = 24 + 84 + 150
	boton_aviso.offset_top = -24 - 72; boton_aviso.offset_bottom = -24
	boton_aviso.add_theme_font_size_override("font_size", 52)
	boton_aviso.tooltip_text = "Avisos de esquiva perfecta (V)"
	boton_aviso.add_theme_stylebox_override("normal", _estilo(Color(0.06, 0.1, 0.16, 0.8), 10))
	boton_aviso.add_theme_stylebox_override("hover", _estilo(Color(0.1, 0.16, 0.24, 0.9), 10))
	boton_aviso.add_theme_stylebox_override("pressed", _estilo(Color(0.1, 0.16, 0.24, 0.9), 10))
	boton_aviso.pressed.connect(func(): _poner_aviso(not aviso_esquiva))
	ui.add_child(boton_aviso)
	_poner_aviso(aviso_esquiva, false)
	var b_ayuda := FiltroPsp.boton_ayuda(self)            # ? : que es cada cosa (F1)
	b_ayuda.anchor_top = 1; b_ayuda.anchor_bottom = 1
	b_ayuda.offset_left = 24; b_ayuda.offset_right = 24 + 72; b_ayuda.offset_top = -24 - 72; b_ayuda.offset_bottom = -24
	ui.add_child(b_ayuda)
	var a_aviso := FiltroPsp.texto_ayuda("Avisos de esquiva (V)", 14)
	a_aviso.anchor_top = 1; a_aviso.anchor_bottom = 1
	a_aviso.offset_left = 24 + 84; a_aviso.offset_right = 24 + 84 + 180; a_aviso.offset_top = -24 - 100; a_aviso.offset_bottom = -24 - 76
	ui.add_child(a_aviso)


func _carta(fondo: Color, borde: Color) -> StyleBoxFlat:
	var sb := _estilo(fondo, 12)
	sb.border_color = borde
	sb.set_border_width_all(2)
	sb.set_content_margin_all(10)
	return sb


func _actualizar_ui() -> void:
	for quien in ["jugador", "rival"]:
		var l = jugador if quien == "jugador" else rival
		var h = huds[quien]
		h.vida = l.vida
		h.vida_max = l.vida_max
		h.energia = l.energia
		h.energia_max = l.energia_max
	huds["jugador"].falta_energia = _falta_energia_t > 0.0
	_falta_energia_t = maxf(0.0, _falta_energia_t - get_process_delta_time())
	chispas_lbl.text = str(chispas_total)
	for i in ataques.size():
		var a: Dictionary = ataques[i]
		var b: Button = cartas[i]
		var g = glifos[i]
		g.recarga = 0.0
		g.energia_ok = jugador.energia >= DatosCombate.coste(a)
		g.activo = estado == "lucha" and jugador.puede_atacar(a)
		b.disabled = not g.activo
	if _esp_boton:
		_esp_boton.disabled = not _especial_listo()
		_esp_boton.text = "%s %s" % [especial.icono, Ic.OK if _esp_usado else OS.get_keycode_string(especial.tecla)]
	# aviso de esquiva perfecta: anillo que se cierra sobre el boton de escudo + bordes de pantalla
	var falta: float = rival.tiempo_hasta_golpe() if estado == "lucha" else INF
	var aviso := 0.0 if falta == INF else clampf(1.0 - falta / 1.2, 0.0, 1.0)
	var ventana := falta != INF and falta >= 0.0 and falta <= DatosCombate.VENTANA_PERFECTA
	if not aviso_esquiva:                           # sin avisos: la ventana sigue ahi, pero no se ve
		aviso = 0.0
		ventana = false
	glifo_escudo.aviso = aviso
	glifo_escudo.en_ventana = ventana
	glifo_escudo.pulsado = jugador.guardia
	glifo_escudo.activo = jugador.guardia or jugador.energia > jugador.COSTE_ESCUDO          # sin energia: el escudo se apaga (ni bloqueo ni esquiva)
	var bm := borde.material as ShaderMaterial
	if ventana:
		bm.set_shader_parameter("col", Color(0.5, 0.92, 1.0))
		bm.set_shader_parameter("k", 0.55 + 0.25 * sin(_reloj * 40.0))
	else:
		bm.set_shader_parameter("col", Color(1.0, 0.55, 0.3))
		bm.set_shader_parameter("k", 0.28 * aviso * aviso)


# ---------------------------------------------------------------- partida ----
func _empezar() -> void:
	for c in chispas_suelo:
		if is_instance_valid(c):
			c.queue_free()
	chispas_suelo.clear()
	if musica_victoria:
		musica_victoria.stop()
	if musica:
		musica.volume_db = -1.0
		if not musica.playing:
			musica.play()
	jugador.reiniciar()
	rival.reiniciar()
	for l in [jugador, rival]:
		_quitar_proyectil(l, false)
		_parar_embestida(l)
		_pose.erase(l)
		l.baile.transform = Transform3D.IDENTITY
		l.position.z = _casa.get(l, l.position.z)
	if _vida_rival > 0.0:
		rival.vida = _vida_rival
	estado = "cuenta"
	_cuenta = 3.6
	_ia_t = 1.8
	subcartel.text = ""
	_esp_usado = false
	_esp_panel.visible = false
	if ronda >= 0:
		subcartel.text = (Ic.DUELO + "  %d / %d") % [ronda + 1, torneo.rivales.size()]   # la ronda del torneo


func _texto_flotante(l: Node3D, texto: String, col: Color, grande := false) -> void:
	var t := Label3D.new()
	t.text = texto
	t.modulate = col
	t.outline_modulate = Color(0, 0, 0, 0.85)
	t.outline_size = 14
	t.font_size = 96 if grande else 64
	t.pixel_size = 0.0035
	t.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	t.no_depth_test = true
	add_child(t)
	t.global_position = l.global_position + Vector3(_rng.randf_range(-0.2, 0.2), 1.05, 0)
	var tw := create_tween().set_parallel(true)
	tw.tween_property(t, "global_position:y", t.global_position.y + 0.55, 0.9).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.tween_property(t, "modulate:a", 0.0, 0.45).set_delay(0.5)
	tw.chain().tween_callback(t.queue_free)


func _on_empieza_ataque(quien, atk: Dictionary) -> void:
	_embestir(quien, atk)                         # su coreografia (los de distancia tambien se mueven)
	_sonido_carga(quien, atk)
	if quien == jugador:
		_ia_reacciona(atk)


func _on_golpe(quien, atk: Dictionary) -> void:
	if estado != "lucha":
		return
	var objetivo = rival if quien == jugador else jugador
	var r: Array = objetivo.recibir(atk.dano * quien.fuerza)
	_efecto_golpe(quien, objetivo, atk, r[0])
	_sonido_golpe(quien, atk, r[0])
	if r[0] != "esquiva":
		_retroceso(objetivo, {"bloqueo": 0.35, "rotura": 1.2}.get(r[0], 0.7 + atk.dano / 34.0 * 0.5))
	if (r[0] == "golpe" or r[0] == "rotura") and not objetivo.muerto:
		# REGLA DE ORO (NOTAS_DISENO.md): el golpeado no se recupera antes de que el atacante
		# termine su ataque y vuelva a su sitio.
		objetivo.aturdir(maxf(quien.tiempo_hasta_libre() + 0.1, 0.6))
	match r[0]:
		"esquiva":
			pass                                   # ya lo anuncia la esquiva perfecta
		"bloqueo":
			_texto_flotante(objetivo, "Bloqueo  -%d" % int(r[1]), Color("#7fc8ff"))
			_temblor = 0.12
		"rotura":
			_texto_flotante(objetivo, "¡GUARDIA ROTA!  -%d" % int(r[1]), Color("#ff7a5a"), true)
			_temblor = 0.4
			if objetivo == jugador:
				_falta_energia_t = 1.0
		_:
			var critico: bool = atk.dano >= 20.0
			_texto_flotante(objetivo, "-%d" % int(r[1]), Color("#ffd24d") if critico else Color.WHITE, critico)
			_temblor = 0.35 if critico else 0.2
	if objetivo == rival and r[0] != "esquiva":
		_soltar_chispas(1 if r[0] == "bloqueo" else 2 + int(float(r[1]) / 6.0))
	if objetivo.muerto:
		if objetivo == rival:
			_soltar_chispas(30, 1.4)
		_fin(quien)


func _fin(ganador_l) -> void:
	print("[duelo] gana %s tras %.1f s de lucha" % [ganador_l.nombre, _reloj - _inicio_lucha])
	estado = "fin"
	_fin_reloj = -1.0
	Engine.time_scale = 1.0
	# PRIMERO SE CAE el derrotado (se tambalea y se derrumba): la musica baja y nadie celebra todavia.
	# Cuando ya esta en el suelo, una pausa y entonces el «You won!», la musica y la celebracion.
	var perdedor = rival if ganador_l == jugador else jugador
	var caida: float = perdedor.duracion("defeat") if perdedor.ap and perdedor.ap.has_animation("defeat") else 1.6
	if musica:
		create_tween().tween_property(musica, "volume_db", -16.0, 1.0)
	get_tree().create_timer(caida + 0.9).timeout.connect(_celebrar.bind(ganador_l))


func _celebrar(ganador_l) -> void:
	if estado != "fin":
		return
	_fin_reloj = _reloj
	if ganador_l == jugador and musica_victoria:
		# GANAMOS: corta la musica de combate, el locutor grita "You won!" y entra la musica de victoria
		var tw := create_tween()
		tw.tween_property(musica, "volume_db", -40.0, 0.45)
		tw.tween_callback(musica.stop)
		if voz_ganaste:
			voz_ganaste.play()
		get_tree().create_timer(0.9).timeout.connect(func():
			if estado == "fin":
				musica_victoria.play())
	elif musica:
		create_tween().tween_property(musica, "volume_db", -10.0, 1.2)
	ganador_l.celebrar()
	if ronda >= 0:
		_torneo_resultado(ganador_l == jugador)
		return
	_guardar_progreso()
	var probar := OS.get_cmdline_user_args().has("--probar_evolucion")
	if ganador_l == jugador and forma < DatosCombate.LUCHADORES[luchador].glb.size() and (not _auto or probar):
		get_tree().create_timer(7.5).timeout.connect(_algo_ocurre)
	elif not _auto or OS.get_cmdline_user_args().has("--probar_base"):
		get_tree().create_timer(10.0).timeout.connect(_volver_base)     # el juego sigue unos segundos y volvemos solos
	if ganador_l == jugador:
		cartel.text = "¡VICTORIA!"
		cartel.add_theme_color_override("font_color", ACCENT)
	else:
		cartel.text = "DERROTA"
		cartel.add_theme_color_override("font_color", ROJO)
	cartel.scale = Vector2(0.6, 0.6)
	cartel.pivot_offset = cartel.size * 0.5
	create_tween().tween_property(cartel, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	subcartel.text = (Ic.SIGUIENTE + " MAPA") if String(Engine.get_meta("volver_a", "")) == "res://mapa.tscn" else (Ic.SIGUIENTE + " BESTIARIO")


func _jugador_ataca(i: int) -> void:
	if estado == "lucha" and not jugador.atacar(ataques[i]) and jugador.energia < DatosCombate.coste(ataques[i]):
		_falta_energia_t = 0.5


# --------------------------------------------------------------------- IA ----
func _ia_reacciona(atk: Dictionary) -> void:
	if OS.get_cmdline_user_args().has("--rival_quieto"):   # pruebas
		return
	# OJO: aunque ahora este atacando, decide ya; al llegar el golpe solo reacciona si para entonces esta libre
	if rival.muerto:
		return
	var t_golpe: float = jugador.tiempo_golpe(atk.anim) / jugador.velocidad(atk)   # en segundos reales
	var clave := str(atk.get("nombre", atk.anim))
	if clave == _ultimo_ataque_jugador:
		_repeticiones += 1
	else:
		_ultimo_ataque_jugador = clave
		_repeticiones = 0
	var p_esquiva := minf(ESQUIVA_MAX, ESQUIVA_BASE + ESQUIVA_POR_REPETICION * _repeticiones)
	var dado := _rng.randf()
	if dado < p_esquiva:
		# esquiva perfecta justo antes de que llegue el golpe
		get_tree().create_timer(max(0.05, t_golpe - _rng.randf_range(0.06, 0.22))).timeout.connect(func():
			if estado == "lucha" and not rival.ocupado and rival.esquiva_perfecta():
				_texto_flotante(rival, "Esquiva perfecta", Color("#bfe8ff")))
	elif dado < p_esquiva + BLOQUEO_PROB and rival.energia > 16.0 \
			and (float(atk.dano) >= 20.0 or rival.energia >= 0.25 * rival.energia_max):
		# el escudo (16 de energia como minimo): siempre vale para golpes gordos; para los flojos, si le
		# queda al menos un 25 % de energia
		# el escudo tarda en salir (ESCUDO_ARRANQUE): se pone en pose con tiempo
		get_tree().create_timer(max(0.05, t_golpe - 0.45 - rival.ESCUDO_ARRANQUE)).timeout.connect(func():
			_ia_guardia_hasta = _reloj + 0.7 + rival.ESCUDO_ARRANQUE)


func _ia(delta: float) -> void:
	if OS.get_cmdline_user_args().has("--rival_quieto"):   # pruebas
		return
	rival.poner_guardia(_reloj < _ia_guardia_hasta)
	if rival.guardia:
		return
	_ia_t -= delta
	if _ia_t > 0.0 or rival.ocupado:
		return
	_ia_t = _rng.randf_range(0.5, 1.3)
	# META: elige un ataque potente y ahorra energia para el. Mientras ahorra, el basico solo
	# de vez en cuando (y nunca mas de 2 seguidos): asi no spamea el ataque 1 sin energia.
	var gordos: Array = ataques_rival.filter(func(a): return a.tipo != "basico")
	if _ia_meta.is_empty() and not gordos.is_empty():
		var r := _rng.randf()                               # fuerte 45 % · distancia 30 % · rapido 25 %
		var tipo := "fuerte" if r < 0.45 else ("distancia" if r < 0.75 else "rapido")
		for a in gordos:
			if a.tipo == tipo:
				_ia_meta = a
		if _ia_meta.is_empty():
			_ia_meta = gordos[-1]
	if not _ia_meta.is_empty() and rival.puede_atacar(_ia_meta):
		rival.atacar(_ia_meta)
		_ia_meta = {}
		_ia_basicos = 0
		return
	# otro ataque gordo que ya pueda pagar, solo con la barra casi llena (no tira la recarga ni roba la meta)
	var pagables: Array = gordos.filter(func(a): return rival.puede_atacar(a))
	if not pagables.is_empty() and rival.energia >= 0.9 * rival.energia_max:
		rival.atacar(pagables[_rng.randi() % pagables.size()])
		_ia_basicos = 0
		return
	# el basico: como mucho UNO entre dos ataques gordos (con la energia escasa, si no, nunca junta para la meta)
	for a in ataques_rival:
		if a.tipo == "basico" and rival.puede_atacar(a) and _ia_basicos < 1 and _rng.randf() < 0.3:
			rival.atacar(a)
			_ia_basicos += 1
			return
	_ia_t = _rng.randf_range(0.8, 1.6)                          # ahorrando: piensa un poco mas despacio


# ------------------------------------------------------------------- bucle ----
func _process(delta: float) -> void:
	_reloj += delta
	match estado:
		"cuenta":
			_cuenta -= delta
			if _cuenta > 0.6:
				cartel.text = str(ceili(_cuenta - 0.6))
				cartel.add_theme_color_override("font_color", Color.WHITE)
			elif _cuenta > 0.0:
				cartel.text = "¡A LUCHAR!"
				cartel.add_theme_color_override("font_color", ACCENT)
			else:
				cartel.text = ""
				if ronda >= 0:
					subcartel.text = ""          # el rotulo de la ronda, solo en la cuenta atras: no tapa la pelea
				estado = "lucha"
				_inicio_lucha = _reloj
		"lucha":
			var quiere := Input.is_key_pressed(KEY_SPACE) or _escudo_ui or _escudo_fijo or _reloj < _auto_guardia_hasta
			if quiere:
				_escudo_hasta = _reloj + ESCUDO_RETARDO
			# al soltar, el escudo aguanta un momento mas (sigue cubriendo y gastando energia)
			jugador.poner_guardia(quiere or (jugador.guardia and _reloj < _escudo_hasta))
			if jugador.guardia:
				# con el escudo subido (y un rato despues de bajarlo) no hay esquiva perfecta:
				# asi no compensa ir aporreando el escudo para forzarla
				_sin_esquiva_hasta = _reloj + BLOQUEO_ESQUIVA
			_ia(delta)
			if _auto:
				var falta: float = rival.tiempo_hasta_golpe()
				if falta == INF:
					_auto_reacciono = false
				elif not _auto_reacciono and falta < 0.5:
					_auto_reacciono = true
					if _rng.randf() < 0.5:
						var espera := maxf(0.0, falta - _rng.randf_range(0.08, 0.2))
						get_tree().create_timer(espera).timeout.connect(func():
							if jugador.esquiva_perfecta():
								_esquiva_perfecta_fx())
					else:
						_auto_guardia_hasta = _reloj + falta + 0.4
				_auto_t -= delta
				if _auto_t <= 0.0 and _especial_listo() and _rng.randf() < 0.3:
					_auto_t = 1.0
					_especial_empieza()
				elif _auto_t <= 0.0:
					_auto_t = _rng.randf_range(0.6, 1.6)
					var ops: Array = []
					for i in ataques.size():
						if jugador.puede_atacar(ataques[i]):
							ops.append(i)
					if _solo >= 0:
						ops = [_solo] if jugador.puede_atacar(ataques[_solo]) else []
					if not ops.is_empty():
						_jugador_ataca(ops[-1] if _rng.randf() < 0.5 else ops[_rng.randi() % ops.size()])
	if estado == "especial":
		_especial_tick(delta)
	_camara_lenta()
	_recoger_bajo_raton()
	if _auto:
		for c in chispas_suelo.duplicate():
			if is_instance_valid(c) and c.en_suelo and c._t > 1.5:
				_recoger(c)
				break
	if _auto and estado == "fin" and _fin_reloj >= 0.0 and _reloj - _fin_reloj > 8.5:
		_fin_reloj = -1.0
		_empezar()                 # revancha automatica (despues de que el perdedor quede en ragdoll)
		cartel.text = ""
	_tick_ataques(delta)
	# temblor de camara
	_temblor = max(0.0, _temblor - delta)
	var k := _temblor * 0.12
	_camara_viva(delta)
	cam.transform = _cam_base
	if k > 0.0:
		cam.position += Vector3(_rng.randf_range(-k, k), _rng.randf_range(-k, k), 0)
	_actualizar_ui()
	if not _capturas.is_empty() and _reloj >= _capturas[0]:
		var dir := base_dir.path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("combate_%05.1f.png" % _capturas[0]))
		_capturas.pop_front()


func _unhandled_key_input(event: InputEvent) -> void:
	var k := event as InputEventKey
	if k == null or not k.pressed or k.echo:
		return
	if k.keycode == KEY_ESCAPE:
		_volver_base()
		return
	if k.keycode == KEY_V:
		_poner_aviso(not aviso_esquiva)
		return
	if estado != "lucha":
		return
	if not especial.is_empty() and k.keycode == especial.tecla:
		_especial_empieza()
		return
	for i in ataques.size():
		if k.keycode == ataques[i].tecla:
			_jugador_ataca(i)
			return
	if k.keycode == KEY_SPACE:
		_escudo_toque()


## Toque de escudo (tecla o boton): en la ventana justa es esquiva perfecta; si no, se levanta el escudo
func _escudo_toque() -> void:
	if estado != "lucha":
		return
	var falta: float = rival.tiempo_hasta_golpe()
	if _reloj < _sin_esquiva_hasta:
		return                                  # venia de usar el escudo (o de fallar): solo se cubre
	if falta < 0.0 or falta > DatosCombate.VENTANA_PERFECTA:
		_sin_esquiva_hasta = _reloj + BLOQUEO_ESQUIVA   # toque fuera de tiempo: penaliza el spam
	if falta >= 0.0 and falta <= DatosCombate.VENTANA_PERFECTA:
		if jugador.esquiva_perfecta():
			_esquiva_perfecta_fx()
		elif jugador.energia < jugador.COSTE_ESQUIVA:
			_falta_energia_t = 0.6
			_texto_flotante(jugador, "Sin energía", Color("#ff9a7a"))
	elif jugador.energia <= jugador.COSTE_ESCUDO:
		_falta_energia_t = 0.6
		_texto_flotante(jugador, "Sin energía para el escudo", Color("#ff9a7a"))


func _esquiva_perfecta_fx() -> void:
	# aviso centrado en pantalla (crece y se desvanece)
	var l := Label.new()
	l.text = "ESQUIVA PERFECTA"
	l.add_theme_font_size_override("font_size", 54)
	l.add_theme_color_override("font_color", Color("#9ff0ff"))
	l.add_theme_color_override("font_outline_color", Color(0.02, 0.1, 0.2, 0.9))
	l.add_theme_constant_override("outline_size", 12)
	l.anchor_left = 0.5; l.anchor_right = 0.5; l.anchor_top = 0.24; l.anchor_bottom = 0.24
	l.grow_horizontal = Control.GROW_DIRECTION_BOTH
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.pivot_offset = Vector2(260, 35)
	ui.add_child(l)
	l.scale = Vector2(0.6, 0.6)
	var tw := create_tween().set_ignore_time_scale(true)
	tw.tween_property(l, "scale", Vector2.ONE, 0.18).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_interval(0.45)
	tw.tween_property(l, "modulate:a", 0.0, 0.35)
	tw.tween_callback(l.queue_free)


func _mp3(nombre: String, bucle: bool, db: float) -> AudioStreamPlayer:
	var path := base_dir.path_join("musica/" + nombre)
	if not FileAccess.file_exists(path):
		return null
	var st := AudioStreamMP3.new()
	st.data = FileAccess.get_file_as_bytes(path)
	st.loop = bucle
	var pl := AudioStreamPlayer.new()
	pl.stream = st
	pl.volume_db = db
	add_child(pl)
	return pl


## De momento todas las batallas suenan con el tema principal (Jungle Battle).
## Pon "" para volver a la musica por lugar del mapa / ronda del torneo.
const TEMA_UNICO := "jungla.mp3"


func _musica() -> void:
	musica_victoria = _mp3("victoria.mp3", false, -1.0)
	voz_ganaste = _mp3("you_won.mp3", false, 2.0)
	var tema := "combate.mp3"
	if Engine.has_meta("musica_combate"):              # el lugar del mapa pide su tema (el Puerto de Nueva York: el del menu)
		tema = String(Engine.get_meta("musica_combate"))
	if ronda >= 0:                                       # torneo: cada ronda con su tema
		tema = String(torneo.rivales[ronda].get("musica", tema))
	if TEMA_UNICO != "":                                 # de momento: todas las batallas con el tema principal
		tema = TEMA_UNICO
	if Engine.has_meta("torneo_musica"):                 # la que elegiste en la pantalla VS (torneo o duelo del mapa)
		tema = String(Engine.get_meta("torneo_musica"))
	var path := base_dir.path_join("musica/" + tema)
	if not FileAccess.file_exists(path):
		path = base_dir.path_join("musica/combate.mp3")
	if not FileAccess.file_exists(path):
		return
	var st := AudioStreamMP3.new()
	st.data = FileAccess.get_file_as_bytes(path)
	st.loop = true
	musica = AudioStreamPlayer.new()
	musica.stream = st
	musica.volume_db = -1.0
	add_child(musica)
	musica.play()
	print("[duelo] musica: %s" % path.get_file())


## Sin camara lenta (decision de diseno): el tiempo siempre va a velocidad normal.
func _camara_lenta() -> void:
	Engine.time_scale = 1.0


# ---------------------------------------------------------------- chispas ----
## El rival suelta CHISPAS 3D: salen disparadas de su cuerpo, rebotan y se quedan flotando en la arena
## hasta que el jugador las recoge haciendo clic (durante o despues del combate).
## 'valor' es el total; se reparte en cristales (los grandes valen mas).
func _soltar_chispas(valor: int, fuerza := 1.0) -> void:
	var desde: Vector3 = rival.global_position + Vector3(0, 0.55, 0)
	var resto := valor
	while resto > 0:
		var v := 1
		if resto >= 6 and randf() < 0.5:
			v = 3
		elif resto >= 3 and randf() < 0.5:
			v = 2
		v = mini(v, resto)
		resto -= v
		var c = Chispa3D.new()
		c.valor = v
		add_child(c)
		c.lanzar(desde, fuerza)
		chispas_suelo.append(c)
	jugador._sfx("chispazo_suave", -14.0)


## Chispa 3D bajo el raton (la mas cercana en pantalla, con margen generoso para que sea facil)
func _chispa_en(pos_pantalla: Vector2):
	var mejor = null
	var dmin := 46.0
	for c in chispas_suelo:
		if not is_instance_valid(c) or c.recogida:
			continue
		if cam.is_position_behind(c.global_position):
			continue
		var d := cam.unproject_position(c.global_position).distance_to(pos_pantalla)
		if d < dmin:
			dmin = d
			mejor = c
	return mejor


func _recoger(c) -> void:
	var origen := cam.unproject_position(c.global_position)
	var v: int = c.recoger()
	chispas_suelo.erase(c)
	if v > 0:
		jugador._sfx("chispa_idle", -10.0)
		_volar_al_contador(origen, v)


## Una chispita de interfaz vuela del punto de la pantalla al contador y suma 'valor'
func _volar_al_contador(origen: Vector2, valor: int) -> void:
	var destino := chispas_icono.global_position + chispas_icono.size * 0.5
	var c = ChispaUI.new()
	c.size = Vector2(34, 34)
	c.radio = 9.0 + 2.0 * valor
	c.position = origen - c.size * 0.5
	ui.add_child(c)
	var tw := create_tween()
	tw.tween_property(c, "position", origen - c.size * 0.5 + Vector2(0, -40), 0.12).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.tween_property(c, "position", destino - c.size * 0.5, 0.45).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
	tw.tween_callback(func():
		chispas_total += valor
		chispas_icono.scale = Vector2(1.35, 1.35)
		create_tween().tween_property(chispas_icono, "scale", Vector2.ONE, 0.15)
		_guardar_progreso()
		c.queue_free())


## Las chispas se recogen solo con pasar el raton por encima (tambien si la chispa pasa bajo el raton quieto)
func _recoger_bajo_raton() -> void:
	var c = _chispa_en(get_viewport().get_mouse_position())
	while c:
		_recoger(c)
		c = _chispa_en(get_viewport().get_mouse_position())


func _cargar_progreso() -> void:
	if FileAccess.file_exists(PROGRESO):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if d is Dictionary:
			_progreso = d
			chispas_total = int(d.get("chispas", 0))


func _guardar_progreso() -> void:
	_progreso["chispas"] = chispas_total                 # conserva el resto (p. ej. "evolucionado")
	var f := FileAccess.open(PROGRESO, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(_progreso))


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST or what == NOTIFICATION_PREDELETE:
		_guardar_progreso()


## Tras ganar el primer combate: aviso misterioso, fundido y escena de evolucion
func _algo_ocurre() -> void:
	if estado != "fin":
		return
	estado = "evolucion"
	cartel.text = "Algo está ocurriendo..."
	cartel.add_theme_color_override("font_color", Color("#9ff0ff"))
	cartel.add_theme_font_size_override("font_size", 56)
	subcartel.text = ""
	var negro := ColorRect.new()
	negro.set_anchors_preset(Control.PRESET_FULL_RECT)
	negro.color = Color(0, 0, 0, 0)
	negro.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui.add_child(negro)
	ui.move_child(negro, ui.get_child_count() - 2)          # por debajo del cartel
	var tw := create_tween()
	tw.tween_interval(1.6)
	tw.tween_property(negro, "color:a", 1.0, 1.4)
	if musica_victoria:
		tw.parallel().tween_property(musica_victoria, "volume_db", -40.0, 1.4)
	tw.tween_callback(func(): get_tree().change_scene_to_file("res://evolucion.tscn"))


## Hasta donde llega la malla de un luchador a lo largo de Z (en su espacio: +Z es hacia donde mira)
func _extension_z(l) -> Vector2:
	var inv: Transform3D = l.global_transform.affine_inverse()
	var mn := INF
	var mx := -INF
	for m in l.model.find_children("*", "MeshInstance3D", true, false):
		var b: AABB = inv * m.global_transform * m.get_aabb()
		mn = minf(mn, b.position.z)
		mx = maxf(mx, b.end.z)
	return Vector2(mn, mx) if mx > mn else Vector2(-0.8, 0.8)


func _altura(l) -> float:
	var inv: Transform3D = l.global_transform.affine_inverse()
	var mx := 0.0
	for m in l.model.find_children("*", "MeshInstance3D", true, false):
		mx = maxf(mx, (inv * m.global_transform * m.get_aabb()).end.y)
	return mx if mx > 0.05 else 1.0


## Coloca a los luchadores segun su tamano (los grandes se echan atras para no atravesarse), agranda la arena
## para que quepan enteros y coloca la camara (_camara_viva)
func _colocar() -> void:
	var ej := _extension_z(jugador)
	var er := _extension_z(rival)
	jugador.position.z = -maxf(SEPARACION_MIN, HUECO + ej.y)
	rival.position.z = maxf(SEPARACION_MIN, HUECO + er.y)
	var atras_j: float = -jugador.position.z - ej.x            # hasta donde llega la cola de cada uno
	var atras_r: float = rival.position.z - er.x
	var radio := maxf(ARENA_MIN, maxf(atras_j, atras_r) + 0.5)
	var disco := _suelo.mesh as CylinderMesh
	disco.top_radius = radio
	disco.bottom_radius = radio + 0.2
	_suelo_mat.set_shader_parameter("radio", radio)
	_casa = {jugador: jugador.position.z, rival: rival.position.z}
	_frente = {jugador: ej.y, rival: er.y}
	_alto = {jugador: _altura(jugador), rival: _altura(rival)}
	for l in [jugador, rival]:                                 # los de agua van mojados: les caen gotas
		if Proyectil.es_agua(String(_estilo_proy.get(l, ""))) and not l.has_node("Goteo"):
			var g := Agua.goteo(Proyectil.tinte_agua(String(_estilo_proy[l])), Vector3(0.12 * _alto[l], 0.10 * _alto[l], 0.55 * _frente[l]))
			g.name = "Goteo"
			g.position.y = _alto[l] * 0.45
			l.add_child(g)
	if OS.get_cmdline_user_args().has("--cam_rival"):
		return
	_atras = {jugador: -ej.x, rival: -er.x}
	_cam_viva = {}
	_camara_viva(0.0)
	print("[duelo] colocados: jugador z %.2f  rival z %.2f  arena %.2f  camara a %.2f m" % [jugador.position.z, rival.position.z, radio, float(_cam_viva.dist)])


## CAMARA VIVA, de lado (tu a la derecha, el rival a la izquierda, como sus paneles): va pegada a la accion.
## Encuadra los CUERPOS, no las colas (las de los Max se salen un poco por los bordes), y cada fotograma se acerca o se
## aleja con ellos: cuando uno embiste y llega al rival, la camara entra con el. Se aleja mas deprisa de lo que se
## acerca, para que nadie se salga de cuadro en un salto.
const CAM_ELEV := 10.0            # grados sobre el suelo: baja, a la altura de los luchadores
const CAM_COLA := 0.35            # cuanto se ve por detras de cada uno (fraccion de lo que mide de la cadera a la cola)
const CAM_ANCHO := 0.90           # parte del ancho de la pantalla que llenan entre los dos
const CAM_ALTO := 0.56            # parte del alto (arriba esta el marcador y abajo los ataques)
var _atras: Dictionary = {}       # luchador -> metros desde su sitio hasta la punta de la cola
var _huesos_cam: Dictionary = {}  # luchador -> [[esqueleto, hueso], ...]
var _cam_viva: Dictionary = {}    # {"mira": Vector3, "dist": float} suavizados


## Hasta donde sube AHORA el cuerpo (los saltos que van dentro de la animacion): el hueso mas alto, sin contar la cola
func _altura_huesos(l) -> float:
	if not _huesos_cam.has(l):
		var lista: Array = []
		for e in l.model.find_children("*", "Skeleton3D", true, false):
			for i in (e as Skeleton3D).get_bone_count():
				if not String((e as Skeleton3D).get_bone_name(i)).to_lower().contains("tail"):
					lista.append([e, i])
		_huesos_cam[l] = lista
	var y := 0.0
	for h in _huesos_cam[l]:
		if is_instance_valid(h[0]):
			var e: Skeleton3D = h[0]
			y = maxf(y, (e.global_transform * e.get_bone_global_pose(h[1])).origin.y)
	return minf(y + 0.12 * float(_alto[l]), float(_alto[l]) * 2.4)


func _camara_viva(delta: float) -> void:
	if not _atras.has(jugador) or not is_instance_valid(jugador) or not is_instance_valid(rival):
		return
	var z0 := INF
	var z1 := -INF
	var techo := 0.0
	for l in [jugador, rival]:
		var c: Vector3 = l.cuerpo.global_position
		var s := _sentido(l)
		var morro: float = c.z + s * float(_frente[l])
		var cola: float = c.z - s * float(_atras[l]) * CAM_COLA
		z0 = minf(z0, minf(morro, cola))
		z1 = maxf(z1, maxf(morro, cola))
		techo = maxf(techo, maxf(maxf(c.y, 0.0) + float(_alto[l]), _altura_huesos(l)))
	var pant := get_viewport().get_visible_rect().size
	var tan_v := tan(deg_to_rad(cam.fov * 0.5))
	var tan_h := tan_v * pant.x / maxf(pant.y, 1.0)
	var dist := maxf((z1 - z0) * 0.5 / (CAM_ANCHO * tan_h), techo * 0.5 / (CAM_ALTO * tan_v)) + 0.4
	var mira := Vector3(0, techo * 0.46, (z0 + z1) * 0.5)
	if _cam_viva.is_empty():
		_cam_viva = {"mira": mira, "dist": dist}
	else:
		var d0: float = _cam_viva.dist
		_cam_viva.dist = lerpf(d0, dist, 1.0 - exp(-delta * (6.5 if dist > d0 else 2.8)))
		_cam_viva.mira = (_cam_viva.mira as Vector3).lerp(mira, 1.0 - exp(-delta * 4.5))
	var elev := deg_to_rad(CAM_ELEV)
	var en: Vector3 = _cam_viva.mira
	var t := Transform3D(Basis.IDENTITY, en + Vector3(cos(elev), sin(elev), 0) * float(_cam_viva.dist))
	_cam_base = t.looking_at(en)
	cam.transform = _cam_base


# ------------------------------------------------------ ataques que llegan ----
func _otro(l):
	return rival if l == jugador else jugador


func _sentido(l) -> float:
	return 1.0 if l == jugador else -1.0      # hacia donde mira (el jugador esta en -z y mira a +z)


func _tamano(l) -> float:
	return clampf(float(_alto.get(l, 1.0)) * 0.9, 0.7, 2.4)


## ATAQUE: cada uno es una pequena COREOGRAFIA (saltos, giros, estirones) que acaba tocando al rival JUSTO
## en el instante del golpe. Los de distancia no se acercan: saltan atras, apuntan y les empuja el disparo.
func _embestir(quien, atk: Dictionary) -> void:
	if not _casa.has(quien):
		return
	var otro = _otro(quien)
	var hueco := 0.0
	if atk.tipo != "distancia":
		hueco = absf(otro.position.z - _casa[quien]) - _frente[quien] - _frente[otro] - MARGEN_CONTACTO
		if not otro.ataque.is_empty() and otro.ataque.tipo != "distancia":
			hueco *= 0.5                         # los dos embisten a la vez: se encuentran en medio
		hueco = maxf(hueco, 0.0)
	var pasos := _pasos_ataque(quien, atk)
	# los pasos duran justo lo que tarda el ataque en conectar (asi el contacto cae en el golpe)
	var total := 0.0
	for p in pasos:
		total += float(p.d)
	var t := DatosCombate.golpe_en(atk)
	for p in pasos:
		p.d = float(p.d) * t / maxf(total, 0.01)
	_embestida[quien] = {"tw": _coreografia(quien, pasos, hueco), "vuelta": false}
	if String(_id.get(quien, "")) == "skylance" and atk.tipo == "fuerte":
		_remolino_fx(quien, pasos[0].d, pasos[1].d)


func _parar_embestida(l) -> void:
	if _embestida.has(l) and _embestida[l].tw:
		_embestida[l].tw.kill()
	_embestida.erase(l)


## Vuelve a su sitio (tras conectar, o si le interrumpen el ataque): un saltito atras y aterriza mullido
func _volver(l, espera := 0.0) -> void:
	if not _casa.has(l) or l.muerto or (absf(l.position.z - _casa[l]) < 0.01 and _en_reposo(l)):
		return
	var dur := clampf(l.tiempo_hasta_libre() * 0.8, 0.3, 0.9)
	var lejos: bool = absf(l.position.z - _casa[l]) > 0.4
	var pasos: Array = [{"d": espera}] if espera > 0.0 else []
	pasos.append_array([
		{"d": dur * 0.72, "z": 0.0, "pos": Vector3.ZERO, "rot": Vector3.ZERO, "esc": Vector3(0.94, 1.08, 0.94),
			"arco": 0.22 if lejos else 0.06, "curva": "inout", "cz": "out"},
		{"d": dur * 0.1, "esc": Vector3(1.14, 0.84, 1.14), "curva": "out"},          # aterriza y se aplasta
		{"d": dur * 0.18, "esc": Vector3.ONE, "curva": "out"},
	])
	_embestida[l] = {"tw": _coreografia(l, pasos, 0.0), "vuelta": true}


## Encaja un golpe: el impacto le echa atras (cabeza arriba, se aplasta) y se recompone
func _retroceso(l, fuerza: float) -> void:
	if not _casa.has(l):
		return
	var pasos := [
		{"d": 0.09, "pos": Vector3(0, 0.06 * fuerza, -0.32 * fuerza), "rot": Vector3(-0.32 * fuerza, 0, 0.14 * fuerza),
			"esc": Vector3(1.1, 0.88, 1.1), "curva": "out"},
		{"d": 0.55, "z": 0.0, "pos": Vector3.ZERO, "rot": Vector3.ZERO, "esc": Vector3.ONE, "curva": "inout"},
	]
	_embestida[l] = {"tw": _coreografia(l, pasos, 0.0), "vuelta": true}


# -------------------------------------------------- coreografias de ataque ----
## PASOS de cada ataque, por criatura y tipo. Cada paso lleva al luchador hasta esta pose en "d" segundos:
##   z: fraccion del hueco hasta el rival (1 = le toca)   zm: metros extra hacia delante (negativo: atras)
##   pos: desplazamiento del cuerpo (x lado, y altura, z delante)   rot: giro (x morro abajo, y vuelta, z alabeo)
##   esc: estiron / aplaston   arco: salto (altura extra en mitad del paso)   temblor: vibracion
##   curva / cz: suavizado del cuerpo / del avance ("lin", "in", "out", "inout")
## pos, zm, arco y temblor van en "tamanos" de la criatura (los Max saltan mas alto que los Pup).
## Las duraciones se reescalan para que el ultimo paso acabe JUSTO al conectar (datos_combate.gd TIPOS).
const APLASTA := Vector3(1.18, 0.8, 1.18)
const ESTIRA := Vector3(0.9, 1.16, 0.9)

func _pasos_ataque(l, atk: Dictionary) -> Array:
	var V := Vector3.ZERO
	if atk.anim == "ataque_mazazo":                 # Mazazo de cola: se acerca, da media vuelta y la maza cae encima del rival
		return [
			{"d": 0.25, "esc": APLASTA, "rot": Vector3(0.1, 0, 0), "curva": "out"},
			{"d": 0.5, "z": 0.55, "esc": ESTIRA, "rot": Vector3(0, PI * 0.45, 0), "arco": 0.2, "curva": "inout", "cz": "lin"},
			{"d": 0.5, "z": 1.0, "zm": 0.25, "esc": Vector3.ONE, "rot": Vector3(0, PI, 0), "curva": "out", "cz": "out"},   # de espaldas: la cola llega mas lejos que el morro
			{"d": 0.25, "esc": Vector3(1.1, 0.88, 1.1), "rot": Vector3(-0.08, PI, 0), "temblor": 0.02, "curva": "in"},
		]
	match String(_id.get(l, "lightdrog")) + "/" + String(atk.tipo):
		# ---------------- LIGHTDROG: salta de un sitio a otro, todo nervio
		"lightdrog/rapido":                         # Salto relampago: se encoge y vuela en arco encima del rival
			return [
				{"d": 0.14, "esc": APLASTA, "rot": Vector3(0.12, 0, 0), "curva": "out"},
				{"d": 0.56, "z": 1.0, "esc": ESTIRA, "rot": Vector3(0.35, 0, 0), "arco": 0.75, "curva": "inout", "cz": "lin"},
			]
		"lightdrog/basico":                         # Pisoton: zigzag de saltos y cae encima pisando
			return _zigzag(0.42, 0.55, Vector3(0.25, 0, 0))
		"lightdrog/fuerte":                         # Sobrecarga: salta atras, se alza cargandose... y se estrella
			return [
				{"d": 0.3, "esc": APLASTA, "rot": Vector3(0.15, 0, 0), "curva": "out"},
				{"d": 0.3, "zm": -0.3, "esc": ESTIRA, "arco": 0.3, "rot": V, "curva": "inout"},
				{"d": 1.1, "zm": -0.3, "pos": Vector3(0, 0.5, 0), "rot": Vector3(-0.4, 0, 0), "esc": Vector3(1.06, 1.06, 1.06),
					"temblor": 0.035, "curva": "out"},
				{"d": 0.5, "z": 1.0, "zm": 0.0, "pos": V, "rot": Vector3(0.4, 0, 0), "esc": ESTIRA, "curva": "in", "cz": "in"},
			]
		"lightdrog/distancia":                      # Latido: brinco atras, apunta temblando y el disparo le empuja
			return _disparo(0.0, Vector3(-0.15, 0, 0))
		# ---------------- SKYLANCE: vuela, hace pasadas y remolinos
		"skylance/rapido":                          # Tajo de aletas: coge carrerilla atras y pasa rozando el costado del rival
			return [                                # (el tonel y las alas-cuchilla los pone su animacion ataque_cuchillas)
				{"d": 0.25, "zm": -0.15, "pos": Vector3(-0.3, 0.35, 0), "rot": Vector3(-0.25, 0, -0.3), "esc": ESTIRA, "curva": "out"},
				{"d": 0.45, "z": 1.0, "zm": 0.3, "pos": Vector3(0.5, 0.12, 0), "rot": Vector3(0.12, 0, 0), "esc": Vector3.ONE, "curva": "in", "cz": "in"},
			]
		"skylance/basico":                          # Coletazo: dos pasadas ladeandose y gira entero para azotar con la cola
			return [
				{"d": 0.4, "z": 0.35, "pos": Vector3(0.75, 0.28, 0), "rot": Vector3(0, 0.6, -0.5), "curva": "inout"},
				{"d": 0.45, "z": 0.7, "pos": Vector3(-0.65, 0.32, 0), "rot": Vector3(0, -0.6, 0.5), "curva": "inout"},
				{"d": 0.25, "z": 0.75, "pos": Vector3(0, 0.22, 0), "rot": Vector3(-0.3, 0, 0), "curva": "out"},
				{"d": 0.4, "z": 1.0, "pos": Vector3(0, 0.15, 0), "rot": Vector3(0.25, TAU, 0), "curva": "in", "cz": "in"},
			]
		"skylance/fuerte":                          # Maremoto: sube, se pone a girar en remolino cada vez mas rapido y se lanza
			return [
				{"d": 0.4, "pos": Vector3(0, 0.3, 0), "esc": ESTIRA, "curva": "out"},
				{"d": 1.3, "pos": Vector3(0, 0.45, 0), "rot": Vector3(0, TAU * 4.0, 0), "esc": Vector3.ONE, "temblor": 0.02, "curva": "in"},
				{"d": 0.5, "z": 1.0, "pos": Vector3(0, 0.15, 0), "rot": Vector3(0.4, TAU * 5.0, 0), "curva": "in", "cz": "in"},
			]
		"skylance/distancia":                       # Chorro: se eleva, apunta hacia abajo y el chorro le echa atras
			return _disparo(0.3, Vector3(0.2, 0, 0))
		# ---------------- ISOPOD: acorazado, rueda y salta hecho una bola
		"isopod/rapido":                            # Ventosa: se agacha y se lanza rasante
			return [
				{"d": 0.2, "zm": -0.15, "esc": Vector3(1.2, 0.75, 1.1), "curva": "out"},
				{"d": 0.5, "z": 1.0, "zm": 0.0, "esc": Vector3(0.85, 1.0, 1.3), "rot": Vector3(0.15, 0, 0), "arco": 0.22,
					"curva": "inout", "cz": "in"},
			]
		"isopod/basico":                            # Rodillo: se enrosca y rueda hacia el rival
			return [
				{"d": 0.25, "esc": Vector3(1.1, 0.85, 1.1), "rot": Vector3(-0.2, 0, 0), "curva": "out"},
				{"d": 1.25, "z": 1.0, "esc": Vector3.ONE, "rot": Vector3(TAU * 2.0, 0, 0), "arco": 0.12, "curva": "in", "cz": "in"},
			]
		"isopod/fuerte":                            # Bola sismica: tiembla cogiendo impulso, salta (su animacion ya bota) dando la vuelta y cae a plomo
			return [
				{"d": 0.5, "esc": Vector3(1.22, 0.74, 1.22), "temblor": 0.03, "curva": "out"},
				{"d": 0.9, "z": 0.5, "pos": Vector3(0, 0.2, 0), "rot": Vector3(PI, 0, 0), "esc": ESTIRA, "curva": "out", "cz": "lin"},
				{"d": 0.8, "z": 1.0, "pos": V, "rot": Vector3(TAU, 0, 0), "esc": Vector3(1.2, 0.85, 1.2), "curva": "in", "cz": "lin"},
			]
		"isopod/distancia":                         # Chorro de marea: se alza sobre las patas de atras y escupe
			return _disparo(0.12, Vector3(-0.45, 0, 0))
		# ---------------- PHARADRAX: a dos patas, pesado y testarudo
		"pharadrax/rapido":                         # Mordisco del Nilo: agazapado y zarpazo de cocodrilo, a ras de suelo
			return [
				{"d": 0.24, "zm": -0.12, "esc": Vector3(1.12, 0.84, 1.12), "curva": "out"},
				{"d": 0.46, "z": 1.0, "zm": 0.0, "esc": Vector3(0.92, 0.98, 1.2), "arco": 0.16, "curva": "inout", "cz": "in"},
			]
		"pharadrax/basico":                         # Cabezazo: rasca el suelo como un toro, carga en dos zancadas y estrella el casco
			return [
				{"d": 0.55, "zm": -0.1, "esc": Vector3(1.06, 0.94, 1.06), "curva": "out"},
				{"d": 0.3, "z": 0.45, "zm": 0.0, "esc": ESTIRA, "arco": 0.14, "curva": "inout", "cz": "lin"},
				{"d": 0.3, "z": 0.85, "esc": Vector3.ONE, "arco": 0.12, "rot": Vector3(-0.12, 0, 0), "curva": "inout", "cz": "lin"},
				{"d": 0.25, "z": 1.0, "esc": Vector3(1.08, 0.92, 1.08), "rot": Vector3(0.1, 0, 0), "curva": "in", "cz": "out"},
			]
		"pharadrax/fuerte":                         # Peonza faraonica: el salto y la vuelta los pone su animacion; aqui, el vuelo hasta el rival
			return [
				{"d": 0.65, "zm": -0.1, "esc": Vector3(1.1, 0.88, 1.1), "temblor": 0.012, "curva": "out"},
				{"d": 0.75, "z": 0.45, "zm": 0.0, "esc": ESTIRA, "arco": 0.3, "curva": "inout", "cz": "lin"},
				{"d": 0.5, "z": 1.0, "esc": Vector3.ONE, "temblor": 0.02, "curva": "in", "cz": "in"},
			]
		"pharadrax/distancia":                      # Tormenta de arena: brinco atras, aspira y el soplido le empuja
			return _disparo(0.0, Vector3(-0.08, 0, 0))
		# ---------------- PHANTIRE: cazador rastrero, pegado al suelo hasta que salta
		"phantire/rapido":                          # Mordisco ardiente: se agazapa culebreando y sale disparado a ras de suelo
			return [
				{"d": 0.2, "zm": -0.14, "esc": Vector3(1.1, 0.82, 1.1), "rot": Vector3(0, 0.12, 0), "curva": "out"},
				{"d": 0.5, "z": 1.0, "zm": 0.0, "esc": Vector3(0.94, 0.96, 1.18), "rot": V, "arco": 0.1, "curva": "inout", "cz": "in"},
			]
		"phantire/basico":                          # Zarpazo volcanico: culebrea a los dos lados y se alza justo delante
			return [
				{"d": 0.2, "esc": Vector3(1.08, 0.88, 1.08), "curva": "out"},
				{"d": 0.35, "z": 0.45, "pos": Vector3(0.32, 0, 0), "rot": Vector3(0, 0.35, 0), "esc": Vector3.ONE, "curva": "inout", "cz": "lin"},
				{"d": 0.35, "z": 0.8, "pos": Vector3(-0.2, 0, 0), "rot": Vector3(0, -0.25, 0), "curva": "inout", "cz": "lin"},
				{"d": 0.5, "z": 1.0, "pos": V, "rot": V, "esc": Vector3(1.04, 0.97, 1.04), "curva": "inout", "cz": "out"},
			]
		"phantire/fuerte":                          # Meteoro: el salto y la voltereta los pone su animacion; aqui, el vuelo hasta el rival
			return [
				{"d": 0.7, "zm": -0.12, "esc": Vector3(1.12, 0.86, 1.12), "temblor": 0.015, "curva": "out"},
				{"d": 0.7, "z": 0.5, "zm": 0.0, "esc": ESTIRA, "arco": 0.15, "curva": "inout", "cz": "lin"},
				{"d": 0.5, "z": 1.0, "esc": Vector3.ONE, "curva": "in", "cz": "in"},
			]
		"phantire/distancia":                       # Aliento de fuego: brinco atras, coge aire y la llamarada le empuja
			return _disparo(0.0, Vector3(-0.06, 0, 0))
	return _zigzag(0.42, 0.5, Vector3(0.2, 0, 0))   # cualquier otra: saltos en zigzag


## Tres saltos: a un lado, al otro y encima del rival
func _zigzag(lado: float, alto: float, rot_final: Vector3) -> Array:
	return [
		{"d": 0.15, "esc": APLASTA, "curva": "out"},
		{"d": 0.35, "z": 0.35, "pos": Vector3(lado, 0, 0), "rot": Vector3(0, 0.5, 0), "esc": ESTIRA, "arco": alto * 0.8, "curva": "inout", "cz": "lin"},
		{"d": 0.12, "esc": APLASTA, "curva": "out"},
		{"d": 0.35, "z": 0.7, "pos": Vector3(-lado * 0.85, 0, 0), "rot": Vector3(0, -0.5, 0), "esc": ESTIRA, "arco": alto * 0.8, "curva": "inout", "cz": "lin"},
		{"d": 0.1, "esc": APLASTA, "curva": "out"},
		{"d": 0.43, "z": 1.0, "pos": Vector3.ZERO, "rot": rot_final, "esc": ESTIRA, "arco": alto, "curva": "inout", "cz": "lin"},
	]


## Ataque a distancia: brinco atras, apunta (temblando de la carga), el disparo le empuja y se queda en guardia.
## El proyectil sale a VUELO s del golpe: el retroceso cae justo ahi.
func _disparo(altura: float, apunta: Vector3) -> Array:
	return [
		{"d": 0.35, "zm": -0.22, "pos": Vector3(0, altura * 0.8, 0), "esc": ESTIRA, "arco": 0.28, "curva": "inout"},
		{"d": 0.2, "esc": APLASTA, "curva": "out"},
		{"d": 0.7, "pos": Vector3(0, altura, 0), "rot": apunta, "esc": Vector3.ONE, "temblor": 0.015, "curva": "inout"},
		{"d": 0.15, "zm": -0.45, "pos": Vector3(0, altura * 1.1, 0), "rot": apunta + Vector3(-0.28, 0, 0),
			"esc": Vector3(1.1, 0.9, 1.1), "curva": "out"},
		{"d": 0.4, "pos": Vector3(0, altura * 0.7, 0), "rot": Vector3.ZERO, "esc": Vector3.ONE, "curva": "inout"},
	]


var _id: Dictionary = {}          # luchador -> "lightdrog" / "skylance" / "isopod" / "pharadrax" / "phantire" (que coreografias baila)
var _pose: Dictionary = {}        # luchador -> {"pos", "rot", "esc"}: su pose de baile ahora mismo


func _curva(k: float, c: String) -> float:
	match c:
		"in":
			return k * k
		"out":
			return 1.0 - (1.0 - k) * (1.0 - k)
		"inout":
			return k * k * (3.0 - 2.0 * k)
	return k


func _en_reposo(l) -> bool:
	var p: Dictionary = _pose.get(l, {})
	return p.is_empty() or (p.pos.length() < 0.01 and p.rot.length() < 0.01 and (p.esc - Vector3.ONE).length() < 0.01)


## Monta la coreografia: UN tween que mueve al luchador por la arena (z) y a su nodo "baile" a la vez
func _coreografia(l, pasos: Array, hueco: float) -> Tween:
	_parar_embestida(l)
	var s := _tamano(l)
	var c: float = float(_alto.get(l, 1.0)) * 0.45        # los giros, alrededor del centro del cuerpo
	var pose: Dictionary = _pose.get(l, {"pos": Vector3.ZERO, "rot": Vector3.ZERO, "esc": Vector3.ONE})
	var z_prev: float = l.position.z
	var p_prev: Vector3 = pose.pos
	var r_prev: Vector3 = Vector3(wrapf(pose.rot.x, -PI, PI), wrapf(pose.rot.y, -PI, PI), wrapf(pose.rot.z, -PI, PI))
	var e_prev: Vector3 = pose.esc
	var tw := create_tween()
	for paso in pasos:
		var d: float = maxf(float(paso.d), 0.01)
		var z1 := z_prev
		if paso.has("z") or paso.has("zm"):
			z1 = _casa[l] + _sentido(l) * (hueco * float(paso.get("z", 0.0)) + float(paso.get("zm", 0.0)) * s)
		var p1: Vector3 = paso.pos * s if paso.has("pos") else p_prev
		var r1: Vector3 = paso.get("rot", r_prev)
		var e1: Vector3 = paso.get("esc", e_prev)
		var arco: float = float(paso.get("arco", 0.0)) * s
		var tem: float = float(paso.get("temblor", 0.0)) * s
		var cu := String(paso.get("curva", "inout"))
		var cz := String(paso.get("cz", cu))
		var za := z_prev
		var pa := p_prev
		var ra := r_prev
		var ea := e_prev
		tw.tween_method(func(k: float):
			var kc := _curva(k, cu)
			var temb := Vector3(_rng.randf_range(-tem, tem), _rng.randf_range(-tem, tem) * 0.5, _rng.randf_range(-tem, tem))
			_poner_pose(l, lerpf(za, z1, _curva(k, cz)), pa.lerp(p1, kc) + Vector3.UP * arco * 4.0 * k * (1.0 - k) + temb,
				ra.lerp(r1, kc), ea.lerp(e1, kc), c), 0.0, 1.0, d)
		z_prev = z1
		p_prev = p1
		r_prev = r1
		e_prev = e1
	return tw


## Coloca al luchador: z en la arena y su "baile" (gira alrededor del centro del cuerpo; se estira desde los pies)
func _poner_pose(l, z: float, pos: Vector3, rot: Vector3, esc: Vector3, c: float) -> void:
	if not is_instance_valid(l):
		return
	l.position.z = z
	_pose[l] = {"pos": pos, "rot": rot, "esc": esc}
	var giro := Basis.from_euler(rot)
	var piv := Vector3(0, c, 0)
	l.baile.transform = Transform3D(giro * Basis.from_scale(esc), pos + piv - giro * piv)


## REMOLINO de agua alrededor del Skylance mientras gira (Maremoto): crece con el, lo envuelve y se abre al lanzarse
func _remolino_fx(l, espera: float, dura: float) -> void:
	var r: float = clampf(float(_frente.get(l, 1.0)) * 0.72, 0.6, 1.7)
	var raiz := Agua.remolino(Proyectil.tinte_agua(String(_estilo_proy.get(l, "chorro"))), r, float(_alto.get(l, 1.0)) * 1.3)
	l.add_child(raiz)                               # (no en "baile": la tromba no da las vueltas del pez, gira sola)
	raiz.scale = Vector3(0.35, 0.05, 0.35)
	var op := [0.0]
	var tw := create_tween()
	tw.tween_interval(espera)
	tw.tween_property(raiz, "scale", Vector3.ONE, dura * 0.6).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.parallel().tween_method(func(x: float): op[0] = x, 0.0, 1.0, dura * 0.35)
	tw.tween_interval(dura * 0.4)
	tw.tween_property(raiz, "scale", Vector3(1.7, 0.35, 1.7), 0.35)
	tw.parallel().tween_method(func(x: float): op[0] = x, 1.0, 0.0, 0.35)
	tw.tween_callback(raiz.queue_free)
	Agua.charco(self, l.global_position, Proyectil.tinte_agua(String(_estilo_proy.get(l, "chorro"))), r * 1.5, espera + dura + 0.8)
	while is_instance_valid(raiz) and not raiz.is_queued_for_deletion():
		if l.ataque.is_empty() and tw.is_running():   # le han cortado el ataque: la tromba se desploma
			tw.kill()
			tw = create_tween()
			tw.tween_property(raiz, "scale", Vector3(1.5, 0.05, 1.5), 0.3).set_ease(Tween.EASE_IN)
			tw.parallel().tween_method(func(x: float): op[0] = x, float(op[0]), 0.0, 0.3)
			tw.tween_callback(raiz.queue_free)
			tw = create_tween()                         # (ya no se vuelve a cortar)
			tw.kill()
		Agua.remolino_pon(raiz, op[0], get_process_delta_time())
		await get_tree().process_frame


## La boca, ahora mismo: a mitad de camino entre la bisagra de la mandibula y la punta del morro
func _boca(l) -> Vector3:
	var fijo: Vector3 = l.cuerpo.global_position + Vector3(0, _alto[l] * 0.6, _sentido(l) * _frente[l] * 0.9)
	for sk in l.model.find_children("*", "Skeleton3D", true, false):
		for h in ["jaw", "boca", "head"]:
			var b: int = sk.find_bone(h)
			if b >= 0:
				var t: Transform3D = sk.global_transform * sk.get_bone_global_pose(b)
				var morro: Vector3 = (sk.global_transform * sk.get_bone_global_pose(b) * sk.get_bone_global_rest(b).affine_inverse()).basis * Vector3(0, 0, 1)
				return t.origin + morro.normalized() * 0.16 * _tamano(l)
	return fijo


## Donde conecta un ataque en el cuerpo de 'objetivo' (su morro, a media altura)
func _punto_impacto(atacante, objetivo, altura: float) -> Vector3:
	return Vector3(objetivo.cuerpo.global_position.x, objetivo.global_position.y + _alto[objetivo] * altura,
		objetivo.position.z - _sentido(atacante) * _frente[objetivo] * 0.7)


## ANTICIPACION: al empezar un ataque suena la carga de su tipo de golpe, que crece hasta su climax JUSTO en el
## instante del golpe (se empieza a mitad si el ataque es mas corto que la carga). Asi el ataque se OYE venir.
func _sonido_carga(quien, atk: Dictionary) -> void:
	var tipo := String(atk.get("golpe", ""))
	var falta: float = quien.tiempo_hasta_golpe()
	if tipo == "" or falta == INF:
		return
	var clave := "carga_" + tipo
	if not _golpes_sfx.has(clave):
		var f := base_dir.path_join("criaturas/golpes/%s.wav" % clave)
		_golpes_sfx[clave] = AudioStreamWAV.load_from_file(f) if FileAccess.file_exists(f) else null
	if _golpes_sfx[clave] == null:
		return
	if not _carga_pl.has(quien):
		_carga_pl[quien] = AudioStreamPlayer.new()
		add_child(_carga_pl[quien])
	var pl: AudioStreamPlayer = _carga_pl[quien]
	pl.stream = _golpes_sfx[clave]
	pl.volume_db = float(CARGA_DB["rival" if quien == rival else "jugador"])
	pl.pitch_scale = 1.0
	pl.play(maxf(CARGA_DUR - falta, 0.0))


## Si le cortan el ataque (le golpean, se cubre...), su carga se apaga en vez de llegar a un climax sin golpe
func _cortar_cargas() -> void:
	for l in _carga_pl:
		var pl: AudioStreamPlayer = _carga_pl[l]
		if pl.playing and l.tiempo_hasta_golpe() == INF:
			pl.volume_db -= 1.5                     # se desvanece en unos fotogramas
			if pl.volume_db < -40.0:
				pl.stop()


## Suena el TIPO DE GOLPE del ataque (cortante, cuchilla, aplastante, electrico, acuatico): una variante al azar.
## Entero si entra, mas fuerte si rompe la guardia, flojo si lo para el escudo y nada si lo esquivan.
## Cuanto mas grande el atacante, un poco mas grave.
func _sonido_golpe(quien, atk: Dictionary, resultado: String) -> void:
	var tipo := String(atk.get("golpe", ""))
	if tipo == "" or resultado == "esquiva":
		return
	var clave := "%s_%d" % [tipo, randi_range(1, 3)]
	if not _golpes_sfx.has(clave):
		var f := base_dir.path_join("criaturas/golpes/golpe_%s.wav" % clave)
		_golpes_sfx[clave] = AudioStreamWAV.load_from_file(f) if FileAccess.file_exists(f) else null
	if _golpes_sfx[clave] == null:
		return
	if _golpes_pl.is_empty():
		for i in 4:
			var pl := AudioStreamPlayer.new()
			add_child(pl)
			_golpes_pl.append(pl)
	var pl: AudioStreamPlayer = _golpes_pl[_golpes_n]
	_golpes_n = (_golpes_n + 1) % _golpes_pl.size()
	pl.stream = _golpes_sfx[clave]
	pl.volume_db = GOLPE_DB + {"bloqueo": -8.0, "rotura": 2.0}.get(resultado, 0.0) - (3.0 if quien == rival else 0.0)
	pl.pitch_scale = clampf(1.12 - 0.06 * _tamano(quien), 0.88, 1.12) * randf_range(0.97, 1.03)
	pl.play()


func _efecto_golpe(quien, objetivo, atk: Dictionary, resultado: String) -> void:
	if atk.tipo == "distancia":
		_quitar_proyectil(quien, true)
	elif resultado != "esquiva" and Proyectil.es_agua(String(_estilo_proy.get(quien, ""))) and (String(atk.get("golpe", "")) in ["acuatico", "cuchilla"]):
		_golpe_de_agua(quien, objetivo, atk)
	elif resultado != "esquiva":
		Proyectil.impacto(self, _punto_impacto(quien, objetivo, 0.45), String(_estilo_proy.get(quien, "fuego")) if String(atk.get("golpe", "")) == "fuego" else "golpe", _tamano(quien))
	_volver(quien, 0.6 if atk.anim == "ataque_mazazo" else 0.12)     # el mazazo: deja la maza en el suelo un momento


## Los golpes de agua del Skylance: Maremoto (la ola), Coletazo (abanico y salpicon) y Tajo de aletas (dos cuchilladas de agua)
func _golpe_de_agua(quien, objetivo, atk: Dictionary) -> void:
	var col := Proyectil.tinte_agua(String(_estilo_proy[quien]))
	var esc := _tamano(quien)
	var p := _punto_impacto(quien, objetivo, 0.45)
	var s := _sentido(quien)
	if atk.tipo == "fuerte":
		Agua.ola(self, p - Vector3(0, 0, s * 1.5 * esc), objetivo.global_position, col, esc * 1.1)
		Agua.salpicon(self, p, col, esc)
	elif String(atk.golpe) == "cuchilla":
		for k in 2:
			Agua.tajo(self, p + Vector3(0, 0.1 * esc, 0), col, esc * (0.95 - 0.15 * k), Vector3(0.3 * (k * 2 - 1), PI / 2.0 * s, 0.6 + k * 1.3))
		Proyectil.impacto(self, p, "golpe", esc * 0.8)
		Agua.salpicon(self, p, col, esc * 0.55)
	else:
		Agua.tajo(self, p + Vector3(0, 0.25 * esc, 0), col, esc, Vector3(0, PI / 2.0 * s, 0.2))
		Agua.salpicon(self, p, col, esc * 0.75)


func _quitar_proyectil(l, con_impacto: bool) -> void:
	if not _proy.has(l):
		return
	var d: Dictionary = _proy[l]
	_proy.erase(l)
	if con_impacto:
		d.nodo.global_position = d.hasta
		Proyectil.impacto(self, d.hasta, _estilo_proy.get(l, "rayo"), d.esc)
	Proyectil.soltar(d.nodo)


## Cada fotograma: proyectiles en vuelo (llegan justo al conectar) y vuelta a casa de los que embistieron
func _tick_ataques(delta: float) -> void:
	_cortar_cargas()
	for l in [jugador, rival]:
		var falta: float = l.tiempo_hasta_golpe()
		if _proy.has(l):
			var d: Dictionary = _proy[l]
			if falta == INF or l.muerto:
				_quitar_proyectil(l, false)          # le cortaron el ataque antes de soltarlo del todo
				continue
			var k := clampf(1.0 - falta / VUELO, 0.0, 1.0)
			if d.arco == 0.0 and d.boca:              # el chorro sigue saliendo de la boca aunque la cabeza se mueva
				d.desde = _boca(l)
				d.nodo.set_meta("boca", d.desde)
			var pos: Vector3 = d.desde.lerp(d.hasta, k) + Vector3.UP * sin(k * PI) * d.arco * d.esc
			d.nodo.look_at_from_position(pos, pos + (d.hasta - d.desde), Vector3.UP)
			Proyectil.animar(d.nodo, delta)
		elif estado == "lucha" and not l.muerto and not l.ataque.is_empty() and l.ataque.tipo == "distancia" 				and falta <= VUELO and _alto.has(l):
			var otro = _otro(l)
			var esc := _tamano(l)
			var nodo := Proyectil.crear(_estilo_proy.get(l, "rayo"), esc)
			add_child(nodo)
			var desde: Vector3 = _boca(l) if Proyectil.es_agua(String(_estilo_proy.get(l, ""))) \
				else l.cuerpo.global_position + Vector3(0, _alto[l] * 0.6, _sentido(l) * _frente[l] * 0.9)
			nodo.global_position = desde
			_proy[l] = {"nodo": nodo, "desde": desde, "hasta": _punto_impacto(l, otro, 0.45), "esc": esc, "boca": true,
				"arco": 0.0 if Proyectil.es_agua(String(_estilo_proy.get(l, ""))) else 0.25}     # el agua a presion va recta
		# si le cortaron la embestida (o ya ha acabado su ataque), a su sitio
		if (l.ataque.is_empty() or l.ganador) and _casa.has(l) and (absf(l.position.z - _casa[l]) > 0.01 or not _en_reposo(l)):
			var e: Dictionary = _embestida.get(l, {})
			if e.is_empty() or not e.vuelta or not e.tw.is_running():
				_volver(l)


## TORNEO: tras cada combate. Ganas -> siguiente ronda (la escena se recarga con el siguiente rival); ganas
## la ultima -> campeon: se completa el capitulo (y el premio, solo la primera vez). Pierdes -> eliminado.
func _torneo_resultado(gano: bool) -> void:
	var t: Dictionary = torneo
	_fin_reloj = -1.0                                   # sin revancha automatica: el torneo sigue su camino
	var ultima: bool = ronda >= t.rivales.size() - 1
	var cab := cartel
	cab.scale = Vector2(0.6, 0.6)
	cab.pivot_offset = cab.size * 0.5
	create_tween().tween_property(cab, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	if not gano:
		cab.text = "ELIMINADO"
		cab.add_theme_color_override("font_color", ROJO)
		subcartel.text = (Ic.REPETIR + "  " + Ic.DUELO + " 1 / %d") % t.rivales.size()          # vuelta a empezar desde la primera ronda
		_guardar_progreso()
		get_tree().create_timer(6.0).timeout.connect(_volver_base)
	elif not ultima:
		cab.text = "¡RONDA %d SUPERADA!" % (ronda + 1)
		cab.add_theme_color_override("font_color", ACCENT)
		subcartel.text = (Ic.SIGUIENTE + "  %s") % DatosCombate.rival_de(t.rivales[ronda + 1]).nombre                  # el siguiente rival
		_guardar_progreso()
		get_tree().create_timer(6.5).timeout.connect(_siguiente_ronda)
	else:
		cab.text = "¡SEÑOR DE LAS SOMBRAS!" if t.id == "torneo_oscuro" else "¡CAMPEÓN DEL TORNEO!"
		cab.add_theme_color_override("font_color", Color("#ffc94a"))
		var espera := 9.0
		if bool(_progreso.get(t.id, false)):
			# cada victoria da otra Runa Oscura (de momento sin limite: para ir oscureciendo a todos tus Max)
			subcartel.text = (Ic.RUNA + " +1")                                  # premio: otra Runa Oscura
			_progreso[DatosCombate.RUNA] = int(_progreso.get(DatosCombate.RUNA, 0)) + 1
			get_tree().create_timer(2.4).timeout.connect(_mostrar_runa)
			espera = 12.0
		else:
			_progreso[t.id] = true                       # el mapa lo marca como hecho: la historia avanza
			var centro := get_viewport().get_visible_rect().size * 0.5
			for i in 25:                                 # el premio vuela al contador en 25 chispas
				get_tree().create_timer(0.6 + 0.05 * i).timeout.connect(
					_volar_al_contador.bind(centro + Vector2(randf_range(-90, 90), randf_range(-30, 30)), int(t.premio) / 25))
			subcartel.text = (Ic.CHISPA + " +%d    " + Ic.RUNA + " +1") % int(t.premio)          # premio: chispas y una Runa Oscura
			# ...y la RUNA OSCURA: en el bestiario vuelve oscuro (para siempre) a uno de tus Max
			_progreso[DatosCombate.RUNA] = int(_progreso.get(DatosCombate.RUNA, 0)) + 1
			_progreso[DatosCombate.RUNA_DADA] = true
			get_tree().create_timer(2.4).timeout.connect(_mostrar_runa)
			espera = 12.0                               # tiempo para ver la runa
		_guardar_progreso()
		get_tree().create_timer(espera).timeout.connect(_volver_base)


## Premio del primer torneo: la Runa Oscura aparece girando en el centro de la pantalla
func _mostrar_runa() -> void:
	if not is_inside_tree():
		return
	var panel := PanelContainer.new()
	panel.name = "PremioRuna"
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.05, 0.04, 0.1, 0.92)
	sb.border_color = Color("#8f7bff")
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(16)
	sb.content_margin_left = 24; sb.content_margin_right = 24; sb.content_margin_top = 10; sb.content_margin_bottom = 18
	panel.add_theme_stylebox_override("panel", sb)
	panel.anchor_left = 0.5; panel.anchor_right = 0.5; panel.anchor_top = 0.5; panel.anchor_bottom = 0.5
	panel.offset_left = -240; panel.offset_right = 240; panel.offset_top = 20; panel.offset_bottom = 340   # bajo el cartel
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui.add_child(panel)
	var v := VBoxContainer.new()
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", 4)
	panel.add_child(v)
	var vista: Control = load("res://scripts/runa_oscura.gd").vista(Vector2(170, 170))
	vista.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	v.add_child(vista)
	var t := Label.new()
	t.text = "¡RUNA OSCURA!"
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	t.add_theme_font_size_override("font_size", 52)
	t.add_theme_color_override("font_color", Color("#b9a8ff"))
	v.add_child(t)
	var d := Label.new()
	d.text = ("MAX " + Ic.SIGUIENTE + " " + Ic.RUNA)                          # usala en el bestiario con uno de tus Max: se vuelve oscuro
	d.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	d.custom_minimum_size.x = 390
	d.add_theme_font_size_override("font_size", 52)
	d.add_theme_color_override("font_color", Color(1, 1, 1, 0.9))
	v.add_child(d)
	var da := FiltroPsp.texto_ayuda("Úsala en el bestiario con uno de tus Max (Lightdrog, Skylance, Isopod, Pharadrax o Phantire): se volverá oscuro para siempre. Cada torneo que ganes te da otra.", 16)
	da.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	da.custom_minimum_size.x = 390
	v.add_child(da)
	panel.pivot_offset = Vector2(220, 140)
	panel.scale = Vector2(0.2, 0.2)
	panel.modulate.a = 0.0
	var tw := create_tween().set_parallel()
	tw.tween_property(panel, "scale", Vector2.ONE, 0.5).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_property(panel, "modulate:a", 1.0, 0.3)


func _siguiente_ronda() -> void:
	if estado != "fin":
		return
	estado = "saliendo"
	Engine.set_meta("torneo", ronda + 1)
	var negro := ColorRect.new()
	negro.set_anchors_preset(Control.PRESET_FULL_RECT)
	negro.color = Color(0, 0, 0, 0)
	negro.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui.add_child(negro)
	var tw := create_tween()
	tw.tween_property(negro, "color:a", 1.0, 1.0)
	if musica_victoria:
		tw.parallel().tween_property(musica_victoria, "volume_db", -40.0, 1.0)
	var prueba := false                                 # pruebas (--torneo=N): la escena recargada no ve el meta
	for a in OS.get_cmdline_user_args():
		prueba = prueba or a.begins_with("--torneo=")
	if prueba:
		tw.tween_callback(func(): get_tree().quit())
	else:
		tw.tween_callback(func(): get_tree().change_scene_to_file("res://torneo_vs.tscn"))   # a elegir para la siguiente


## A donde se vuelve: al mapa si se vino desde el (Engine meta "volver_a"), si no al bestiario
func _vuelta() -> String:
	var v := String(Engine.get_meta("volver_a", "res://bestiario.tscn"))
	if Engine.has_meta("volver_a"):
		Engine.remove_meta("volver_a")
	return v


## Vuelta a la base (el bestiario, o el mapa) con fundido a negro
func _volver_base() -> void:
	if estado == "evolucion" or estado == "saliendo":
		return
	estado = "saliendo"
	_guardar_progreso()
	if Engine.has_meta("torneo"):
		Engine.remove_meta("torneo")                    # salir (o acabar) deja el torneo
	for k in ["torneo_especial", "torneo_musica", "torneo_id"]:
		if Engine.has_meta(k):
			Engine.remove_meta(k)
	var negro := ColorRect.new()
	negro.set_anchors_preset(Control.PRESET_FULL_RECT)
	negro.color = Color(0, 0, 0, 0)
	negro.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui.add_child(negro)
	var tw := create_tween()
	tw.tween_property(negro, "color:a", 1.0, 1.2)
	if musica:
		tw.parallel().tween_property(musica, "volume_db", -40.0, 1.2)
	if musica_victoria:
		tw.parallel().tween_property(musica_victoria, "volume_db", -40.0, 1.2)
	tw.tween_callback(func(): get_tree().change_scene_to_file(_vuelta()))


# ------------------------------------------------------- aviso de esquiva ----
func _leer_ajustes() -> void:
	if FileAccess.file_exists(AJUSTES):
		var d = JSON.parse_string(FileAccess.get_file_as_string(AJUSTES))
		if d is Dictionary:
			aviso_esquiva = bool(d.get("aviso_esquiva", false))   # por defecto, SIN ayuda


## Enciende/apaga los avisos visuales de esquiva perfecta (y lo recuerda para la proxima vez)
func _poner_aviso(si: bool, guardar := true) -> void:
	aviso_esquiva = si
	if boton_aviso:
		boton_aviso.text = (Ic.DIANA + " ") + (Ic.OK if si else Ic.NO)         # aviso de esquiva perfecta (V)
		boton_aviso.add_theme_color_override("font_color", Color("#7fe8ff") if si else Color(1, 1, 1, 0.55))
	if guardar:
		var d := {}
		if FileAccess.file_exists(AJUSTES):
			var p = JSON.parse_string(FileAccess.get_file_as_string(AJUSTES))
			if p is Dictionary:
				d = p
		d["aviso_esquiva"] = si
		var f := FileAccess.open(AJUSTES, FileAccess.WRITE)
		if f:
			f.store_string(JSON.stringify(d))


# ------------------------------------------------------- ataque especial ----
## Se puede lanzar en plena lucha si tu criatura esta libre y el rival no esta a mitad de un ataque
func _especial_listo() -> bool:
	return estado == "lucha" and not especial.is_empty() and not _esp_usado and not jugador.ocupado \
		and not jugador.muerto and not rival.muerto and rival.ataque.is_empty()


## TERREMOTO: tu criatura pisotea sin parar mientras sacudes el raton; el rival se queda encajando el
## temblor (aturdido) hasta que acabes: no ataca, no se cubre y no esquiva
func _especial_empieza() -> void:
	if not _especial_listo():
		return
	print("[duelo] TERREMOTO: empieza a los %.1f s (dura %.1f s)" % [_reloj, float(especial.duracion)])
	_esp_usado = true
	estado = "especial"
	_esp_t = float(especial.duracion)
	_esp_fuerza = 0.0
	_esp_dir = 0
	_esp_recorrido = 0.0
	_esp_auto_t = 0.3
	_escudo_ui = false
	jugador.poner_guardia(false)
	jugador.ocupado = true
	_esp_anim = DatosCombate.LUCHADORES[luchador].get("anim_terremoto", {"anim": "ataque_pisoton", "vel": 1.3})
	jugador.reproducir(_esp_anim.anim, float(_esp_anim.vel))
	rival.aturdir(_esp_t + 0.6)
	_ia_guardia_hasta = 0.0
	_ia_meta = {}
	_ia_basicos = 0
	_esp_barra.value = 0.0
	_esp_tiempo.value = 1.0
	_esp_panel.visible = true
	_esp_panel.pivot_offset = _esp_panel.size * 0.5
	_esp_panel.scale = Vector2(0.6, 0.6)
	create_tween().tween_property(_esp_panel, "scale", Vector2.ONE, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_temblor = 0.4


func _especial_tick(delta: float) -> void:
	_esp_t -= delta
	if jugador.ap and (String(jugador.ap.assigned_animation) != _esp_anim.anim or not jugador.ap.is_playing()):
		jugador.reproducir(_esp_anim.anim, float(_esp_anim.vel))   # pisotea en bucle mientras dura
	jugador.ocupado = true
	_temblor = maxf(_temblor, 0.06 + 0.3 * _esp_fuerza)  # la arena tiembla mas cuanto mas sacudes
	if _auto:                                            # pruebas: sacudidas simuladas
		_esp_auto_t -= delta
		if _esp_auto_t <= 0.0:
			_esp_auto_t = _rng.randf_range(0.12, 0.3)
			_sacudida()
	_esp_barra.value = _esp_fuerza
	_esp_tiempo.value = maxf(0.0, _esp_t) / float(especial.duracion)
	if _esp_t <= 0.0:
		_especial_fin()


## Cada cambio de sentido vertical del raton (tras recorrer 'recorrido' px) es una sacudida
func _input(event: InputEvent) -> void:
	var mm := event as InputEventMouseMotion
	if mm == null or estado != "especial" or absf(mm.relative.y) < 0.5:
		return
	var d := 1 if mm.relative.y > 0.0 else -1
	if d == _esp_dir:
		_esp_recorrido += absf(mm.relative.y)
		return
	if _esp_recorrido >= float(especial.recorrido):
		_sacudida()
	_esp_dir = d
	_esp_recorrido = absf(mm.relative.y)


func _sacudida() -> void:
	_esp_fuerza = minf(1.0, _esp_fuerza + 1.0 / float(especial.sacudidas))
	_temblor = maxf(_temblor, 0.25 + 0.35 * _esp_fuerza)
	_onda(rival.global_position, especial.color)
	_esp_barra.pivot_offset = _esp_barra.size * 0.5
	_esp_barra.scale = Vector2(1.04, 1.25)
	create_tween().tween_property(_esp_barra, "scale", Vector2.ONE, 0.12)


## Onda de choque que recorre el suelo bajo el rival
func _onda(pos: Vector3, col: Color) -> void:
	var mi := MeshInstance3D.new()
	var t := TorusMesh.new()
	t.inner_radius = 0.42
	t.outer_radius = 0.5
	mi.mesh = t
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(col, 0.85)
	mi.material_override = m
	add_child(mi)
	mi.global_position = Vector3(pos.x, 0.03, pos.z)
	mi.scale = Vector3(0.4, 0.1, 0.4)
	var tw := create_tween().set_parallel(true)
	tw.tween_property(mi, "scale", Vector3(2.4, 0.1, 2.4), 0.55).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.tween_property(m, "albedo_color:a", 0.0, 0.55)
	tw.chain().tween_callback(mi.queue_free)


## Se acaba el temblor: el dano depende de lo que hayas sacudido y el rival por fin puede moverse
func _especial_fin() -> void:
	_esp_panel.visible = false
	estado = "lucha"
	jugador.ocupado = false
	jugador.reproducir("idle", 1.0, 0.25)
	var dano: float = lerpf(float(especial.dano_min), float(especial.dano_max), _esp_fuerza) * jugador.fuerza
	var r: Array = rival.recibir(dano)
	print("[duelo] TERREMOTO: fuerza %.2f -> %d de dano (%s)" % [_esp_fuerza, int(r[1]), r[0]])
	_texto_flotante(rival, "%s  -%d" % [especial.nombre.to_upper(), int(r[1])], especial.color, true)
	subcartel.text = "¡DEVASTADOR!" if _esp_fuerza >= 0.85 else ("¡BIEN!" if _esp_fuerza >= 0.45 else "¡FLOJITO!")
	get_tree().create_timer(1.6).timeout.connect(func():
		if estado == "lucha":
			subcartel.text = "")
	_temblor = 0.7
	_soltar_chispas(2 + int(float(r[1]) / 6.0))
	if rival.muerto:
		_soltar_chispas(30, 1.4)
		_fin(jugador)
	else:
		rival.aturdir(0.7)
		_ia_t = maxf(_ia_t, 1.0)
