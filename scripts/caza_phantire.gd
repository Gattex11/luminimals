extends Node3D
## CAZA DEL PHANTIRE: «Corazón de lava» (volcán Erta Ale, Etiopía; se abre al capturar al Pharadrax).
##   Estas DENTRO del volcan, sobre una plataforma de roca en mitad del lago de lava, con tu Pharadrax.
##   1. AGUANTA (reflejos): el techo se viene abajo. Antes de cada roca sale su SOMBRA en el suelo, con un aro que se
##      cierra: cuando se cierra, cae. Mueves a tu Pharadrax con el raton (va hacia el cursor) o con WASD / flechas.
##      Tres oleadas, cada vez con mas rocas y menos aviso; en la ultima caen penascos enormes. Entre oleada y oleada
##      el Phantire asoma nadando por la lava. Tres vidas: al tercer golpe la erupcion os echa y hay que volver a empezar.
##   2. SALE: has aguantado sin huir; salta a la plataforma a ver quien eres.
##   3. CAPTURA: se transforma en luz solo (captura_luz.gd).
## Al capturarlo se guarda en el progreso ("phantire": true).
## Pruebas: --autocaza (juega sola) --fallar=N (se deja dar los N primeros golpes) --captura=t1,t2 (capturas/volcan_XX.png)

const Ic := preload("res://scripts/ic.gd")
const FiltroPsp := preload("res://scripts/filtro_psp.gd")
const Luchador := preload("res://scripts/luchador.gd")
const CapturaLuz := preload("res://scripts/captura_luz.gd")
const DatosCombate := preload("res://scripts/datos_combate.gd")
const PUP := "criaturas/propias/phantire_pup.glb"
const PROGRESO := "user://progreso.json"
const FUEGO := Color("#ff6a2a")
const TUTORIAL := "CORAZÓN DE LAVA · CÓMO SE HACE\n\n1 · AGUANTA — El techo del volcán se viene abajo. Antes de que caiga cada roca verás su sombra en el suelo, con un aro que se va cerrando: cuando se cierre, ¡la roca cae ahí! Tu Pharadrax corre hacia donde pongas el ratón (también puedes usar WASD o las flechas).\n\n2 · TRES OLEADAS — Cada vez caen más rocas y avisan con menos tiempo. En la última caen peñascos enormes. Entre oleada y oleada tienes un respiro. Si te dan 3 golpes, hay que volver a empezar.\n\n3 · CAPTURA — Si aguantas sin huir, Phantire saldrá de la lava a ver quién es tan valiente. Se transformará en luz y ¡será tuyo!"

const VIDAS := 3
const R_PLAT := 3.7                        # radio de la plataforma
const R_PISO := 3.15                       # hasta donde se puede pisar
const Y_LAVA := -1.25
const VEL := 4.6                           # m/s de tu criatura
const ALTO_AMIGO := 1.05                   # tu Pharadrax mide esto aqui, tenga la forma que tenga
const R_AMIGO := 0.30                      # lo que ocupa (para saber si la roca le da)
const T_CAIDA := 0.6                       # s que se ve caer la roca (la sombra sale antes)
const INVULNERABLE := 1.6
## Cada oleada: cuanto dura, cada cuanto cae algo, con cuanto aviso, cuantas de cada 10 van a por ti, y sus figuras:
##   linea (una fila que barre la plataforma), corro (un anillo con un solo hueco), penasco (una enorme)
const OLEADAS := [
	{"dura": 13.0, "cada": 0.80, "aviso": 1.55, "a_ti": 4, "r": [0.55, 0.75], "figuras": ["linea"], "cada_figura": 6.0},
	{"dura": 15.0, "cada": 0.60, "aviso": 1.30, "a_ti": 5, "r": [0.55, 0.85], "figuras": ["linea", "corro"], "cada_figura": 5.0},
	{"dura": 17.0, "cada": 0.52, "aviso": 1.12, "a_ti": 5, "r": [0.55, 0.90], "figuras": ["penasco", "linea", "corro"], "cada_figura": 4.2},
]

var base_dir := ""
var cam: Camera3D
var env: Environment
var bicho                                  # el Phantire
var amigo                                  # tu Pharadrax
var fase := "llegada"                      # llegada -> aguanta <-> respiro -> sale -> captura -> capturado | expulsado
var oleada := 0
var t_oleada := 0.0
var vidas := VIDAS
var rocas: Array = []                      # {pos, r, t, aviso, sombra, mat, roca, eje, vel}
var _roca_t := 0.0
var _figura_t := 0.0
var _figura_n := 0
var _inv := 0.0
var _empuje := Vector3.ZERO
var _golpes_tot := 0
var _nado := 0.0                           # angulo por el que va nadando
var _nado_y := -3.0
var _sacude := 0.0
var _meta := Vector3.ZERO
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
var _mat_lava: ShaderMaterial
var _luz_lava: OmniLight3D
var _calor := 0.0                          # lo encendido que esta el volcan (0..1)
var _sh_sombra: Shader
var _mat_roca: Material
var _mallas_roca: Array = []

var hud
var tarjeta: PanelContainer
var tarjeta_btn: Button
var titulo: Label
var guia: Label
var doctora: Label
var flash: ColorRect
var velo: ColorRect
var fundido: ColorRect
var sfx_captura: AudioStreamPlayer
var sfx_mal: AudioStreamPlayer
var sfx_ruge: AudioStreamPlayer
var sfx_lava: AudioStreamPlayer
var sfx_cae: Array = []
var sfx_golpe: Array = []
var _sfx_n := 0
var musica: AudioStreamPlayer


# ======================================================================== HUD ====
class Hud extends Control:
	const COL := Color(1.0, 0.9, 0.78)
	const SOMBRA := Color(0.10, 0.02, 0.02, 0.6)
	const ROJO := Color(1.0, 0.32, 0.22)
	const VERDE := Color(0.45, 1.0, 0.6)
	const LLAMA := [[0.03, -0.47], [0.14, -0.28], [0.18, -0.15], [0.27, -0.25], [0.35, -0.03], [0.33, 0.18], [0.21, 0.36], [0, 0.44], [-0.21, 0.36], [-0.33, 0.18], [-0.31, -0.03], [-0.17, -0.22], [-0.04, -0.33]]
	var fase := ""
	var oleada := 0
	var k := 0.0                             # lo que llevas de la oleada
	var vidas := 3
	var golpe := 0.0
	var t := 0.0

	func _txt(p: Vector2, s: String, tam: int, c: Color) -> void:
		var f := get_theme_default_font()
		draw_string_outline(f, p, s, HORIZONTAL_ALIGNMENT_LEFT, -1, tam, 8, Color(0, 0, 0, 0.65))
		draw_string(f, p, s, HORIZONTAL_ALIGNMENT_LEFT, -1, tam, c)

	func _llama(c: Vector2, s: float, col: Color) -> void:
		var p := PackedVector2Array()
		for q in LLAMA:
			p.append(c + Vector2(q[0], q[1]) * s)
		draw_colored_polygon(p, col)

	func _draw() -> void:
		var s := size
		var c := s * 0.5
		var m := 40.0
		for p in [Vector2(m, m), Vector2(s.x - m, m), Vector2(m, s.y - m), Vector2(s.x - m, s.y - m)]:
			for g in [[9.0, SOMBRA], [4.0, COL]]:
				draw_line(p, p + Vector2(70.0 if p.x < c.x else -70.0, 0), g[1], g[0])
				draw_line(p, p + Vector2(0, 70.0 if p.y < c.y else -70.0), g[1], g[0])
		_txt(Vector2(m + 14, m + 60), {"llegada": "VOLCÁN", "aguanta": "AGUANTA", "respiro": "RESPIRO", "sale": "CONTACTO",
			"captura": "CAPTURA", "capturado": "CAPTURADO", "expulsado": "ERUPCIÓN"}.get(fase, ""), 52,
			ROJO if fase in ["aguanta", "expulsado"] else (VERDE if fase == "respiro" else COL))
		if fase in ["llegada", "aguanta", "respiro"]:
			for i in 3:                                   # las tres oleadas: barras que se llenan de lava
				var w := 150.0
				var r := Rect2(Vector2(c.x + (i - 1) * (w + 16) - w * 0.5, 74), Vector2(w, 26))
				var q := 1.0 if i < oleada else (k if i == oleada else 0.0)
				draw_rect(r.grow(5), SOMBRA)
				if q > 0.0:
					draw_rect(Rect2(r.position, Vector2(w * q, r.size.y)), Color(1.0, 0.45, 0.12).lerp(Color(1.0, 0.8, 0.3), 0.5 + 0.5 * sin(t * 5.0 + i)))
				draw_rect(r, Color(COL, 1.0 if i == oleada else 0.5), false, 3)
			for i in 3:                                   # vidas: llamas
				var p := Vector2(s.x - m - 60 - i * 62, m + 48)
				draw_circle(p, 30, SOMBRA)
				_llama(p, 50.0, Color(1.0, 0.55, 0.15) if i < vidas else Color(1, 1, 1, 0.18))
				if i < vidas:
					_llama(p + Vector2(0, 7), 25.0, Color(1.0, 0.9, 0.5))
		if golpe > 0.0:                                   # borde rojo al recibir
			for i in 5:
				draw_rect(Rect2(Vector2.ONE * i * 9.0, s - Vector2.ONE * i * 18.0), Color(ROJO, golpe * (0.6 - i * 0.11)), false, 10)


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
	var prog := _leer_progreso()
	_tutorial = not bool(prog.get("tutorial_volcan", false))
	_mundo()
	_ui()
	amigo = Luchador.new()                                  # tu Pharadrax, en la forma en que lo tengas
	add_child(amigo)
	amigo.gain_db = -14.0
	var glb: String = DatosCombate.LUCHADORES.pharadrax.glb[DatosCombate.fase_de("pharadrax", prog) - 1]
	if DatosCombate.es_oscuro("pharadrax", prog):
		glb = DatosCombate.OSCUROS.pharadrax.glb
	amigo.cargar(base_dir.path_join(glb))
	var caja: AABB = CapturaLuz._caja_mundo(amigo.cuerpo)
	if caja.size.y > 0.1:
		amigo.escala *= ALTO_AMIGO / caja.size.y
		amigo.cuerpo.scale = Vector3.ONE * amigo.escala
	amigo.position = Vector3(0, 0, 0.6)
	amigo.rotation.y = PI
	bicho = Luchador.new()
	add_child(bicho)
	bicho.gain_db = -4.0
	bicho.cargar(base_dir.path_join(PUP))
	bicho.escala = 1.7
	bicho.cuerpo.scale = Vector3.ONE * bicho.escala
	bicho.position = Vector3(0, -4, -5)
	bicho.reproducir("walk", 1.6)
	_decir("Corazón de lava", "Algo nada ahí abajo…")
	_doctora("«La señal viene de dentro del lago de lava. No os mováis de la plataforma… ¡y ojo con el techo!»")
	if _tutorial:
		_abrir_tarjeta(_llegada)
	else:
		_llegada()


## Unos segundos para mirar el volcan (y verle pasar nadando) antes de la primera oleada
func _llegada() -> void:
	fase = "llegada"
	oleada = 0
	vidas = VIDAS
	_callar(1.6)
	if musica and not musica.playing:
		musica.play()
		create_tween().tween_property(musica, "volume_db", -9.0, 1.5)
	get_tree().create_timer(3.0).timeout.connect(_empieza)


func _empieza() -> void:
	fase = "aguanta"
	t_oleada = 0.0
	_roca_t = 0.4
	_figura_t = float(OLEADAS[oleada].cada_figura)
	_figura_n = 0
	sfx_ruge.play()
	_sacude = 1.0
	_decir(["¡Cuidado arriba!", "¡Más rocas!", "¡La última!"][oleada], "Oleada %d de %d · esquiva las sombras" % [oleada + 1, OLEADAS.size()])
	_callar(1.2)


func _leer_progreso() -> Dictionary:
	if FileAccess.file_exists(PROGRESO):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if d is Dictionary:
			return d
	return {}


# ===================================================================== mundo ====
const RUIDO := """
float h2(vec2 p) { p = fract(p * vec2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
float ruido2(vec2 x) {
	vec2 i = floor(x); vec2 f = fract(x); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) { return 0.5 * ruido2(p) + 0.3 * ruido2(p * 2.1 + 7.0) + 0.2 * ruido2(p * 4.3 + 3.0); }
// distancia al borde entre placas (voronoi): 0 en la grieta
float grieta(vec2 x) {
	vec2 n = floor(x), f = fract(x);
	float a = 9.0, b = 9.0;
	for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
		vec2 g = vec2(float(i), float(j));
		vec2 o = vec2(h2(n + g), h2(n + g + 17.0));
		float d = length(g + 0.1 + 0.8 * o - f);
		if (d < a) { b = a; a = d; } else if (d < b) b = d;
	}
	return b - a;
}
"""


func _mundo() -> void:
	env = Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#2a0d0a")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#b08a94")
	env.ambient_light_energy = 0.8
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.fog_enabled = true
	env.fog_light_color = Color("#6a1f10")
	env.fog_density = 0.012
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.glow_bloom = 0.04
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sol := DirectionalLight3D.new()                   # la luz que entra por la boca del crater
	sol.light_color = Color("#ffd9b8")
	sol.light_energy = 1.9
	sol.shadow_enabled = true
	sol.directional_shadow_max_distance = 26.0
	sol.rotation_degrees = Vector3(-62, 28, 0)
	add_child(sol)
	var contra := DirectionalLight3D.new()                # el resplandor de la lava, por detras y desde abajo
	contra.light_color = Color("#ff5a1e")
	contra.light_energy = 0.7
	contra.rotation_degrees = Vector3(18, 170, 0)
	add_child(contra)
	_luz_lava = OmniLight3D.new()
	_luz_lava.light_color = Color("#ff6a20")
	_luz_lava.light_energy = 3.0
	_luz_lava.omni_range = 9.0
	_luz_lava.position = Vector3(0, -0.6, -4.6)
	add_child(_luz_lava)
	cam = Camera3D.new()
	cam.fov = 50
	cam.far = 200.0
	cam.position = Vector3(0, 5.6, 7.4)
	add_child(cam)
	cam.look_at(Vector3(0, 0.2, -0.9))
	cam.current = true
	_lava()
	_crater()
	_plataforma()
	var br := CPUParticles3D.new()                        # brasas que suben del lago
	br.amount = 130
	br.lifetime = 5.0
	br.preprocess = 5.0
	br.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	br.emission_box_extents = Vector3(11, 0.3, 9)
	br.position = Vector3(0, -1, -5)
	br.direction = Vector3.UP
	br.spread = 25.0
	br.gravity = Vector3(0, 0.25, 0)
	br.initial_velocity_min = 0.4
	br.initial_velocity_max = 1.5
	br.scale_amount_min = 0.4
	br.mesh = _grano(0.028, Color(1.0, 0.6, 0.2, 0.9))
	add_child(br)
	# el dibujo de la sombra que avisa: mancha que crece y aro que se cierra
	_sh_sombra = Shader.new()
	_sh_sombra.code = """
shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled;
uniform float k = 0.0;                 // 0 acaba de salir, 1 cae
void fragment() {
	float d = length(UV - 0.5) * 2.0 * 1.6;         // 1 = el borde de la roca
	float mancha = smoothstep(1.0, 0.75, d) * (0.35 + 0.5 * k);
	float borde = smoothstep(0.09, 0.03, abs(d - 0.97));
	float r = mix(1.55, 0.97, k);
	float aro = smoothstep(0.08, 0.02, abs(d - r));
	vec3 rojo = mix(vec3(1.0, 0.75, 0.2), vec3(1.0, 0.12, 0.05), k);
	float luz = max(borde * 0.75, aro);
	ALBEDO = mix(vec3(0.03, 0.0, 0.0), rojo * 1.3, luz);
	ALPHA = clamp(max(mancha, luz) * smoothstep(0.0, 0.12, k + 0.02), 0.0, 1.0);
}
"""
	_mat_roca = _basalto(1.4, 0.55)
	for i in 4:
		_mallas_roca.append(_malla_roca(i))


## Roca negra con vetas encendidas (tam = tamano del dibujo, ascua = cuanto brillan las vetas)
func _basalto(tam: float, ascua: float, y0 := -99.0, y1 := -98.0) -> ShaderMaterial:
	var sh := Shader.new()
	sh.code = "shader_type spatial;\n" + RUIDO + """
uniform float tam = 1.0;
uniform float ascua = 0.0;
uniform float calor = 0.0;
uniform float y0 = -99.0;              // entre y0 (al rojo) e y1 (frio), la roca se enciende hacia la lava
uniform float y1 = -98.0;
varying vec3 o;
varying vec3 no;
void vertex() { o = VERTEX; no = NORMAL; }
void fragment() {
	vec3 w = abs(no);
	vec2 p = (w.y > w.x && w.y > w.z ? o.xz : (w.x > w.z ? o.zy : o.xy)) * tam;
	float n = fbm(p * 1.6);
	float g = grieta(p * 0.9 + 0.35 * n);
	vec3 c = mix(vec3(0.13, 0.10, 0.11), vec3(0.34, 0.27, 0.27), n * n * 1.5);
	c *= 0.6 + 0.4 * smoothstep(0.0, 0.12, g);
	float b = 1.0 - smoothstep(y0, y1, o.y);
	float veta = smoothstep(0.07, 0.0, g);
	ALBEDO = c;
	ROUGHNESS = 0.9;
	SPECULAR = 0.25;
	EMISSION = vec3(1.0, 0.26, 0.04) * (veta * (ascua + 2.2 * b) * (0.7 + 0.3 * sin(TIME * 1.7 + o.x + o.z) + 0.8 * calor) + b * b * (0.35 + 0.3 * n));
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	m.set_shader_parameter("tam", tam)
	m.set_shader_parameter("ascua", ascua)
	m.set_shader_parameter("y0", y0)
	m.set_shader_parameter("y1", y1)
	return m


## El lago: placas de costra que derivan, con la lava viva en las grietas
func _lava() -> void:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(70, 70)
	mi.mesh = pm
	mi.position.y = Y_LAVA
	var sh := Shader.new()
	sh.code = "shader_type spatial;\nrender_mode unshaded;\n" + RUIDO + """
uniform float calor = 0.0;
uniform vec2 bicho = vec2(99.0);       // por donde va nadando: la lava se abre a su paso
varying vec3 wp;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec2 p = wp.xz * 0.55 + vec2(0.05, 0.09) * TIME;
	p += 0.55 * vec2(fbm(wp.xz * 0.5 + TIME * 0.05), fbm(wp.xz * 0.5 + 9.0 - TIME * 0.04));
	float g = grieta(p);
	float n = fbm(p * 2.6);
	float viva = smoothstep(0.13 + 0.10 * calor, 0.0, g - 0.07 * n);
	float charco = smoothstep(0.60 - 0.12 * calor, 0.80, fbm(wp.xz * 0.28 + vec2(TIME * 0.03, 0.0)));
	float cerca = length(wp.xz - bicho);
	charco = max(charco, smoothstep(1.5, 0.5, cerca) * 0.9);
	float ond = 0.5 + 0.5 * sin(cerca * 9.0 - TIME * 7.0);
	charco += 0.35 * ond * smoothstep(2.6, 0.8, cerca);
	viva = clamp(max(viva, charco), 0.0, 1.0);
	vec3 costra = mix(vec3(0.075, 0.022, 0.020), vec3(0.19, 0.040, 0.022), n);
	vec3 lava = mix(vec3(0.80, 0.10, 0.01), vec3(1.0, 0.55, 0.10), clamp(viva * viva * (0.35 + n), 0.0, 1.0));
	ALBEDO = mix(costra, lava, viva) * (1.0 + 0.25 * calor);
}
"""
	_mat_lava = ShaderMaterial.new()
	_mat_lava.shader = sh
	mi.material_override = _mat_lava
	add_child(mi)


## Las paredes del crater, con tres cascadas de lava, y pilares que asoman del lago
func _crater() -> void:
	var fn := FastNoiseLite.new()
	fn.seed = 4
	fn.frequency = 0.09
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var na := 64
	var ny := 16
	var pto := func(i: int, j: int) -> Vector3:
		var a := TAU * (i % na) / na
		var y := Y_LAVA - 0.5 + 26.0 * j / ny
		var d := Vector3(sin(a), 0, cos(a))
		var r := 17.0 + 5.0 * fn.get_noise_3d(d.x * 17.0, y * 1.4, d.z * 17.0) + 2.2 * fn.get_noise_3d(d.x * 60.0, y * 5.0, d.z * 60.0) - 0.16 * y
		return d * r + Vector3(0, y, 0)
	for j in ny:
		for i in na:
			var q := [pto.call(i, j), pto.call(i + 1, j), pto.call(i + 1, j + 1), pto.call(i, j + 1)]
			for t in [[0, 2, 1], [0, 3, 2]]:
				for k in t:
					st.add_vertex(q[k])
	st.generate_normals()
	var pared := MeshInstance3D.new()
	pared.mesh = st.commit()
	pared.material_override = _basalto(0.32, 0.05, Y_LAVA - 0.5, 4.5)
	(pared.material_override as ShaderMaterial).shader.code = (pared.material_override as ShaderMaterial).shader.code.replace("shader_type spatial;", "shader_type spatial;\nrender_mode cull_disabled;")
	pared.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF    # (si no, le quita la luz a la plataforma)
	add_child(pared)
	var sh := Shader.new()                                 # cascadas
	sh.code = "shader_type spatial;\nrender_mode unshaded, cull_disabled;\n" + RUIDO + """
void fragment() {
	vec2 p = vec2(UV.x * 3.0, UV.y * 9.0 - TIME * 0.7);
	float n = fbm(p + fbm(p * 0.7));
	float lado = abs(UV.x - 0.5) * 2.0 + 0.35 * (fbm(vec2(UV.y * 8.0, 3.0)) - 0.5);
	ALPHA = smoothstep(1.0, 0.72, lado);
	ALBEDO = mix(vec3(0.75, 0.09, 0.01), vec3(1.0, 0.72, 0.2), smoothstep(0.35, 0.75, n)) * (1.05 - 0.35 * lado);
}
"""
	var mc := ShaderMaterial.new()
	mc.shader = sh
	for d in [[-34.0, 2.4, 14.0], [9.0, 1.5, 11.0], [41.0, 3.0, 17.0]]:
		var a := deg_to_rad(180.0 - float(d[0]))
		var c := MeshInstance3D.new()
		var qm := QuadMesh.new()
		qm.size = Vector2(d[1], d[2])
		c.mesh = qm
		c.material_override = mc
		c.position = Vector3(sin(a), 0, cos(a)) * 13.6 + Vector3(0, Y_LAVA + float(d[2]) * 0.5 - 0.3, 0)
		c.rotation.y = a + PI
		add_child(c)
	for d in [[-6.4, -5.6, 1.0, 2.6], [6.9, -6.6, 1.3, 3.4], [-8.6, -1.0, 0.9, 1.7], [8.2, -0.6, 0.8, 1.3], [2.4, -10.4, 1.1, 2.2]]:
		var p := MeshInstance3D.new()
		p.mesh = _malla_columna(d[2], d[3], int(d[0] * 10.0))
		p.material_override = _basalto(0.9, 0.1, 0.0, 1.5)
		p.position = Vector3(d[0], Y_LAVA - 0.3, d[1])
		add_child(p)


## Columna de roca de contorno irregular: mas ancha abajo, con la tapa plana
func _malla_columna(r: float, alto: float, semilla: int, n := 26, tapa := 0.72) -> ArrayMesh:
	var fn := FastNoiseLite.new()
	fn.seed = semilla
	fn.frequency = 0.5
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var filas := [[0.0, 1.12], [0.35, 1.0], [0.72, 0.9], [0.94, tapa + 0.08], [1.0, tapa]]
	var pto := func(i: int, f: Array) -> Vector3:
		var a := TAU * (i % n) / n
		var q := r * float(f[1]) * (1.0 + 0.16 * fn.get_noise_2d(cos(a) * 2.6 + float(f[0]), sin(a) * 2.6))
		return Vector3(sin(a) * q, alto * float(f[0]), cos(a) * q)
	for j in filas.size() - 1:
		for i in n:
			var q := [pto.call(i, filas[j]), pto.call(i + 1, filas[j]), pto.call(i + 1, filas[j + 1]), pto.call(i, filas[j + 1])]
			for t in [[0, 2, 1], [0, 3, 2]]:
				for k in t:
					st.add_vertex(q[k])
	for i in n:
		for v in [Vector3(0, alto, 0), pto.call(i + 1, filas[-1]), pto.call(i, filas[-1])]:
			st.add_vertex(v)
	st.generate_normals()
	return st.commit()


func _plataforma() -> void:
	var p := MeshInstance3D.new()
	p.mesh = _malla_columna(R_PLAT / 0.94, -Y_LAVA + 0.4, 3, 44, 0.94)
	p.material_override = _basalto(1.0, 0.03, 0.0, 1.3)
	p.position.y = Y_LAVA - 0.4
	add_child(p)


## Pedrusco: esfera abollada
func _malla_roca(semilla: int) -> ArrayMesh:
	var sp := SphereMesh.new()
	sp.radius = 1.0; sp.height = 2.0
	sp.radial_segments = 12; sp.rings = 7
	var a := sp.get_mesh_arrays()
	var fn := FastNoiseLite.new()
	fn.seed = semilla
	fn.frequency = 0.9
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	for i in v.size():
		v[i] *= 0.92 + 0.38 * fn.get_noise_3dv(v[i])
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in a[Mesh.ARRAY_INDEX]:                          # caras planas: roca partida
		st.add_vertex(v[i])
	st.generate_normals()
	return st.commit()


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


## Estallido en el suelo: polvo oscuro que se levanta y ascuas que saltan
func _salpica(pos: Vector3, n: int, fuerza: float, lava := false) -> void:
	for asc in ([true] if lava else [false, true]):
		var p := CPUParticles3D.new()
		p.one_shot = true
		p.explosiveness = 0.95
		p.amount = maxi(4, n if lava or not asc else n / 2)
		p.lifetime = 0.9
		p.mesh = _grano(0.035 if asc else 0.075, Color(1.0, 0.5, 0.12) if asc else Color(0.20, 0.13, 0.12, 0.85))
		p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
		p.emission_sphere_radius = 0.3 * fuerza
		p.direction = Vector3.UP
		p.spread = 62.0
		p.initial_velocity_min = 1.0 * fuerza
		p.initial_velocity_max = (3.6 if asc else 2.2) * fuerza
		p.gravity = Vector3(0, -7.0, 0)
		p.scale_amount_min = 0.4
		p.scale_amount_max = 1.5
		add_child(p)
		p.global_position = pos + Vector3(0, 0.06, 0)
		p.emitting = true
		get_tree().create_timer(1.6).timeout.connect(p.queue_free)


# ===================================================================== rocas ====
func _suelta(pos: Vector3, r: float, aviso: float) -> void:
	pos.y = 0.0
	var h := Vector2(pos.x, pos.z)
	if h.length() > R_PISO:
		h = h.normalized() * R_PISO
		pos = Vector3(h.x, 0, h.y)
	var s := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2.ONE * r * 2.0 * 1.6
	s.mesh = pm
	var m := ShaderMaterial.new()
	m.shader = _sh_sombra
	m.render_priority = 1
	s.material_override = m
	s.position = pos + Vector3(0, 0.02 + 0.0015 * (_sfx_n % 9), 0)
	add_child(s)
	rocas.append({"pos": pos, "r": r, "t": 0.0, "aviso": aviso, "sombra": s, "mat": m, "roca": null,
		"eje": Vector3(_rng.randf_range(-1, 1), _rng.randf_range(-1, 1), _rng.randf_range(-1, 1)).normalized(), "vel": _rng.randf_range(4, 9)})


func _azar() -> Vector3:
	var a := _rng.randf() * TAU
	var d := R_PISO * sqrt(_rng.randf())
	return Vector3(sin(a) * d, 0, cos(a) * d)


func _figura(o: Dictionary) -> void:
	var tipo: String = o.figuras[_figura_n % o.figuras.size()]
	_figura_n += 1
	match tipo:
		"linea":                                          # una fila que cruza la plataforma, de lado a lado y con retraso
			var a := _rng.randf() * TAU
			var d := Vector3(sin(a), 0, cos(a))
			var lado := d.cross(Vector3.UP) * _rng.randf_range(-0.7, 0.7)
			for i in 6:
				_suelta(d * (-R_PISO + i * R_PISO * 0.4) + lado, 0.62, float(o.aviso) + i * 0.13)
		"corro":                                          # un anillo alrededor de ti con un solo hueco por donde salir
			var hueco := _rng.randi() % 8
			for i in 8:
				if i != hueco and i != (hueco + 1) % 8:
					var a := TAU * i / 8.0
					_suelta(amigo.position * 0.6 + Vector3(sin(a), 0, cos(a)) * 1.75, 0.6, float(o.aviso) + 0.25)
		"penasco":                                        # una enorme: hay que irse al otro lado
			_suelta(amigo.position * 0.7, 1.75, float(o.aviso) + 0.55)


func _tick_aguanta(delta: float) -> void:
	var o: Dictionary = OLEADAS[oleada]
	t_oleada += delta
	if t_oleada < float(o.dura):
		_roca_t -= delta
		if _roca_t <= 0.0:
			_roca_t = float(o.cada) * _rng.randf_range(0.8, 1.2)
			var pos := _azar()
			if _rng.randi() % 10 < int(o.a_ti):           # a por ti: donde estas, o hacia donde vas
				pos = amigo.position + (_meta - amigo.position).limit_length(0.8) * _rng.randf()
			_suelta(pos, _rng.randf_range(o.r[0], o.r[1]), o.aviso)
		_figura_t -= delta
		if _figura_t <= 0.0:
			_figura_t = float(o.cada_figura)
			_figura(o)
	elif rocas.is_empty():
		_superada_oleada()


func _tick_rocas(delta: float) -> void:
	for d in rocas.duplicate():
		d.t += delta
		var k := clampf(d.t / d.aviso, 0.0, 1.0)
		d.mat.set_shader_parameter("k", k)
		var falta: float = d.aviso - d.t
		if falta < T_CAIDA and d.roca == null:
			var mi := MeshInstance3D.new()
			mi.mesh = _mallas_roca[_rng.randi() % _mallas_roca.size()]
			mi.material_override = _mat_roca
			mi.scale = Vector3.ONE * d.r * 0.9
			add_child(mi)
			d.roca = mi
			_suena(sfx_cae, _rng.randf_range(0.9, 1.15) / (1.0 + 0.25 * (d.r - 0.6)), -6.0)
		if d.roca:
			var q := clampf(falta / T_CAIDA, 0.0, 1.0)
			d.roca.position = d.pos + Vector3(0, 11.0 * q * (0.35 + 0.65 * q) + d.r * 0.4, 0)
			d.roca.rotate(d.eje, d.vel * delta)
		if d.t >= d.aviso:
			rocas.erase(d)
			_cae(d)


func _cae(d: Dictionary) -> void:
	d.sombra.queue_free()
	d.roca.queue_free()
	_salpica(d.pos, int(18 + 26 * d.r), 0.6 + d.r)
	_trozos(d.pos, d.r)
	_suena(sfx_golpe, clampf(1.25 - 0.3 * d.r, 0.7, 1.2) * _rng.randf_range(0.93, 1.07), -7.0 + 5.0 * d.r)
	_sacude = maxf(_sacude, 0.12 + 0.5 * maxf(0.0, d.r - 0.7))
	var a: Vector3 = amigo.position
	var lejos := Vector2(a.x - d.pos.x, a.z - d.pos.z).length()
	if fase == "aguanta" and _inv <= 0.0 and lejos < d.r + R_AMIGO * 0.6:
		_golpeado(d)


## La roca se parte: unos pedazos que saltan y se hunden en el humo
func _trozos(pos: Vector3, r: float) -> void:
	for i in 5:
		var mi := MeshInstance3D.new()
		mi.mesh = _mallas_roca[i % _mallas_roca.size()]
		mi.material_override = _mat_roca
		add_child(mi)
		var a := TAU * i / 5.0 + _rng.randf()
		var hasta := pos + Vector3(sin(a), 0, cos(a)) * r * _rng.randf_range(0.9, 1.7)
		var tam := r * _rng.randf_range(0.18, 0.34)
		var alto := _rng.randf_range(0.5, 1.2) * (0.5 + r)
		var giro := Vector3(_rng.randf() * 6, _rng.randf() * 6, _rng.randf() * 6)
		var tw := create_tween()
		tw.tween_method(func(k: float):
			mi.position = pos.lerp(hasta, k) + Vector3(0, alto * 4.0 * k * (1.0 - k) + 0.05, 0)
			mi.rotation = giro * k
			mi.scale = Vector3.ONE * tam * (1.0 if k < 0.7 else maxf(0.02, (1.0 - k) / 0.3)), 0.0, 1.0, _rng.randf_range(0.5, 0.75))
		tw.tween_callback(mi.queue_free)


func _golpeado(d: Dictionary) -> void:
	vidas -= 1
	_golpes_tot += 1
	_fallar = maxi(0, _fallar - 1)
	_inv = INVULNERABLE
	hud.golpe = 1.0
	_sacude = 1.0
	sfx_mal.play()
	var f: Vector3 = amigo.position - d.pos
	f.y = 0
	_empuje = (f.normalized() if f.length() > 0.05 else Vector3(0, 0, 1)) * 5.0
	amigo.reproducir("impact", 1.4, 0.05)
	flash.color = Color(1, 0.3, 0.1, 0.35)
	create_tween().tween_property(flash, "color:a", 0.0, 0.4)
	if vidas <= 0:
		_expulsado()


# ===================================================================== oleadas ====
func _superada_oleada() -> void:
	oleada += 1
	sfx_captura.play()
	if oleada >= OLEADAS.size():
		_sale()
		return
	fase = "respiro"
	amigo.reproducir("idle_action", 1.4, 0.15)
	_decir(["¡Bien esquivado!", "¡Qué aguante!"][oleada - 1], "Mira la lava… te está observando")
	_callar(1.6)
	get_tree().create_timer(4.2).timeout.connect(func():
		if fase == "respiro":
			_empieza())


## Tres golpes: la erupcion os echa fuera y se empieza otra vez
func _expulsado() -> void:
	fase = "expulsado"
	sfx_ruge.play()
	_doctora("«¡Fuera, fuera! Fíjate en los aros: cuando se cierran, cae la roca. Y no te quedes pegado al borde.»")
	_decir("¡El volcán os ha echado!", "Entrad otra vez")
	amigo.reproducir("defeat", 1.3, 0.1)
	var tw := create_tween()
	tw.tween_interval(1.0)
	tw.tween_property(velo, "color:a", 1.0, 0.7)
	tw.tween_callback(func():
		_quitar_rocas()
		amigo.position = Vector3(0, 0, 0.6)
		amigo.rotation.y = PI
		_empuje = Vector3.ZERO
		_inv = 0.0
		amigo.reproducir("idle", 1.0, 0.0))
	tw.tween_interval(0.5)
	tw.tween_property(velo, "color:a", 0.0, 0.9)
	tw.tween_callback(_llegada)


func _quitar_rocas() -> void:
	for d in rocas:
		d.sombra.queue_free()
		if d.roca:
			d.roca.queue_free()
	rocas.clear()


# ===================================================================== movimiento ====
## Hacia donde quiere ir: las teclas mandan; si no, el punto de la plataforma bajo el raton
func _dirigir(delta: float) -> void:
	_inv = maxf(0.0, _inv - delta)
	amigo.visible = _inv <= 0.0 or fmod(_inv, 0.2) > 0.07      # parpadea mientras no le pueden dar
	var p: Vector3 = amigo.position
	var v := Vector3.ZERO
	if fase in ["aguanta", "respiro", "llegada"] and not _pausa:
		var t := Vector2(Input.get_axis("ui_left", "ui_right"), Input.get_axis("ui_up", "ui_down"))
		t.x += float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A))
		t.y += float(Input.is_physical_key_pressed(KEY_S)) - float(Input.is_physical_key_pressed(KEY_W))
		if _auto:
			_auto_t -= delta
			if _auto_t <= 0.0:
				_auto_t = 0.1
				_meta = p if _fallar > 0 else _hueco_seguro()
		elif t.length() > 0.1:
			_teclas = true
			_meta = p + Vector3(t.x, 0, t.y).limit_length(1.0)
		elif _teclas:
			_meta = p
		else:
			var r := get_viewport().get_mouse_position()
			var o := cam.project_ray_origin(r)
			var d := cam.project_ray_normal(r)
			if d.y < -0.01:
				_meta = o - d * (o.y / d.y)
		var h := Vector2(_meta.x, _meta.z).limit_length(R_PISO)
		_meta = Vector3(h.x, 0, h.y)
		var falta := _meta - p
		falta.y = 0
		if falta.length() > 0.12:
			v = falta.normalized() * VEL * clampf(falta.length() / 0.35, 0.35, 1.0)
	if _inv > INVULNERABLE - 0.35:
		v = Vector3.ZERO                                    # el golpe le corta la carrera
	_vel = _vel.lerp(v, clampf(delta * 14.0, 0, 1))
	_empuje = _empuje.lerp(Vector3.ZERO, clampf(delta * 6.0, 0, 1))
	p += (_vel + _empuje) * delta
	var q := Vector2(p.x, p.z).limit_length(R_PISO + 0.1)
	amigo.position = Vector3(q.x, 0, q.y)
	if fase in ["aguanta", "respiro", "llegada"]:
		var corre := _vel.length() > 0.5
		if corre:
			amigo.rotation.y = lerp_angle(amigo.rotation.y, atan2(_vel.x, _vel.z), clampf(delta * 12.0, 0, 1))
		var actual := String(amigo.ap.current_animation)
		if corre and actual != "walk" and (actual != "impact" or _inv < INVULNERABLE - 0.35):
			amigo.reproducir("walk", 2.4, 0.1)
		elif not corre and actual == "walk":
			amigo.reproducir("idle", 1.0, 0.15)


var _vel := Vector3.ZERO
var _teclas := false                       # esta jugando con las teclas (el raton no tira de el hasta que se mueva)


## Pruebas: el punto con menos peligro (y cerca)
func _hueco_seguro() -> Vector3:
	var mejor := Vector3.ZERO
	var nota := -INF
	for i in 70:
		var c := _azar() if i > 0 else Vector3(amigo.position)
		var n := -0.35 * c.distance_to(amigo.position) - 0.12 * c.length()
		var llega := c.distance_to(amigo.position) / VEL
		for d in rocas:
			var hueco: float = c.distance_to(d.pos) - d.r - 0.45
			if hueco < 0.0:
				n -= 6.0 - hueco
			var medio: Vector3 = amigo.position.lerp(c, 0.5)
			if medio.distance_to(d.pos) < d.r + 0.4 and absf((d.aviso - d.t) - llega * 0.5) < 0.3:
				n -= 4.0
		if n > nota:
			nota = n
			mejor = c
	return mejor


## Nada alrededor de la plataforma: solo asoman el lomo y la cola. En los respiros sube mas y te mira
func _nadar(delta: float) -> void:
	var asoma := {"llegada": -1.12, "respiro": -0.92}.get(fase, -1.55) as float
	_nado_y = move_toward(_nado_y, asoma, delta * 0.9)
	_nado += delta * (0.75 if fase != "respiro" else 0.42)
	# de lado a lado por detras, donde se le ve bien
	var a := PI + 1.05 * sin(_nado)
	var pos := Vector3(sin(a) * 5.7, _nado_y + 0.05 * sin(_t * 3.1), cos(a) * 5.0)
	var dir: Vector3 = pos - bicho.position
	bicho.position = pos
	if Vector2(dir.x, dir.z).length() > 0.001:
		bicho.rotation.y = lerp_angle(bicho.rotation.y, atan2(dir.x, dir.z), clampf(delta * 5.0, 0, 1))
	_mat_lava.set_shader_parameter("bicho", Vector2(pos.x, pos.z))


# ==================================================================== sale ====
func _sale() -> void:
	fase = "sale"
	_decir("¡Has aguantado!", "")
	_mat_lava.set_shader_parameter("bicho", Vector2(0, -5.2))
	sfx_ruge.play()
	_sacude = 1.0
	_doctora("«La lava se está abriendo… ¡Viene hacia vosotros!»")
	var sitio := Vector3(0, 0, -1.25)
	var de := Vector3(0, -2.6, -5.4)
	bicho.position = de
	bicho.rotation.y = 0.0
	var a0: Vector3 = amigo.position
	var tw := create_tween()
	tw.tween_method(func(k: float):                         # tu Pharadrax retrocede sin darle la espalda
		amigo.position = a0.lerp(Vector3(-1.75, 0, 1.55), k)
		amigo.rotation.y = lerp_angle(amigo.rotation.y, PI - 0.55, k), 0.0, 1.0, 1.0)
	tw.tween_callback(func():
		amigo.reproducir("idle", 1.0, 0.2)
		_salpica(Vector3(0, Y_LAVA, -5.2), 110, 2.4, true)
		bicho._sfx("erupcion", 4.0)
		flash.color = Color(1, 0.6, 0.2, 0.55)
		create_tween().tween_property(flash, "color:a", 0.0, 0.7)
		bicho.reproducir("dodge", 0.9, 0.05))
	tw.tween_method(func(k: float): bicho.position = de.lerp(sitio, k) + Vector3(0, sin(PI * k) * 2.6, 0), 0.0, 1.0, 0.95)
	tw.tween_callback(func():
		_salpica(sitio, 50, 1.5)
		_sacude = 0.7
		_suena(sfx_golpe, 0.8, 0.0)
		_decir("¡Un Phantire salvaje!", "")
		bicho.reproducir("victory", 1.15, 0.15))
	tw.tween_interval(3.3)
	tw.tween_callback(func():
		_decir("Te ha elegido", "Nadie había aguantado tanto en su casa")
		_doctora("«No habéis huido… y eso le gusta. ¡Ahora!»")
		bicho.reproducir("idle", 1.0, 0.3))
	tw.tween_interval(1.5)
	tw.tween_callback(func(): fase = "captura")
	tw.tween_interval(0.3)
	tw.tween_callback(_capturado)


# ==================================================================== captura ====
func _capturado() -> void:
	fase = "capturado"
	_poner_brillo()
	bicho.reproducir("idle", 1.0, 0.3)
	_decir("", "")
	CapturaLuz.transformar(self, bicho, bicho.position + Vector3(0, 0.45 * bicho.escala, 0), FUEGO, _brillo, func():
		bicho.visible = false
		flash.color = Color(1, 1, 1, 0.8)
		create_tween().tween_property(flash, "color:a", 0.0, 0.9)
		CapturaLuz.cartel(flash.get_parent(), "Phantire", "+%d chispas" % (_premio() if _nuevo else 10))
		_doctora("«¡Un Phantire! Tendrás que buscarle una bañera a prueba de fuego. Ya lo tienes en el bestiario.»"))
	_guardar()
	var fin := create_tween()
	fin.tween_interval(6.5)
	fin.tween_property(fundido, "color:a", 1.0, 1.0)
	if musica:
		fin.parallel().tween_property(musica, "volume_db", -80.0, 1.0)
	fin.tween_callback(func():
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		if _nuevo:                                        # NUEVO Luminimal: a su ficha del catalogo
			Engine.set_meta("cat_nuevo", "phantire")
			get_tree().change_scene_to_file("res://catalogo.tscn")
		else:
			get_tree().change_scene_to_file("res://mapa.tscn"))


## Mas chispas cuantos menos golpes
func _premio() -> int:
	return 50 + 10 * maxi(0, 3 - _golpes_tot)


func _guardar() -> void:
	var d := _leer_progreso()
	_nuevo = not bool(d.get("phantire", false))
	d["phantire"] = true
	d["tutorial_volcan"] = true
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
	ALBEDO = mix(vec3(1.0, 0.5, 0.15), vec3(1.0), k) * (k * 1.6 + rim * k * 2.0);
}
"""
	for mi in bicho.model.find_children("*", "MeshInstance3D", true, false):
		if "fuego" in String(mi.name).to_lower():         # la crin de llamas ya brilla sola
			continue
		var m := ShaderMaterial.new()
		m.shader = sh
		(mi as MeshInstance3D).material_overlay = m
		_overlay.append(m)


func _brillo(k: float) -> void:
	for m in _overlay:
		m.set_shader_parameter("k", k)


# ===================================================================== ayudas ====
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


# ===================================================================== bucle ====
func _process(delta: float) -> void:
	_t += delta
	if not _pausa:
		if fase == "aguanta":
			_tick_aguanta(delta)
		_tick_rocas(delta)
		if fase in ["llegada", "aguanta", "respiro"]:
			_dirigir(delta)
			_nadar(delta)
	# el volcan se calienta con las oleadas
	_calor = lerpf(_calor, {"aguanta": 0.35 + 0.3 * oleada, "expulsado": 1.4, "sale": 1.0}.get(fase, 0.1), clampf(delta * 1.5, 0, 1))
	_mat_lava.set_shader_parameter("calor", _calor)
	_luz_lava.light_energy = (2.4 + 2.0 * _calor) * (0.9 + 0.1 * sin(_t * 7.0) * sin(_t * 3.3))
	# camara: fija mirando la plataforma (se mece un poco contigo) y se acerca cuando sale
	_sacude = maxf(0.0, _sacude - delta * 1.6)
	var ojo := Vector3(0, 5.6, 7.4) + Vector3(amigo.position.x * 0.12, 0, amigo.position.z * 0.06)
	var foco := Vector3(amigo.position.x * 0.10, 0.2, -0.9)
	if fase in ["sale", "captura", "capturado"]:
		ojo = Vector3(1.1, 1.9, 4.3)
		foco = Vector3(0, 0.75, -1.2)
	_ojo = _ojo.lerp(ojo, clampf(delta * 2.2, 0, 1))
	_foco = _foco.lerp(foco, clampf(delta * 2.6, 0, 1))
	var tem := Vector3(_rng.randf_range(-1, 1), _rng.randf_range(-1, 1), 0) * 0.07 * _sacude
	cam.look_at_from_position(_ojo + tem, _foco + tem, Vector3.UP)
	hud.fase = fase
	hud.t = _t
	hud.oleada = oleada
	hud.k = clampf(t_oleada / float(OLEADAS[mini(oleada, 2)].dura), 0.0, 1.0) if fase == "aguanta" else 0.0
	hud.vidas = vidas
	hud.golpe = maxf(0.0, hud.golpe - delta * 2.0)
	hud.queue_redraw()
	if not _capturas.is_empty() and _t >= _capturas[0]:
		var dir := base_dir.path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("volcan_%04.1f.png" % _capturas[0]))
		_capturas.pop_front()


var _ojo := Vector3(0, 7.5, 10.5)          # empieza mas lejos y baja a la plataforma
var _foco := Vector3(0, 1.0, -3.0)


# ==================================================================== entrada ====
func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_ESCAPE:
		get_tree().change_scene_to_file("res://mapa.tscn")
	elif event is InputEventMouseMotion and event.relative.length() > 2.0:
		_teclas = false


## Toca uno de los reproductores de la lista (se turnan: pueden sonar varias rocas a la vez)
func _suena(lista: Array, tono: float, db: float) -> void:
	_sfx_n += 1
	var p: AudioStreamPlayer = lista[_sfx_n % lista.size()]
	p.pitch_scale = tono
	p.volume_db = db
	p.play()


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
	velo = _tapa(capa, Color(0.95, 0.42, 0.1, 0.0))
	flash = _tapa(capa, Color(1, 1, 1, 0))
	_crear_tarjeta(capa)
	fundido = _tapa(capa, Color(0, 0, 0, 1))
	create_tween().tween_property(fundido, "color:a", 0.0, 1.0)
	sfx_captura = _player("sfx/captura.wav", -5.0)
	sfx_mal = _player("sfx/losa_mal.wav", -3.0)
	sfx_ruge = _player("sfx/volcan_ruge.wav", -3.0)
	sfx_lava = _player("sfx/lava_bucle.wav", -14.0)
	if sfx_lava.stream:
		sfx_lava.stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
		sfx_lava.stream.loop_end = int(sfx_lava.stream.get_length() * sfx_lava.stream.mix_rate)
		sfx_lava.play()
	for i in 5:
		sfx_cae.append(_player("sfx/roca_cae.wav", -8.0))
		sfx_golpe.append(_player("sfx/roca_golpe.wav", -5.0))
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
	sb.bg_color = Color(0.15, 0.04, 0.03, 0.96)
	sb.border_color = FUEGO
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
		b.bg_color = Color(FUEGO, e[1])
		b.border_color = FUEGO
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
