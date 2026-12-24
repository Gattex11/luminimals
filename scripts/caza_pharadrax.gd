extends Node3D
## CAZA DEL PHARADRAX: «La Prueba de la Pirámide» (Guiza, Egipto; se abre al ganar el primer torneo).
##   1. RASTREO: del desierto asoman piramides doradas y UNA es el casco del Pharadrax, que duerme enterrado. La
##      senal (barras y pitidos) sube al apuntarle, y de vez en cuando su piramide TIEMBLA. Clic en la buena. Si te
##      equivocas, la reliquia se deshace y la tormenta de arena se acerca; si llega, lo entierra todo y se barajan.
##   2. PRUEBA (memoria): sale de la arena y levanta cuatro losas con jeroglificos. Da cabezazos hacia ellas en un
##      ORDEN y tu lo repites (clic, o teclas 1-4) antes de que se vacie el reloj de arena. Rondas de 3, 4, 5 y 6.
##      A los tres fallos pierde el respeto por ti, se entierra y hay que buscarlo otra vez.
##   3. CAPTURA: te has ganado su respeto: se transforma en luz solo (captura_luz.gd).
## Al capturarlo se guarda en el progreso ("pharadrax": true).
## Pruebas: --autocaza (juega sola) --fallar=N (los N primeros intentos, mal) --captura=t1,t2 (capturas/guiza_XX.png)

const Ic := preload("res://scripts/ic.gd")
const FiltroPsp := preload("res://scripts/filtro_psp.gd")
const Luchador := preload("res://scripts/luchador.gd")
const CapturaLuz := preload("res://scripts/captura_luz.gd")
const PUP := "criaturas/propias/pharadrax_pup.glb"
const PROGRESO := "user://progreso.json"
const ORO := Color("#ffc94a")
const TUTORIAL := "LA PRUEBA DE LA PIRÁMIDE · CÓMO SE HACE\n\n1 · RASTREO — Muchas pirámides pequeñas asoman de la arena, pero una es su casco. Mueve el ratón: cuanto más fuerte la señal, más cerca apuntas. Fíjate también en cuál TIEMBLA. Haz clic en ella. Si te equivocas, la tormenta de arena se acerca.\n\n2 · PRUEBA — Pharadrax señalará cuatro losas en un orden. Memorízalo y repítelo: haz clic en las losas o pulsa 1, 2, 3 y 4. Tienes hasta que se vacíe el reloj de arena. Son cuatro rondas, cada vez con una losa más. Si fallas 3 veces, se entierra y hay que volver a buscarlo.\n\n3 · CAPTURA — Si superas la prueba, te respetará, se transformará en luz y ¡será tuyo!"

const RONDAS := [3, 4, 5, 6]               # losas que hay que recordar en cada ronda
const PASO := [0.95, 0.85, 0.75, 0.68]     # s entre losa y losa cuando las ensena, por ronda
const TIEMPO_BASE := 5.0                   # reloj de arena: esto...
const TIEMPO_LOSA := 1.4                   # ...mas esto por cada losa de la ronda
const FALLOS_MAX := 3
const N_PIRAMIDES := 9
const T_TORMENTA := 50.0                   # s hasta que la tormenta lo entierra todo
const CASTIGO := 0.25                      # lo que avanza la tormenta al levantar una reliquia
const ALTURA_OJO := 1.5
const SITIO := Vector3(0, 0, -4.7)         # donde se planta para la prueba
const PEDESTAL := 0.42                     # alto de su pedestal: se le ve por encima de las losas
const TAM := 2.05                          # tamano en esta caza (cerca y protagonista)
const LOSAS_X := [-2.5, -1.32, 1.32, 2.5]
const COL_LOSA := [Color("#ffb52e"), Color("#4fc3ff"), Color("#7dde6a"), Color("#ff6b5a")]   # sol, agua, ojo, piramide

var base_dir := ""
var cam: Camera3D
var env: Environment
var bicho
var fase := "rastreo"                      # rastreo -> aparicion -> ensena -> repite -> pausa -> captura -> capturado | escapa
var yaw := 0.0
var pitch := -9.0
var senal := 0.0
var tormenta := 0.0
var piramides: Array = []                  # {nodo, pos, alto, viva, mat}
var buena := 0
var apuntada := -1
var pedestal: Node3D
var losas: Array = []                      # {nodo, mat, brillo}
var ronda := 0
var orden: Array = []
var paso := 0
var fallos := 0
var reloj := 1.0
var _fallos_tot := 0
var _paso_t := 0.0
var _temblor_t := 2.0
var _tiembla := 0.0
var _beep_t := 0.0
var _auto_t := 0.0
var _t := 0.0
var _auto := false
var _fallar := 0
var _capturas: Array = []
var _pausa := false
var _tutorial := true
var _nuevo := false
var _al_cerrar: Callable
var _overlay: Array = []
var _rng := RandomNumberGenerator.new()
var _polvo: CPUParticles3D

var hud
var tarjeta: PanelContainer
var tarjeta_btn: Button
var titulo: Label
var guia: Label
var doctora: Label
var flash: ColorRect
var velo: ColorRect
var fundido: ColorRect
var sfx_beep: AudioStreamPlayer
var sfx_captura: AudioStreamPlayer
var sfx_mal: AudioStreamPlayer
var sfx_suben: AudioStreamPlayer
var sfx_losa: Array = []
var musica: AudioStreamPlayer


# ======================================================================== HUD ====
class Hud extends Control:
	const COL := Color(1.0, 0.93, 0.74)
	const SOMBRA := Color(0.12, 0.05, 0.02, 0.55)
	const ROJO := Color(1.0, 0.36, 0.28)
	const VERDE := Color(0.45, 1.0, 0.6)
	var fase := ""
	var senal := 0.0
	var tormenta := 0.0
	var mira_ok := false
	var ronda := 0
	var rondas := 4
	var largo := 0
	var hechas := 0
	var fallos := 0
	var reloj := 1.0
	var t := 0.0
	var teclas: Array = []                   # [posicion en pantalla, color] de cada losa

	func _txt(p: Vector2, s: String, tam: int, c: Color) -> void:
		var f := get_theme_default_font()
		draw_string_outline(f, p, s, HORIZONTAL_ALIGNMENT_LEFT, -1, tam, 8, Color(0, 0, 0, 0.65))
		draw_string(f, p, s, HORIZONTAL_ALIGNMENT_LEFT, -1, tam, c)

	func _ancho(s: String, tam: int) -> float:
		return get_theme_default_font().get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, tam).x

	func _draw() -> void:
		var s := size
		var c := s * 0.5
		var m := 40.0
		for p in [Vector2(m, m), Vector2(s.x - m, m), Vector2(m, s.y - m), Vector2(s.x - m, s.y - m)]:
			for g in [[9.0, SOMBRA], [4.0, COL]]:
				draw_line(p, p + Vector2(70.0 if p.x < c.x else -70.0, 0), g[1], g[0])
				draw_line(p, p + Vector2(0, 70.0 if p.y < c.y else -70.0), g[1], g[0])
		_txt(Vector2(m + 14, m + 60), {"rastreo": "RASTREO", "aparicion": "CONTACTO", "ensena": "MIRA", "repite": "REPITE",
			"pausa": "PRUEBA", "captura": "CAPTURA", "capturado": "CAPTURADO", "escapa": "SIN SEÑAL"}.get(fase, ""), 52,
			VERDE if fase == "repite" else COL)
		if fase == "rastreo":
			var rc := VERDE if mira_ok else COL
			draw_arc(c, 34, 0, TAU, 48, rc, 3)
			for d in [Vector2(1, 0), Vector2(-1, 0), Vector2(0, 1), Vector2(0, -1)]:
				draw_line(c + d * 20, c + d * 50, rc, 3)
			for i in 10:                                      # barras de senal
				var h := 12.0 + i * 8.0
				draw_rect(Rect2(Vector2(m + 10 + i * 16, s.y - m - 20 - h), Vector2(11, h)),
					(VERDE if senal > 0.85 else COL) if senal * 10.0 > i else Color(COL, 0.15))
			var tc := ROJO if tormenta > 0.75 else COL        # la tormenta se acerca (arriba a la derecha)
			var bp := Vector2(s.x - m - 270, m + 30)
			draw_circle(bp + Vector2(-34, 11), 30, SOMBRA)
			draw_rect(Rect2(bp, Vector2(250, 22)), SOMBRA)
			draw_rect(Rect2(bp + Vector2(3, 3), Vector2(244 * tormenta, 16)), Color(tc, 0.9 if tormenta < 0.75 else 0.6 + 0.4 * sin(t * 12.0)))
			draw_rect(Rect2(bp, Vector2(250, 22)), Color(tc, 0.8), false, 2)
			for i in 3:                                       # remolino
				draw_arc(bp + Vector2(-34, 4 + i * 9), 18.0 - i * 5.0, t * 5.0 + i, t * 5.0 + i + PI * 1.4, 16, tc, 3)
		elif fase in ["ensena", "repite", "pausa"]:
			for i in rondas:                                  # rondas: piramides (llenas = superadas)
				var p := Vector2(c.x + (i - (rondas - 1) * 0.5) * 74, 112)
				var pts := PackedVector2Array([p + Vector2(0, -26), p + Vector2(28, 20), p + Vector2(-28, 20)])
				if i < ronda:
					draw_colored_polygon(pts, Color(1.0, 0.8, 0.3))
				pts.append(pts[0])
				draw_polyline(pts, SOMBRA, 11.0)
				draw_polyline(pts, Color(1.0, 0.8, 0.3, 1.0 if i == ronda else 0.55), 5.0 if i == ronda else 3.0)
			for i in 3:                                       # fallos: cruces
				var p := Vector2(c.x + (i - 1) * 40, 166)
				var cf := ROJO if i < fallos else Color(1, 1, 1, 0.3)
				draw_circle(p, 16, SOMBRA)
				draw_line(p + Vector2(-9, -9), p + Vector2(9, 9), cf, 4)
				draw_line(p + Vector2(-9, 9), p + Vector2(9, -9), cf, 4)
			for i in largo:                                   # cuantas losas van / faltan
				var p := Vector2(c.x + (i - (largo - 1) * 0.5) * 38, s.y - m - 34)
				draw_circle(p, 17, SOMBRA)
				if i < hechas:
					draw_circle(p, 13, VERDE if fase == "repite" else Color(1.0, 0.8, 0.3))
				else:
					draw_arc(p, 12, 0, TAU, 24, COL, 3)
			if fase == "repite":
				_reloj(Vector2(s.x - m - 74, 190))
				for i in teclas.size():
					var w := _ancho(str(i + 1), 52)
					_txt(teclas[i][0] + Vector2(-w * 0.5, 0), str(i + 1), 52, teclas[i][1])

	## Reloj de arena: arriba lo que queda, abajo el monton que crece
	func _reloj(p: Vector2) -> void:
		var a := 44.0
		var h := 82.0
		var k := clampf(reloj, 0.0, 1.0)
		var ca := ROJO if k < 0.3 else Color(1.0, 0.8, 0.35)
		draw_rect(Rect2(p - Vector2(a + 18, h + 14), Vector2(a + 18, h + 14) * 2.0), SOMBRA)
		if k > 0.01:
			var y0 := -h * k
			var x0 := a * k
			draw_colored_polygon(PackedVector2Array([p + Vector2(-x0, y0), p + Vector2(x0, y0), p]), ca)
			draw_line(p, p + Vector2(0, h), Color(ca, 0.8), 3)
		if k < 0.99:
			var q := 1.0 - k
			draw_colored_polygon(PackedVector2Array([p + Vector2(-a * minf(1.0, q * 1.4 + 0.1), h), p + Vector2(a * minf(1.0, q * 1.4 + 0.1), h), p + Vector2(0, h - h * 0.8 * q)]), ca)
		var marco := PackedVector2Array([p + Vector2(-a, -h), p + Vector2(a, -h), p + Vector2(4, 0), p + Vector2(a, h), p + Vector2(-a, h), p + Vector2(-4, 0), p + Vector2(-a, -h)])
		draw_polyline(marco, COL, 4.0)
		for y in [-h, h]:
			draw_line(p + Vector2(-a - 10, y), p + Vector2(a + 10, y), COL, 9)


# ===================================================================== inicio ====
func _ready() -> void:
	_rng.randomize()
	base_dir = ProjectSettings.globalize_path("res://") if OS.has_feature("editor") \
		else OS.get_executable_path().get_base_dir() + "/"
	for a in OS.get_cmdline_user_args():
		if a == "--autocaza":
			_auto = true
		elif a.begins_with("--fallar="):
			_fallar = int(a.get_slice("=", 1))
		elif a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
	_tutorial = not bool(_leer_progreso().get("tutorial_guiza", false))
	_mundo()
	_ui()
	bicho = Luchador.new()
	add_child(bicho)
	bicho.gain_db = -4.0
	bicho.cargar(base_dir.path_join(PUP))
	bicho.escala = TAM
	bicho.cuerpo.scale = Vector3.ONE * TAM
	bicho.visible = false
	_barajar()
	_decir("¿Cuál es su casco?", "Apunta con el visor y sigue la señal. La que tiembla está viva. Clic para desenterrarla.")
	_doctora("«Una de esas pirámides no es una reliquia. Fíjate bien: de vez en cuando respira.»")
	if _tutorial:
		_abrir_tarjeta(_raton_visor)
	else:
		_raton_visor()


func _leer_progreso() -> Dictionary:
	if FileAccess.file_exists(PROGRESO):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if d is Dictionary:
			return d
	return {}


func _raton_visor() -> void:
	if not _auto:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


# ===================================================================== mundo ====
const RUIDO := """
float h2(vec2 p) { p = fract(p * vec2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
float ruido2(vec2 x) {
	vec2 i = floor(x); vec2 f = fract(x); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y);
}
"""

## Altura de la arena: llana alrededor (r < 9 m) y dunas a lo lejos. La misma cuenta que el shader del suelo
func _suelo(x: float, z: float) -> float:
	var r := Vector2(x, z).length()
	var lejos := smoothstep(9.0, 26.0, r)
	return 0.05 * sin(x * 0.9 + 0.5) * cos(z * 0.8) + lejos * (1.1 * sin(x * 0.16 + 1.3) * cos(z * 0.13) + 0.6 * sin(x * 0.31 - z * 0.22))


func _mundo() -> void:
	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()                 # atardecer
	sm.sky_top_color = Color("#27348a")
	sm.sky_horizon_color = Color("#ff9450")
	sm.sky_curve = 0.22
	sm.sky_energy_multiplier = 0.9
	sm.ground_bottom_color = Color("#8a5a30")
	sm.ground_horizon_color = Color("#f0a860")
	sm.sun_angle_max = 12.0
	sky.sky_material = sm
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#a58fc0")
	env.ambient_light_energy = 0.5
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.fog_enabled = true
	env.fog_light_color = Color("#e08a58")
	env.fog_density = 0.0035
	env.fog_sky_affect = 0.0
	env.glow_enabled = true
	env.glow_intensity = 0.5
	env.glow_bloom = 0.05
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sol := DirectionalLight3D.new()
	sol.light_color = Color("#ffbe85")
	sol.light_energy = 1.15
	sol.shadow_enabled = true
	sol.directional_shadow_max_distance = 40.0
	sol.rotation_degrees = Vector3(-24, -128, 0)          # bajo y por delante a un lado: sombras largas hacia ti
	add_child(sol)
	var relleno := DirectionalLight3D.new()               # desde tu lado: que se le vea la cara
	relleno.light_color = Color("#ffe6c8")
	relleno.light_energy = 0.38
	relleno.rotation_degrees = Vector3(-28, 24, 0)
	add_child(relleno)
	cam = Camera3D.new()
	cam.fov = 62
	cam.far = 500.0
	cam.position = Vector3(0, ALTURA_OJO, 0)
	add_child(cam)
	cam.current = true
	_arena()
	# las tres grandes, al fondo
	for g in [[Vector3(-34, 0, -88), 46.0, 12.0], [Vector3(22, 0, -112), 52.0, 12.0], [Vector3(62, 0, -86), 24.0, 12.0]]:
		var p := _piramide(g[1] * 0.78, g[1] * 0.62, _mat_ladrillo(Color("#b98350"), 2.2))
		p.position = g[0] + Vector3(0, -2.5, 0)
		p.rotation_degrees.y = g[2]
		add_child(p)
	_ruinas()
	_polvo = CPUParticles3D.new()                         # granos que lleva el viento
	_polvo.amount = 160
	_polvo.lifetime = 5.0
	_polvo.preprocess = 5.0
	_polvo.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	_polvo.emission_box_extents = Vector3(12, 2.0, 5)
	_polvo.position = Vector3(-4, 1.6, -9)
	_polvo.direction = Vector3(1, 0.05, 0.2)
	_polvo.spread = 8.0
	_polvo.gravity = Vector3.ZERO
	_polvo.initial_velocity_min = 1.0
	_polvo.initial_velocity_max = 2.6
	_polvo.mesh = _grano(0.012, Color(1.0, 0.85, 0.6, 0.5))
	add_child(_polvo)
	for i in 4:
		_losa(i)
	pedestal = Node3D.new()                               # tronco de piramide: sube de la arena con el encima
	var base := MeshInstance3D.new()
	var tr := CylinderMesh.new()
	tr.top_radius = 0.72; tr.bottom_radius = 1.0; tr.height = PEDESTAL + 0.5; tr.radial_segments = 4; tr.rings = 1
	base.mesh = tr
	base.material_override = _mat_ladrillo(Color("#a87a4a"), 0.22)
	base.position.y = (PEDESTAL - 0.5) * 0.5
	base.rotation.y = PI / 4.0
	pedestal.add_child(base)
	pedestal.position = SITIO + Vector3(0, -1.4, 0)
	add_child(pedestal)


func _grano(r: float, col: Color) -> SphereMesh:
	var s := SphereMesh.new()
	s.radius = r; s.height = r * 2.0
	s.radial_segments = 6; s.rings = 3
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.vertex_color_use_as_albedo = true
	m.albedo_color = col
	s.material = m
	return s


func _arena() -> void:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(260, 260)
	pm.subdivide_width = 240; pm.subdivide_depth = 240
	mi.mesh = pm
	var sh := Shader.new()
	sh.code = "shader_type spatial;\nrender_mode diffuse_burley;\n" + RUIDO + """
varying vec3 wp;
float alt(vec2 p) {
	float lejos = smoothstep(9.0, 26.0, length(p));
	return 0.05 * sin(p.x * 0.9 + 0.5) * cos(p.y * 0.8) + lejos * (1.1 * sin(p.x * 0.16 + 1.3) * cos(p.y * 0.13) + 0.6 * sin(p.x * 0.31 - p.y * 0.22));
}
void vertex() {
	VERTEX.y = alt(VERTEX.xz);
	float e = 0.3;
	NORMAL = normalize(vec3(alt(VERTEX.xz - vec2(e, 0)) - alt(VERTEX.xz + vec2(e, 0)), 2.0 * e, alt(VERTEX.xz - vec2(0, e)) - alt(VERTEX.xz + vec2(0, e))));
	wp = VERTEX;
}
void fragment() {
	float d = length(wp.xz);
	float cerca = 1.0 - smoothstep(8.0, 30.0, d);
	// ondas que peina el viento: se deforman con el ruido y se borran a lo lejos
	float fase = wp.x * 7.0 + wp.z * 2.4 + 5.0 * ruido2(wp.xz * 0.45) + 1.6 * ruido2(wp.xz * 1.7);
	float onda = sin(fase);
	vec3 n = normalize(vec3(-cos(fase) * 0.17 * cerca, 1.0, -cos(fase) * 0.06 * cerca));
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(n + (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz - vec3(0, 1, 0)), 0.0)).xyz);
	float g = ruido2(wp.xz * 90.0);
	vec3 c = mix(vec3(0.50, 0.265, 0.115), vec3(0.70, 0.42, 0.20), 0.5 + 0.25 * onda * cerca + 0.35 * (ruido2(wp.xz * 0.5) - 0.5));
	ALBEDO = c * (0.93 + 0.14 * g * cerca);
	ROUGHNESS = 0.95;
	SPECULAR = 0.15;
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	mi.material_override = m
	mi.extra_cull_margin = 4.0
	add_child(mi)


## Piramide de base cuadrada (lado x alto), con las caras planas y UV por cara
func _piramide(lado: float, alto: float, mat: Material) -> MeshInstance3D:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var h := lado * 0.5
	var e := [Vector3(-h, 0, h), Vector3(h, 0, h), Vector3(h, 0, -h), Vector3(-h, 0, -h)]
	for i in 4:
		var a: Vector3 = e[i]
		var b: Vector3 = e[(i + 1) % 4]
		var p := Vector3(0, alto, 0)
		st.set_normal((b - a).cross(p - a).normalized())
		st.set_uv(Vector2(0, 0)); st.add_vertex(a)
		st.set_uv(Vector2(0.5, 1)); st.add_vertex(p)
		st.set_uv(Vector2(1, 0)); st.add_vertex(b)
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = mat
	return mi


## Hiladas de bloques (piedra o placas de oro): tam = metros por hilada
func _mat_ladrillo(col: Color, tam: float, oro := false) -> ShaderMaterial:
	var sh := Shader.new()
	sh.code = "shader_type spatial;\nrender_mode cull_disabled;\n" + RUIDO + """
uniform vec3 col : source_color;
uniform float tam = 1.0;
uniform float oro = 0.0;
uniform float brillo = 0.0;
varying vec3 o;
void vertex() { o = VERTEX; }
void fragment() {
	float y = o.y / tam;
	float fila = floor(y);
	float x = (o.x + o.z) / (tam * 1.7) + 0.5 * mod(fila, 2.0);
	vec2 f = vec2(fract(x), fract(y));
	float junta = max(smoothstep(0.06, 0.0, min(f.x, 1.0 - f.x) * 1.7), smoothstep(0.08, 0.0, min(f.y, 1.0 - f.y)));
	float v = h2(vec2(floor(x), fila) + 3.0);
	vec3 c = col * (0.86 + 0.24 * v) * (1.0 - 0.45 * junta);
	c *= 0.92 + 0.16 * ruido2(o.xy * 6.0 / tam);
	ALBEDO = c;
	METALLIC = oro * 0.55;
	ROUGHNESS = mix(0.95, 0.38, oro);
	EMISSION = col * (brillo + 0.10 * oro);
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	m.set_shader_parameter("col", col)
	m.set_shader_parameter("tam", tam)
	m.set_shader_parameter("oro", 1.0 if oro else 0.0)
	return m


## Columnas rotas a los lados y un par de palmeras: dan escala y no tapan el centro
func _ruinas() -> void:
	var piedra := _mat_ladrillo(Color("#b48a5c"), 0.55)
	for d in [[-7.6, -9.5, 3.4, 0.0], [-9.4, -12.5, 4.6, 0.0], [8.2, -10.2, 2.2, 0.0], [10.0, -13.5, 4.8, 0.0], [6.4, -14.0, 0.0, 82.0]]:
		var c := MeshInstance3D.new()
		var cy := CylinderMesh.new()
		var alto: float = d[2] if d[2] > 0.0 else 3.4
		cy.top_radius = 0.46; cy.bottom_radius = 0.54; cy.height = alto
		cy.radial_segments = 14
		c.mesh = cy
		c.material_override = piedra
		c.position = Vector3(d[0], _suelo(d[0], d[1]) + (alto * 0.5 - 0.2 if d[3] == 0.0 else 0.35), d[1])
		c.rotation_degrees = Vector3(_rng.randf_range(-4, 4), 0, d[3] + _rng.randf_range(-4, 4))
		add_child(c)
	var tronco := StandardMaterial3D.new()
	tronco.albedo_color = Color("#7a5534"); tronco.roughness = 1.0
	var hoja := StandardMaterial3D.new()
	hoja.albedo_color = Color("#5d8a3a"); hoja.roughness = 1.0
	hoja.cull_mode = BaseMaterial3D.CULL_DISABLED
	for d in [Vector3(-12.5, 0, -15.0), Vector3(-14.0, 0, -16.5), Vector3(14.5, 0, -17.0)]:
		var palma := Node3D.new()
		palma.position = Vector3(d.x, _suelo(d.x, d.z) - 0.1, d.z)
		palma.rotation = Vector3(0, _rng.randf() * TAU, _rng.randf_range(-0.12, 0.12))
		add_child(palma)
		var tr := MeshInstance3D.new()
		var ct := CylinderMesh.new()
		ct.top_radius = 0.13; ct.bottom_radius = 0.24; ct.height = 4.6; ct.radial_segments = 8
		tr.mesh = ct
		tr.material_override = tronco
		tr.position.y = 2.3
		palma.add_child(tr)
		for i in 9:                                       # hojas: tiras que se arquean hacia abajo
			var st := SurfaceTool.new()
			st.begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
			for k in 7:
				var f := k / 6.0
				var an := 0.32 * sin(PI * minf(1.0, f * 0.9 + 0.1))
				var q := Vector3(0, 0.75 * f - 1.75 * f * f, 2.3 * f)
				st.set_normal(Vector3.UP); st.add_vertex(q + Vector3(-an, -0.08, 0))
				st.set_normal(Vector3.UP); st.add_vertex(q + Vector3(an, -0.08, 0))
			var h := MeshInstance3D.new()
			h.mesh = st.commit()
			h.material_override = hoja
			h.position.y = 4.55
			h.rotation.y = TAU * i / 9.0
			palma.add_child(h)


## Losa de piedra con su jeroglifico (sol, agua, ojo, piramide); empieza enterrada
func _losa(i: int) -> void:
	var n := Node3D.new()
	var x: float = LOSAS_X[i]
	n.position = Vector3(x, -2.0, -4.25 + 0.22 * absf(x))
	n.rotation.y = atan2(-n.position.x, -n.position.z) * 0.8      # de cara a ti
	add_child(n)
	var b := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(1.0, 1.24, 0.22)
	b.mesh = bm
	b.position.y = 0.5
	b.material_override = _mat_ladrillo(Color("#a87a4a"), 2.6)
	n.add_child(b)
	var q := MeshInstance3D.new()
	var qm := QuadMesh.new()
	qm.size = Vector2(0.86, 1.08)
	q.mesh = qm
	q.position = Vector3(0, 0.5, 0.116)
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode unshaded;
uniform int tipo = 0;
uniform vec3 col : source_color;
uniform float k = 0.0;         // 0 tallado y apagado, 1 encendido
float linea(vec2 p, vec2 a, vec2 b) {
	vec2 pa = p - a, ba = b - a;
	return length(pa - ba * clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0));
}
void fragment() {
	vec2 p = (UV - 0.5) * vec2(2.0, -2.5);
	float d = 9.0;
	if (tipo == 0) {                               // SOL: disco, aro y ocho rayos
		float r = length(p);
		d = min(r - 0.2, abs(r - 0.36) - 0.03);
		float a = mod(atan(p.y, p.x) + 0.3927, 0.7854) - 0.3927;
		vec2 q = r * vec2(cos(a), sin(a));
		d = min(d, linea(q, vec2(0.5, 0.0), vec2(0.7, 0.0)) - 0.045);
	} else if (tipo == 1) {                        // AGUA: tres ondas en zigzag
		for (int i = -1; i <= 1; i++) {
			float y = p.y - float(i) * 0.36;
			float z = abs(fract(p.x * 1.9 + 0.25) - 0.5) * 0.44 - 0.11;
			d = min(d, max(abs(y - z) * 0.77 - 0.055, abs(p.x) - 0.7));
		}
	} else if (tipo == 2) {                        // OJO (Udyat): almendra, pupila, ceja y lagrima
		vec2 e = vec2(p.x, p.y - 0.1);
		float alm = max(length(e - vec2(0.0, -0.42)) - 0.74, length(e - vec2(0.0, 0.42)) - 0.74);
		d = min(abs(alm) - 0.04, length(e) - 0.15);
		d = min(d, max(abs(length(e - vec2(0.0, -0.5)) - 1.0) - 0.045, max(-e.y + 0.24, abs(e.x) - 0.6)));
		d = min(d, linea(p, vec2(-0.08, -0.2), vec2(-0.2, -0.66)) - 0.04);
		d = min(d, abs(length(p - vec2(0.34, -0.5)) - 0.13) - 0.035);
		d = min(d, linea(p, vec2(0.05, -0.2), vec2(0.24, -0.4)) - 0.04);
	} else {                                       // PIRAMIDE con su puerta y el sol naciente
		float l1 = linea(p, vec2(-0.68, -0.5), vec2(0.0, 0.5));
		float l2 = linea(p, vec2(0.68, -0.5), vec2(0.0, 0.5));
		float l3 = linea(p, vec2(-0.68, -0.5), vec2(0.68, -0.5));
		d = min(min(l1, l2), l3) - 0.05;
		d = min(d, linea(p, vec2(-0.34, 0.0), vec2(0.34, 0.0)) - 0.035);
		d = min(d, max(abs(p.x) - 0.12, abs(p.y + 0.34) - 0.17));
		d = min(d, length(p - vec2(0.0, 0.78)) - 0.1);
	}
	float forma = smoothstep(0.02, -0.02, d);
	float halo = exp(-max(d, 0.0) * 6.0) * k;
	vec2 bq = abs(UV - 0.5) * 2.0;
	float marco = smoothstep(0.88, 0.92, max(bq.x, bq.y)) - smoothstep(0.96, 1.0, max(bq.x, bq.y));
	vec3 fondo = mix(vec3(0.40, 0.27, 0.16), col * 0.35, k * 0.7);
	vec3 tallado = mix(col * 0.62, mix(col, vec3(1.0), 0.45) * 1.5, k);
	ALBEDO = mix(fondo, tallado, max(forma, marco * 0.8)) + col * halo * 0.9;
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	m.set_shader_parameter("tipo", i)
	m.set_shader_parameter("col", COL_LOSA[i])
	q.material_override = m
	n.add_child(q)
	var luz := OmniLight3D.new()
	luz.light_color = COL_LOSA[i]
	luz.light_energy = 0.0
	luz.omni_range = 2.4
	luz.position = Vector3(0, 0.6, 0.7)
	n.add_child(luz)
	losas.append({"nodo": n, "mat": m, "luz": luz, "brillo": 0.0})


# ==================================================================== rastreo ====
## Reparte las piramides (una es su casco) y calma la tormenta
func _barajar() -> void:
	for p in piramides:
		p.nodo.queue_free()
	piramides.clear()
	tormenta = 0.0
	apuntada = -1
	buena = _rng.randi() % N_PIRAMIDES
	var angulos: Array = []
	for i in N_PIRAMIDES:
		angulos.append(-72.0 + 144.0 * i / (N_PIRAMIDES - 1) + _rng.randf_range(-5.0, 5.0))
	for i in N_PIRAMIDES:
		var a := deg_to_rad(float(angulos[i]))
		var r := _rng.randf_range(4.2, 5.4) if i % 2 == 0 else _rng.randf_range(6.0, 7.8)
		var pos := Vector3(sin(a) * r, 0, -cos(a) * r)
		pos.y = _suelo(pos.x, pos.z) - 0.05
		var alto := _rng.randf_range(0.40, 0.5)
		var m := _mat_ladrillo(Color("#f2b136"), 0.15, true)
		var n := Node3D.new()
		n.position = pos
		n.rotation = Vector3(_rng.randf_range(-0.1, 0.1), _rng.randf() * TAU, _rng.randf_range(-0.1, 0.1))
		n.add_child(_piramide(alto * 1.25, alto, m))
		var monton := MeshInstance3D.new()                  # arena amontonada a su alrededor
		var sp := SphereMesh.new()
		sp.radius = alto * 1.15; sp.height = alto * 0.5
		monton.mesh = sp
		var ma := StandardMaterial3D.new()
		ma.albedo_color = Color("#a4622c"); ma.roughness = 1.0
		monton.material_override = ma
		monton.position.y = -0.05
		n.add_child(monton)
		add_child(n)
		piramides.append({"nodo": n, "pos": pos, "alto": alto, "viva": true, "mat": m})
	_temblor_t = _rng.randf_range(2.0, 3.5)


func _punto(i: int) -> Vector3:
	return piramides[i].pos + Vector3(0, float(piramides[i].alto) * 0.45, 0)


func _rastreo(delta: float) -> void:
	var fwd := -cam.global_basis.z
	if _auto:                                               # pruebas: gira hacia la buena y hace clic
		var meta := buena
		if _fallar > 0 and piramides[(buena + 1) % N_PIRAMIDES].viva:
			meta = (buena + 1) % N_PIRAMIDES
		var d := _punto(meta) - cam.global_position
		yaw = move_toward(yaw, rad_to_deg(atan2(-d.x, -d.z)), 60.0 * delta)
		pitch = move_toward(pitch, rad_to_deg(atan2(d.y, Vector2(d.x, d.z).length())), 30.0 * delta)
		_auto_t += delta
		if apuntada == meta and _auto_t > 2.0:
			_auto_t = 0.0
			_desenterrar(meta)
			return
	var a := rad_to_deg(fwd.angle_to((_punto(buena) - cam.global_position).normalized()))
	senal = clampf(1.0 - a / 60.0, 0.0, 1.0)
	_beep_t -= delta
	if _beep_t <= 0.0:
		_beep_t = lerpf(1.1, 0.12, pow(senal, 1.5))
		sfx_beep.pitch_scale = 0.7 + 0.7 * senal
		sfx_beep.play()
	# a cual apuntas
	apuntada = -1
	var mejor := 5.0
	for i in N_PIRAMIDES:
		if piramides[i].viva:
			var g := rad_to_deg(fwd.angle_to((_punto(i) - cam.global_position).normalized()))
			if g < mejor:
				mejor = g
				apuntada = i
	for i in N_PIRAMIDES:
		if piramides[i].viva:
			piramides[i].mat.set_shader_parameter("brillo", 0.35 if i == apuntada else 0.0)
	# la suya tiembla cada pocos segundos
	_temblor_t -= delta
	if _temblor_t <= 0.0:
		_temblor_t = _rng.randf_range(3.2, 5.5)
		_tiembla = 0.7
		_salpica(piramides[buena].pos, 14, 0.7)
		bicho._sfx("arena_suave", -8.0)
	_tiembla = maxf(0.0, _tiembla - delta)
	var nb: Node3D = piramides[buena].nodo
	nb.get_child(0).rotation = Vector3(sin(_t * 47.0), 0, cos(_t * 41.0)) * 0.09 * _tiembla
	nb.get_child(0).position.y = 0.05 * _tiembla
	# la tormenta
	tormenta += delta / T_TORMENTA
	if tormenta >= 1.0:
		_entierra()


func _desenterrar(i: int) -> void:
	if fase != "rastreo" or i < 0 or not piramides[i].viva:
		return
	if i == buena:
		_aparecer()
		return
	# una reliquia: se deshace en arena y la tormenta se acerca
	var p: Dictionary = piramides[i]
	p.viva = false
	_fallar = maxi(0, _fallar - 1)
	_salpica(p.pos, 40, 1.4)
	bicho._sfx("arena_rasca", 0.0)
	sfx_mal.play()
	var tw := create_tween()
	tw.tween_property(p.nodo, "position:y", p.pos.y - 0.7, 0.6).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.tween_callback(func(): if is_instance_valid(p.nodo): p.nodo.visible = false)
	tormenta = minf(1.0, tormenta + CASTIGO)
	_decir("Solo era una reliquia", "La tormenta de arena se acerca. Busca la que tiembla.")
	_callar(1.8)


## La tormenta pasa por encima: velo de arena y las piramides cambian de sitio
func _entierra() -> void:
	fase = "pausa_tormenta"
	bicho._sfx("tormenta", 4.0)
	_decir("¡Tormenta de arena!", "Lo ha enterrado todo: vuelve a buscar")
	var tw := create_tween()
	tw.tween_property(velo, "color:a", 0.96, 0.8)
	tw.tween_callback(_barajar)
	tw.tween_interval(0.5)
	tw.tween_property(velo, "color:a", 0.0, 1.0)
	tw.tween_callback(func():
		fase = "rastreo"
		_callar(0.5))


## Nube de arena que salta del suelo
func _salpica(pos: Vector3, n: int, fuerza: float) -> void:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.explosiveness = 0.9
	p.amount = n
	p.lifetime = 0.9
	p.mesh = _grano(0.045, Color(0.80, 0.55, 0.31, 0.9))
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.22 * fuerza
	p.direction = Vector3.UP
	p.spread = 48.0
	p.initial_velocity_min = 0.8 * fuerza
	p.initial_velocity_max = 2.4 * fuerza
	p.gravity = Vector3(0, -5.5, 0)
	p.scale_amount_min = 0.4
	p.scale_amount_max = 1.5
	add_child(p)
	p.global_position = pos + Vector3(0, 0.06, 0)
	p.emitting = true
	get_tree().create_timer(1.6).timeout.connect(p.queue_free)


# ================================================================== aparicion ====
func _aparecer() -> void:
	fase = "aparicion"
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var pos: Vector3 = piramides[buena].pos
	for p in piramides:                                    # las demas se hunden: ya no hacen falta
		create_tween().tween_property(p.nodo, "position:y", p.pos.y - 0.8, 0.9 if p != piramides[buena] else 0.05)
	_salpica(pos, 90, 2.4)
	bicho._sfx("golpe_arena", 0.0)
	flash.color = Color(1, 0.9, 0.7, 0.7)
	create_tween().tween_property(flash, "color:a", 0.0, 0.6)
	bicho.visible = true
	bicho.position = pos + Vector3(0, -1.0, 0)
	_mirar_a(cam.global_position)
	bicho.reproducir("idle_action")
	var sitio := SITIO + Vector3(0, _suelo(SITIO.x, SITIO.z), 0)
	var tw := create_tween()                               # sale de un brinco, y otro hasta su sitio
	tw.tween_method(func(k: float): bicho.position = pos + Vector3(0, -1.0 + k * 1.0 + sin(PI * k) * 0.9, 0), 0.0, 1.0, 0.7)
	tw.tween_callback(func():
		_salpica(pos, 30, 1.2)
		bicho._sfx("pisada_3", 0.0))
	tw.tween_interval(0.5)
	tw.tween_callback(func(): bicho.reproducir("dodge", 1.2, 0.1))
	tw.tween_method(func(k: float): bicho.position = pos.lerp(sitio, k) + Vector3(0, sin(PI * k) * 1.1, 0), 0.0, 1.0, 0.75)
	tw.tween_callback(func():
		_salpica(sitio, 40, 1.5)
		bicho._sfx("golpe_arena", -4.0)
		_mirar_a(cam.global_position)
		bicho.reproducir("victory", 1.35, 0.15))
	tw.tween_interval(2.9)
	tw.tween_callback(_levantar_losas)
	_decir("¡Un Pharadrax salvaje!", "")
	_doctora("«¡Un guardián de las pirámides! No quiere pelear: te va a poner a prueba.»")
	if musica:
		musica.play()
		create_tween().tween_property(musica, "volume_db", -9.0, 1.5)


func _levantar_losas() -> void:
	bicho.reproducir("idle", 1.0, 0.3)
	sfx_suben.play()
	_decir("La prueba de la pirámide", "Mira qué losas señala… y repite el orden")
	for i in 4:
		var n: Node3D = losas[i].nodo
		var y := _suelo(n.position.x, n.position.z)
		var tw := create_tween()
		tw.tween_interval(0.14 * i)
		tw.tween_callback(_salpica.bind(Vector3(n.position.x, y, n.position.z), 26, 1.0))
		tw.tween_property(n, "position:y", y, 0.9).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	var y0 := _suelo(SITIO.x, SITIO.z)
	var ptw := create_tween().set_parallel()                # el pedestal le sube
	ptw.tween_property(pedestal, "position:y", y0, 1.1).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	ptw.tween_method(func(y: float): bicho.position.y = maxf(y0, y + PEDESTAL), y0 - 1.4, y0, 1.1).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	ronda = 0
	fallos = 0
	fase = "pausa"
	get_tree().create_timer(2.4).timeout.connect(_ensenar)


# ===================================================================== prueba ====
## Orden nuevo (nunca la misma losa tres veces seguidas) y Pharadrax lo va marcando a cabezazos
func _ensenar() -> void:
	if fase != "pausa":
		return
	orden.clear()
	for i in int(RONDAS[ronda]):
		var n := _rng.randi() % 4
		while i >= 1 and n == orden[i - 1] and (i < 2 or n == orden[i - 2] or _rng.randf() < 0.6):
			n = _rng.randi() % 4
		orden.append(n)
	paso = 0
	_paso_t = 0.5
	fase = "ensena"
	_decir("Mira con atención", "%d losas" % orden.size())
	_callar(1.4)


func _tick_ensena(delta: float) -> void:
	_paso_t -= delta
	if _paso_t > 0.0:
		return
	if paso >= orden.size():
		fase = "repite"
		paso = 0
		reloj = 1.0
		_auto_t = 0.0
		_mirar_suave(cam.global_position)
		bicho.reproducir("idle", 1.0, 0.25)
		_decir("¡Te toca!", "Repite el orden: clic en las losas o teclas 1 a 4")
		_callar(1.2)
		return
	var i: int = orden[paso]
	var cada: float = PASO[ronda]
	_mirar_suave(losas[i].nodo.global_position, cada * 0.3)
	# el cabezazo ya cogido en alto: conecta a 1,40 s de su animacion, justo cuando se enciende la losa
	var vel := 1.5 / cada
	var espera := cada * 0.42
	bicho.reproducir("ataque_pisoton", vel, 0.1)
	bicho.ap.seek(1.40 - espera * vel, true)
	bicho._last_anim = ""                                  # (sin los sonidos del ataque: manda la nota de la losa)
	get_tree().create_timer(espera).timeout.connect(func():
		if fase == "ensena":
			_encender(i, cada * 0.6))
	paso += 1
	_paso_t = cada if paso < orden.size() else cada + 0.45


func _encender(i: int, dur := 0.35, fuerte := true) -> void:
	losas[i].brillo = 1.0
	losas[i].dur = dur
	if fuerte:
		sfx_losa[i].play()
	var n: Node3D = losas[i].nodo
	_salpica(Vector3(n.position.x, _suelo(n.position.x, n.position.z), n.position.z + 0.2), 8, 0.6)


func _pulsar(i: int) -> void:
	if fase != "repite" or i < 0:
		return
	if i != orden[paso]:
		_fallo("¡Esa no era!")
		return
	_encender(i, 0.3)
	paso += 1
	if paso < orden.size():
		return
	# ronda superada
	ronda += 1
	fase = "pausa"
	sfx_captura.play()
	if ronda >= RONDAS.size():
		_superada()
		return
	bicho.reproducir("idle_action", 1.3, 0.15)
	_decir(["¡Bien!", "¡Muy bien!", "¡Una más!"][mini(ronda - 1, 2)], "Ronda %d de %d" % [ronda + 1, RONDAS.size()])
	get_tree().create_timer(2.3).timeout.connect(_ensenar)


func _fallo(porque: String) -> void:
	fallos += 1
	_fallos_tot += 1
	_fallar = maxi(0, _fallar - 1)
	fase = "pausa"
	sfx_mal.play()
	flash.color = Color(1, 0.3, 0.2, 0.35)
	create_tween().tween_property(flash, "color:a", 0.0, 0.5)
	bicho.reproducir("ataque_pisoton", 1.5, 0.1)           # se enfada: cabezazo al suelo
	bicho._sfx("grunido_ataque", 0.0)
	_temblor()
	if fallos >= FALLOS_MAX:
		_decir(porque, "Ha perdido el respeto por ti")
		get_tree().create_timer(1.5).timeout.connect(_escapa)
		return
	_decir(porque, "Fallo %d / %d · te enseña un orden nuevo" % [fallos, FALLOS_MAX])
	get_tree().create_timer(2.2).timeout.connect(_ensenar)


func _tick_repite(delta: float) -> void:
	reloj -= delta / (TIEMPO_BASE + TIEMPO_LOSA * orden.size())
	if reloj <= 0.0:
		_fallo("¡Se acabó el tiempo!")
		return
	if _auto:
		_auto_t += delta
		if _auto_t > 0.55:
			_auto_t = 0.0
			_pulsar((orden[paso] + 1) % 4 if _fallar > 0 else orden[paso])


## Tres fallos: se entierra, las losas bajan y hay que volver a encontrarlo
func _escapa() -> void:
	fase = "escapa"
	_doctora("«Se ha vuelto a enterrar. Míralo con calma: fíjate en el color y en la nota de cada losa.»")
	_decir("Se ha enterrado…", "Encuentra su casco otra vez")
	_salpica(bicho.position, 90, 2.0)
	bicho._sfx("arena_rasca", 2.0)
	bicho.reproducir("shield", 1.0, 0.1)
	var tw := create_tween()
	tw.tween_property(bicho, "position:y", -1.6, 0.9).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.parallel().tween_property(pedestal, "position:y", -1.6, 1.1).set_delay(0.2)
	for l in losas:
		tw.parallel().tween_property(l.nodo, "position:y", -2.0, 1.1).set_delay(0.3)
	tw.tween_interval(0.6)
	tw.tween_property(velo, "color:a", 0.96, 0.6)
	tw.tween_callback(func():
		bicho.visible = false
		_barajar()
		yaw = 0.0
		pitch = -9.0)
	tw.tween_property(velo, "color:a", 0.0, 0.8)
	tw.tween_callback(func():
		fase = "rastreo"
		_auto_t = 0.0
		_callar(0.6)
		_raton_visor())


# ==================================================================== captura ====
func _superada() -> void:
	_decir("¡Prueba superada!", "Te has ganado su respeto")
	_doctora("«¡Increíble! Se inclina ante ti… ¡Ahora!»")
	_mirar_suave(cam.global_position)
	bicho.reproducir("victory", 1.1, 0.2)
	for i in 4:
		get_tree().create_timer(0.16 * i).timeout.connect(_encender.bind(i, 1.4))
	var tw := create_tween()
	tw.tween_interval(1.5)
	for l in losas:
		tw.parallel().tween_property(l.nodo, "position:y", -2.0, 1.2).set_delay(1.4)
	tw.tween_interval(0.9)
	tw.tween_callback(func(): fase = "captura")
	tw.tween_interval(0.3)
	tw.tween_callback(_capturado)


func _capturado() -> void:
	fase = "capturado"
	_poner_brillo()
	bicho.reproducir("idle", 1.0, 0.3)
	_decir("", "")
	CapturaLuz.transformar(self, bicho, bicho.position + Vector3(0, 0.45 * bicho.escala, 0), ORO, _brillo, func():
		bicho.visible = false
		flash.color = Color(1, 1, 1, 0.8)
		create_tween().tween_property(flash, "color:a", 0.0, 0.9)
		CapturaLuz.cartel(flash.get_parent(), "Pharadrax", "+%d chispas" % (_premio() if _nuevo else 10))
		_doctora("«¡Un Pharadrax! El guardián de las pirámides ahora te guarda a ti. Ya lo tienes en el bestiario.»"))
	_guardar()
	var fin := create_tween()
	fin.tween_interval(6.5)
	fin.tween_property(fundido, "color:a", 1.0, 1.0)
	if musica:
		fin.parallel().tween_property(musica, "volume_db", -80.0, 1.0)
	fin.tween_callback(func():
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		if _nuevo:                                        # NUEVO Luminimal: a su ficha del catalogo
			Engine.set_meta("cat_nuevo", "pharadrax")
			get_tree().change_scene_to_file("res://catalogo.tscn")
		else:
			get_tree().change_scene_to_file("res://mapa.tscn"))


## Mas chispas cuantos menos fallos
func _premio() -> int:
	return 50 + 10 * maxi(0, 3 - _fallos_tot)


func _guardar() -> void:
	var d := _leer_progreso()
	_nuevo = not bool(d.get("pharadrax", false))
	d["pharadrax"] = true
	d["tutorial_guiza"] = true
	d["chispas"] = int(d.get("chispas", 0)) + (_premio() if _nuevo else 10)
	var f := FileAccess.open(PROGRESO, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(d))


func _poner_brillo() -> void:
	if not _overlay.is_empty():
		return
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never;
uniform float k = 0.0;
void fragment() {
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 1.5);
	ALBEDO = mix(vec3(1.0, 0.8, 0.35), vec3(1.0), k) * (k * 1.6 + rim * k * 2.0);
}
"""
	for mi in bicho.model.find_children("*", "MeshInstance3D", true, false):
		var m := ShaderMaterial.new()
		m.shader = sh
		(mi as MeshInstance3D).material_overlay = m
		_overlay.append(m)


func _brillo(k: float) -> void:
	for m in _overlay:
		m.set_shader_parameter("k", k)


# ===================================================================== ayudas ====
func _mirar_a(p: Vector3) -> void:
	bicho.rotation.y = atan2(p.x - bicho.position.x, p.z - bicho.position.z)


func _mirar_suave(p: Vector3, dur := 0.35) -> void:
	var a := atan2(p.x - bicho.position.x, p.z - bicho.position.z)
	var de: float = bicho.rotation.y
	create_tween().tween_method(func(k: float): bicho.rotation.y = lerp_angle(de, a, k), 0.0, 1.0, dur).set_trans(Tween.TRANS_SINE)


func _temblor() -> void:
	var base := Vector3(0, ALTURA_OJO, 0)
	var tw := create_tween()
	for i in 7:
		tw.tween_property(cam, "position", base + Vector3(_rng.randf_range(-0.06, 0.06), _rng.randf_range(-0.05, 0.05), 0), 0.04)
	tw.tween_property(cam, "position", base, 0.05)


func _decir(t1: String, t2 := "") -> void:
	titulo.text = t1
	guia.text = t2
	for l in [titulo, guia]:
		l.modulate.a = 0.0
		create_tween().tween_property(l, "modulate:a", 1.0, 0.35)


func _callar(espera: float) -> void:
	var antes := titulo.text
	get_tree().create_timer(espera).timeout.connect(func():
		if titulo.text == antes:
			create_tween().tween_property(titulo, "modulate:a", 0.0, 0.5))


func _doctora(t: String) -> void:
	doctora.text = "Dra. Soler (radio): " + t


## La losa bajo el raton (o -1)
func _losa_en(pos: Vector2) -> int:
	var mejor := -1
	var md := INF
	for i in 4:
		var n: Node3D = losas[i].nodo
		var a := cam.unproject_position(n.to_global(Vector3(-0.56, 1.18, 0.12)))
		var b := cam.unproject_position(n.to_global(Vector3(0.56, -0.1, 0.12)))
		if Rect2(a, Vector2.ZERO).expand(b).grow(8).has_point(pos):
			var d := pos.distance_to((a + b) * 0.5)
			if d < md:
				md = d
				mejor = i
	return mejor


# ===================================================================== bucle ====
func _process(delta: float) -> void:
	_t += delta
	if not _pausa:
		match fase:
			"rastreo": _rastreo(delta)
			"ensena": _tick_ensena(delta)
			"repite": _tick_repite(delta)
	# la tormenta tine el aire y levanta polvo
	env.fog_density = lerpf(env.fog_density, 0.0035 + 0.05 * pow(tormenta, 2.0) * float(fase == "rastreo"), clampf(delta * 2.0, 0, 1))
	_polvo.speed_scale = 1.0 + 2.5 * tormenta * float(fase == "rastreo")
	# camara: en el rastreo la mueves tu; en la prueba se planta de frente
	if fase in ["rastreo", "pausa_tormenta"]:
		cam.rotation_degrees = Vector3(pitch, yaw, 0)
	else:
		var foco: Vector3 = SITIO + Vector3(0, 0.78, 0)
		if fase == "aparicion":
			foco = bicho.position + Vector3(0, 0.6, 0)
		var mira := cam.global_transform.looking_at(foco, Vector3.UP)
		cam.global_transform = cam.global_transform.interpolate_with(mira, clampf(delta * 3.5, 0, 1))
	cam.fov = lerpf(cam.fov, 62.0 if fase in ["rastreo", "pausa_tormenta", "aparicion"] else 58.0, clampf(delta * 2.0, 0, 1))
	# losas: se apagan solas; la que tienes debajo del raton se insinua
	var bajo := _losa_en(get_viewport().get_mouse_position()) if fase == "repite" and not _auto else -1
	hud.teclas.clear()
	for i in 4:
		var l: Dictionary = losas[i]
		l.brillo = maxf(0.0, l.brillo - delta / float(l.get("dur", 0.35)))
		var k: float = maxf(smoothstep(0.0, 0.45, l.brillo), 0.28 if i == bajo else 0.0)
		l.mat.set_shader_parameter("k", k)
		l.luz.light_energy = 3.5 * k
		hud.teclas.append([cam.unproject_position(l.nodo.to_global(Vector3(0, -0.02, 0.4))) + Vector2(0, 46), COL_LOSA[i]])
	hud.fase = fase
	hud.t = _t
	hud.senal = senal
	hud.tormenta = tormenta
	hud.mira_ok = apuntada >= 0
	hud.ronda = ronda
	hud.rondas = RONDAS.size()
	hud.largo = orden.size() if fase in ["ensena", "repite"] else 0
	hud.hechas = paso
	hud.fallos = fallos
	hud.reloj = reloj
	hud.queue_redraw()
	if not _capturas.is_empty() and _t >= _capturas[0]:
		var dir := base_dir.path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("guiza_%04.1f.png" % _capturas[0]))
		_capturas.pop_front()


# ==================================================================== entrada ====
func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_ESCAPE:
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
			get_tree().change_scene_to_file("res://mapa.tscn")
			return
		if not _pausa and event.keycode >= KEY_1 and event.keycode <= KEY_4:
			_pulsar(event.keycode - KEY_1)
		elif not _pausa and event.keycode >= KEY_KP_1 and event.keycode <= KEY_KP_4:
			_pulsar(event.keycode - KEY_KP_1)
	if _pausa:
		return
	if event is InputEventMouseMotion and fase == "rastreo" and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		yaw = clampf(yaw - event.relative.x * 0.12, -100.0, 100.0)
		pitch = clampf(pitch - event.relative.y * 0.12, -45.0, 20.0)
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
		if fase == "rastreo":
			_desenterrar(apuntada)
		elif fase == "repite":
			_pulsar(_losa_en(event.position))


# ========================================================================= UI ====
func _ui() -> void:
	var capa := CanvasLayer.new()
	add_child(capa)
	hud = Hud.new()
	hud.set_anchors_preset(Control.PRESET_FULL_RECT)
	hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(hud)
	titulo = _label(capa, 0.235, 64, Color("#ffe2a0"))
	guia = _label(capa, 0.235, 20, Color(1, 1, 1, 0.9))
	guia.offset_top = 86
	guia.add_to_group("ayuda")
	guia.visible = FiltroPsp.en_ayuda(self)
	doctora = _label(capa, 0.86, 20, Color("#ffe2a8"))
	doctora.add_to_group("ayuda")
	doctora.visible = FiltroPsp.en_ayuda(self)
	velo = _tapa(capa, Color(0.86, 0.62, 0.36, 0.0))
	flash = _tapa(capa, Color(1, 1, 1, 0))
	_crear_tarjeta(capa)
	fundido = _tapa(capa, Color(0, 0, 0, 1))
	create_tween().tween_property(fundido, "color:a", 0.0, 1.0)
	sfx_beep = _player("sfx/beep.wav", -10.0)
	sfx_captura = _player("sfx/captura.wav", -5.0)
	sfx_mal = _player("sfx/losa_mal.wav", -3.0)
	sfx_suben = _player("sfx/losas_suben.wav", -3.0)
	for i in 4:
		sfx_losa.append(_player("sfx/losa_%d.wav" % (i + 1), -4.0))
	var mp := base_dir.path_join("musica/beat_loop.mp3")
	if FileAccess.file_exists(mp):
		musica = AudioStreamPlayer.new()
		var st := AudioStreamMP3.load_from_file(mp)
		st.loop = true
		musica.stream = st
		musica.volume_db = -80.0
		add_child(musica)


func _tapa(capa: CanvasLayer, col: Color) -> ColorRect:
	var r := ColorRect.new()
	r.set_anchors_preset(Control.PRESET_FULL_RECT)
	r.color = col
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(r)
	return r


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


## Tarjeta de la primera vez: todo explicado de una; la caza espera hasta cerrarla
func _crear_tarjeta(capa: CanvasLayer) -> void:
	tarjeta = PanelContainer.new()
	tarjeta.set_anchors_preset(Control.PRESET_CENTER)
	tarjeta.grow_horizontal = Control.GROW_DIRECTION_BOTH
	tarjeta.grow_vertical = Control.GROW_DIRECTION_BOTH
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.13, 0.07, 0.03, 0.96)
	sb.border_color = ORO
	sb.set_border_width_all(3)
	sb.set_corner_radius_all(14)
	sb.content_margin_left = 34; sb.content_margin_right = 34; sb.content_margin_top = 26; sb.content_margin_bottom = 26
	tarjeta.add_theme_stylebox_override("panel", sb)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 18)
	tarjeta.add_child(v)
	var l := Label.new()
	l.text = TUTORIAL
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size.x = 700
	l.add_theme_font_size_override("font_size", 21)
	l.add_theme_constant_override("line_spacing", 7)
	v.add_child(l)
	tarjeta_btn = Button.new()
	tarjeta_btn.text = Ic.OK
	tarjeta_btn.custom_minimum_size = Vector2(0, 80)
	tarjeta_btn.add_theme_font_size_override("font_size", 52)
	for e in [["normal", 0.2], ["hover", 0.38], ["pressed", 0.5], ["focus", 0.2]]:
		var b := StyleBoxFlat.new()
		b.bg_color = Color(ORO, e[1])
		b.border_color = ORO
		b.set_border_width_all(2)
		b.set_corner_radius_all(10)
		tarjeta_btn.add_theme_stylebox_override(e[0], b)
	tarjeta_btn.pressed.connect(_cerrar_tarjeta)
	v.add_child(tarjeta_btn)
	tarjeta.visible = false
	capa.add_child(tarjeta)


func _abrir_tarjeta(despues: Callable) -> void:
	_pausa = true
	_al_cerrar = despues
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	tarjeta.visible = true
	FiltroPsp.ayuda_auto(self, true)                       # el tutorial se lee sin el filtro PSP
	tarjeta_btn.grab_focus()
	if _auto:
		get_tree().create_timer(0.8).timeout.connect(_cerrar_tarjeta)


func _cerrar_tarjeta() -> void:
	if not _pausa:
		return
	FiltroPsp.ayuda_auto(self, false)
	tarjeta_btn.release_focus()
	tarjeta.visible = false
	_pausa = false
	if _al_cerrar.is_valid():
		_al_cerrar.call()
