extends Node
## Rayos de nuestras criaturas propias: lee <modelo>.rayos.json y, sincronizado con la
## animacion:
##  - sube el brillo de las venas (emision) y tine de azul cuernos/pinchos ("hueso")
##  - chispas por el cuerpo y un estallido en la descarga
##  - RELAMPAGOS: arcos quebrados y ramificados entre puntos del cuerpo (cuernos, pinchos,
##    nucleo del pecho, cola), con nucleo blanco y halo cian, que cambian de forma muy rapido
##  - una luz azul que parpadea con la carga
##  - OJOS con rig: parpadeo, mirada y ojos entornados al cargarse (si el json trae "_ojos")
##
##  {"anim": {"brillo": [[t, x]], "chispas": [[t, 0..1]], "tinte": [[t, 0..1]],
##            "estallido": [t], "parpado": [[t, 0..1]]},
##   "_anclas": [[hueso, x, y, z, tipo], ...]   (coordenadas de Blender, Z arriba)
##   "_ojos": {"v_arriba": .., "v_abajo": .., "color_parpado": [r, g, b], "mirar": [x, y]}}

var data: Dictionary = {}
var mats: Array = []            # [[material, energia_base]]
var tintes: Array = []          # materiales que se tinen de azul (cuernos, pinchos)
var ojos: Array = []            # ShaderMaterial de los ojos
var _sh: Shader
var _sh_ojo: Shader
var chispas: CPUParticles3D
var estallido: CPUParticles3D
var _last_anim := ""
var _last_pos := 0.0

# --- relampagos
var _skel: Skeleton3D
var _anclas: Array = []         # [bone_idx, offset en el espacio del hueso, tipo]
var _rayo_mi: MeshInstance3D
var _rayo_mesh: ImmediateMesh
var _rayos: Array = []
var _luz: OmniLight3D
var _flash := 0.0
var _t := 0.0
var _rng := RandomNumberGenerator.new()
# AURA (opcional, "_aura" en el json): arcos electricos permanentes que trepan por la cabeza y los
# cuernos (anclas de tipo "aura") + luz cian que parpadea. Siempre activa, en cualquier animacion.
var _aura: Dictionary = {}
var _aura_luz: OmniLight3D
# FUEGO (opcional, "_fuego" en el json + anclas de tipo "fuego"): llamas azules permanentes que salen
# de esos puntos del cuerpo (el Lightdrog oscuro). Se avivan con el "brillo" de cada animacion.
var _fuego: Dictionary = {}
var _llamas: Array = []          # [indice de ancla, [lenguas MeshInstance3D], tamano, brasas, viento, pos anterior]
var objetivo: Node3D = null      # en combate: el rival (los rayos del cielo le caen encima)

# --- ojos
var _ojo_cfg: Dictionary = {}
var _parp_t := 2.0
var _parp_fase := -1.0
var _mirar := Vector2.ZERO
var _mirar_obj := Vector2.ZERO
var _mirar_t := 1.0


func _shader_tinte() -> Shader:
	if _sh == null:
		_sh = Shader.new()
		_sh.code = """
shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;
uniform sampler2D tex : source_color, filter_linear_mipmap;
uniform float t = 0.0;
uniform bool solo_blanco = false;
uniform float fuerza = 1.0;            // 1 = tinte completo; menos = azul mas sutil
uniform float plastico = 0.0;
const vec3 AZUL = vec3(0.10, 0.45, 1.0);
void fragment() {
	vec3 c = texture(tex, UV).rgb;
	float w = 1.0;
	if (solo_blanco) { w = smoothstep(0.62, 0.80, min(c.r, min(c.g, c.b))); }
	float k = smoothstep(0.0, 0.55, t) * w * fuerza;
	float lum = dot(c, vec3(0.3, 0.55, 0.15));
	ALBEDO = mix(c * vec3(1.04, 0.99, 0.90), AZUL * (0.12 + 0.3 * lum), k);   // hueso algo mas calido
	EMISSION = AZUL * k * (0.35 + 0.25 * t);
	ROUGHNESS = 0.48 - 0.12 * smoothstep(0.4, 0.8, lum);          // satinado, la punta pulida
	SPECULAR = 0.45;
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 wv = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz);
	float nh = max(dot(wn, normalize(normalize(vec3(0.35, 1.0, 0.55)) + wv)), 0.0);
	EMISSION += vec3(1.0, 0.97, 0.9) * (pow(nh, 24.0) * 0.55 + pow(nh, 6.0) * 0.08) * (1.0 - k) * (1.0 - plastico);
	if (plastico > 0.0) {
		ROUGHNESS = mix(ROUGHNESS, 0.15, plastico);
		SPECULAR = mix(SPECULAR, 0.75, plastico);
		CLEARCOAT = plastico; CLEARCOAT_ROUGHNESS = 0.04;
		EMISSION += vec3(1.0) * (pow(nh, 90.0) * 2.0 + pow(nh, 22.0) * 0.4) * (1.0 - k) * plastico;
	}
}
"""
	return _sh


func _set_energia(m: Material, x: float) -> void:
	if m is ShaderMaterial:
		m.set_shader_parameter("energia", x)
	else:
		m.emission_energy_multiplier = x


## CRIN DE FUEGO (Phantire): llama de dibujo animado, con bordes nitidos y tres colores (corazon amarillo, naranja, puntas
## rojas). Va sobre laminas que siguen al lomo y a la cola: UV.x = metros a lo largo del cuerpo, UV.y = 1 en la piel, 0 arriba.
## "energia" (la curva "brillo" de cada animacion) la hace crecer en los ataques y casi apagarse al caer.
static var _sh_crin: Shader

func _shader_crin() -> Shader:
	if _sh_crin:
		return _sh_crin
	_sh_crin = Shader.new()
	_sh_crin.code = """
shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
uniform float energia = 1.0;
uniform float semilla = 0.0;
uniform vec3 c0 = vec3(1.0, 0.85, 0.42);      // corazon
uniform vec3 c1 = vec3(1.0, 0.60, 0.16);
uniform vec3 c2 = vec3(1.0, 0.36, 0.06);
uniform vec3 c3 = vec3(1.0, 0.13, 0.03);      // punta
varying float alto;
varying float hoja;
float h2(vec2 p) { p = fract(p * vec2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
float ruido(vec2 x) {
	vec2 i = floor(x); vec2 f = fract(x); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y);
}
void vertex() {
	alto = COLOR.r;
	hoja = COLOR.g * 23.0 + semilla;
	float v = 1.0 - UV.y;                  // (el .glb guarda la v del reves)
	VERTEX += NORMAL * sin(TIME * 6.0 + UV.x * 14.0 + hoja) * 0.022 * v * v;      // ondea
}
void fragment() {
	float u = UV.x * 9.0 + hoja;
	float v = 1.0 - UV.y;                  // (el .glb guarda la v del reves)
	float t = TIME * 1.55;
	// lenguas: picos que corren hacia atras y se afilan hacia arriba
	float dob = (ruido(vec2(u * 0.8, v * 2.0 - t * 2.0)) - 0.5) * 1.1 * v;
	float x = u + dob - 1.25 * pow(v, 1.5) - t * 0.7;        // la punta se va hacia atras: lengua curva
	float celda = floor(x);
	float f = fract(x);
	float alt = 0.0;
	for (int k = -1; k <= 1; k++) {
		float c = celda + float(k);
		float a = h2(vec2(c, 3.7 + floor(hoja)));
		float cima = (0.34 + 0.66 * a * a) * (0.82 + 0.18 * sin(TIME * (5.0 + 4.0 * a) + a * 40.0));
		float d = f - float(k) - 0.35 - 0.25 * a;
		float ancho = d > 0.0 ? 0.95 : 0.6;                    // el lomo de la lengua cae mas tendido: queda peinada hacia atras
		alt = max(alt, cima * pow(max(0.0, 1.0 - abs(d) / ancho), 1.7));
	}
	float n = ruido(vec2(u * 2.1 - t, v * 3.0 - t * 2.6));
	alt = 0.2 + alt * (0.86 + 0.3 * (n - 0.5));
	alt *= clamp(0.35 + 0.65 * energia, 0.3, 1.0) ;
	float q = v / max(alt, 0.01);                              // 0 en la piel, 1 en el borde de la llama
	// trocitos sueltos que se desprenden de las puntas
	float suelto = step(0.86, ruido(vec2(u * 2.6 - t * 1.2, v * 6.0 - t * 4.2))) * step(q, 1.7) * step(v, 0.95) * step(0.35, v);
	if (q > 1.0 && suelto < 0.5) discard;
	if (alto < 0.02) discard;
	float c = q + (n - 0.5) * 0.35;
	vec3 col = c3;
	col = mix(col, c2, step(c, 0.80));
	col = mix(col, c1, step(c, 0.56));
	col = mix(col, c0, step(c, 0.32));
	if (q > 1.0) col = c2;
	ALBEDO = col * (1.0 + 0.12 * clamp(energia - 1.0, 0.0, 4.0));
}
"""
	return _sh_crin


## Brasas sueltas que deja la crin al moverse
func _brasas_crin(m: MeshInstance3D, tonos: Array) -> void:
	var p := CPUParticles3D.new()
	p.local_coords = false
	p.amount = 16
	p.lifetime = 0.9
	var q := QuadMesh.new()
	q.size = Vector2(0.016, 0.03)
	var mt := StandardMaterial3D.new()
	mt.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mt.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mt.billboard_keep_scale = true
	mt.vertex_color_use_as_albedo = true
	mt.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	q.material = mt
	p.mesh = q
	var caja := m.mesh.get_aabb()
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(0.05, caja.size.y * 0.22, caja.size.z * 0.45)
	p.position = caja.get_center()
	p.direction = Vector3(0, 1, -0.5)
	p.spread = 30.0
	p.gravity = Vector3(0, 0.5, 0)
	p.initial_velocity_min = 0.15
	p.initial_velocity_max = 0.6
	p.angle_min = -60.0
	p.angle_max = 60.0
	p.scale_amount_min = 0.5
	var g := Gradient.new()
	g.set_color(0, Color(1.0, 0.75, 0.25))
	g.set_color(1, Color(1.0, 0.15, 0.02, 0.0))
	if tonos.size() == 4:
		g.set_color(0, Color(tonos[1][0], tonos[1][1], tonos[1][2]))
		g.set_color(1, Color(tonos[3][0], tonos[3][1], tonos[3][2], 0.0))
	p.color_ramp = g
	m.get_parent().add_child(p)


var _sh_flujo: Shader
func _shader_flujo() -> Shader:
	if _sh_flujo == null:
		_sh_flujo = Shader.new()
		_sh_flujo.code = """
shader_type spatial;
render_mode cull_back, specular_schlick_ggx;
uniform sampler2D tex : source_color, filter_linear_mipmap;
uniform sampler2D emi_tex : source_color, filter_linear_mipmap;
uniform sampler2D nrm_tex : hint_normal, filter_linear_mipmap;
uniform bool con_relieve = false;      // la criatura trae mapa de normales (escamas con relieve)
uniform vec3 emi_col = vec3(1.0);
uniform bool op_mul = true;
uniform float energia = 1.0;
uniform vec3 nucleo = vec3(0.0);       // de donde sale la energia (pecho), espacio del modelo
uniform float velocidad = 0.9;         // m/s a los que viajan los pulsos
uniform float separacion = 0.35;       // distancia entre pulsos
uniform float metal = 0.35;            // brillo metalico de las escamas (por criatura)
uniform float brillo = 0.6;            // cuanto brillan las escamas (0 mate .. 1 pulido)
uniform float plastico = 0.0;          // 1 = acabado de juguete de plastico nuevo
uniform bool depurar = false;          // pruebas: pinta escama (rojo) / hueso (verde) / cuerno (azul)
varying vec3 lp;
void vertex() { lp = VERTEX; }
float h(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }
void fragment() {
	vec4 a = texture(tex, UV);
	vec3 c = a.rgb;
	if (con_relieve) { NORMAL_MAP = texture(nrm_tex, UV).rgb; NORMAL_MAP_DEPTH = 1.0; }
	float mx = max(c.r, max(c.g, c.b));
	float mn = min(c.r, min(c.g, c.b));
	float sat = (mx - mn) / max(mx, 0.001);
	float lum = dot(c, vec3(0.3, 0.55, 0.15));
	// que material es este pixel (por su color)
	float escama = smoothstep(0.08, 0.22, sat) * step(c.r * 0.9, c.g) * step(c.b * 0.85, c.g);
	float hueso = (1.0 - smoothstep(0.10, 0.28, sat)) * smoothstep(0.42, 0.62, mn);
	float cuerno = (1.0 - smoothstep(0.12, 0.30, sat)) * (1.0 - smoothstep(0.18, 0.34, mx));
	float boca = smoothstep(0.25, 0.45, c.r - c.g) * step(c.b, c.r);
	// las lineas entre escamas son mas oscuras: ahi la superficie es rugosa; el centro brilla
	float centro = smoothstep(0.08, 0.32, lum);
	vec3 alb = mix(c, c * vec3(1.04, 0.99, 0.90), hueso);       // hueso: algo mas calido
	float m_ = metal * escama * centro;
	ALBEDO = alb * (1.0 + 0.55 * m_);                             // el metal oscurece lo difuso: se compensa
	METALLIC = m_;
	RIM = (1.0 * escama * centro + 0.35 * hueso + 0.6 * cuerno) * brillo;    // el borde atrapa la luz
	RIM_TINT = 0.55;
	float rg = mix(1.0, mix(0.85, 0.16, brillo) + 0.30 * (1.0 - centro), escama);
	rg = mix(rg, 0.5, hueso);                                     // hueso: satinado
	rg = mix(rg, 0.38, cuerno);                                   // cuerno/queratina: pulido
	ROUGHNESS = mix(rg, 0.22, boca);                              // boca: humeda
	// DESTELLO ESTILIZADO: un "sol" fijo en el mundo; el reflejo recorre las escamas al moverse
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 wv = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz);
	vec3 hl = normalize(normalize(vec3(0.35, 1.0, 0.55)) + wv);
	float nh = max(dot(wn, hl), 0.0);
	float glint = pow(nh, 36.0) * 1.2 + pow(nh, 8.0) * 0.18;
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	float k_esc = escama * centro * (0.5 + metal);
	vec3 destello = mix(c * 1.6, vec3(1.0, 1.0, 0.95), 0.55) * (glint * (k_esc + 0.8 * cuerno + 0.6 * hueso)
		+ fres * 0.35 * k_esc) * brillo;
	if (plastico > 0.0) {
		// PLASTICO NUEVO: nada de metal; todo liso y pulido, barniz y destellos BLANCOS y nitidos
		float pl = plastico * (1.0 - boca * 0.5);
		METALLIC = mix(METALLIC, 0.0, plastico);
		ALBEDO = mix(ALBEDO, c * 1.06, plastico);                     // color vivo, sin oscurecer
		ROUGHNESS = mix(ROUGHNESS, 0.16 + 0.1 * (1.0 - centro), pl);
		SPECULAR = mix(SPECULAR, 0.75, pl);
		CLEARCOAT = mix(CLEARCOAT, 1.0, pl);
		CLEARCOAT_ROUGHNESS = 0.04;
		RIM = mix(RIM, 0.35, pl);
		RIM_TINT = mix(RIM_TINT, 0.1, pl);                            // reflejo de borde casi blanco
		float g_pl = pow(nh, 90.0) * 2.2 + pow(nh, 22.0) * 0.45 + pow(nh, 5.0) * 0.06;   // punto + halo
		vec3 d_pl = vec3(1.0) * g_pl * (1.0 - 0.4 * (1.0 - centro)) + vec3(0.85, 0.92, 1.0) * fres * 0.22;
		destello = mix(destello, d_pl * pl * brillo, plastico);
	}
	if (depurar) { ALBEDO = vec3(escama, hueso, cuerno) + vec3(0.1) * boca; }
	SPECULAR = 0.15 + 0.85 * escama * centro * brillo + 0.4 * hueso + 0.6 * cuerno + 0.5 * boca;
	// barniz: el reflejo nitido que hace que se lea "metal/escama pulida"
	CLEARCOAT = (escama * centro + 0.6 * cuerno + 0.4 * hueso) * brillo;
	CLEARCOAT_ROUGHNESS = 0.08;
	vec3 t = texture(emi_tex, UV).rgb;
	// venas finas: en la textura apenas llegan a brillar (estan difuminadas); se normalizan
	// para que todas, gordas y finas, tengan el mismo color de energia
	float mt = max(t.r, max(t.g, t.b));
	t = (t / max(mt, 0.001)) * smoothstep(0.03, 0.30, mt);
	vec3 e = op_mul ? emi_col * t : t;
	float d = length(lp - nucleo);
	// pulsos que viajan desde el nucleo hacia fuera (frente brillante con cola que se apaga)
	float fase = fract(d / separacion - TIME * velocidad / separacion);
	float pulso = pow(1.0 - fase, 4.0) + 0.5 * pow(1.0 - fract(fase + 0.5), 8.0);
	// segunda corriente mas rapida y fina por encima (sensacion de flujo continuo)
	float fase2 = fract(d / (separacion * 0.45) - TIME * velocidad * 1.7 / (separacion * 0.45));
	pulso += 0.45 * pow(1.0 - fase2, 10.0);
	// parpadeo electrico por tramos (cada trocito de vena chisporrotea a su ritmo)
	vec3 celda = floor(lp * 18.0);
	float chis = 0.8 + 0.2 * sin(TIME * (25.0 + 30.0 * h(celda)) + 6.28 * h(celda + 3.1));
	EMISSION = e * energia * (0.55 + 2.2 * pulso) * chis + destello;
}
"""
	return _sh_flujo


func _shader_ojo() -> Shader:
	if _sh_ojo == null:
		_sh_ojo = Shader.new()
		_sh_ojo.code = """
shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;
uniform sampler2D tex : source_color, filter_linear_mipmap;
uniform float t = 0.0;
uniform bool solo_blanco = false;
uniform vec2 mirar = vec2(0.0);
uniform float parpado = 0.0;          // 0 abierto, 1 cerrado
uniform float v_arriba = 0.80;        // donde empieza el parpado (UV v)
uniform float v_abajo = 0.22;         // donde llega cerrado del todo
uniform vec3 color_parpado : source_color = vec3(0.36, 0.48, 0.26);
const vec3 AZUL = vec3(0.10, 0.45, 1.0);
void fragment() {
	vec2 uv = UV;
	bool esquina = UV.x > 0.93 && UV.y > 0.93;      // caras de fondo: no se mueven
	if (!esquina) { uv -= mirar; }
	vec3 c = texture(tex, uv).rgb;
	float w = 1.0;
	if (solo_blanco) { w = smoothstep(0.62, 0.80, min(c.r, min(c.g, c.b))); }
	float k = smoothstep(0.0, 0.55, t) * w;
	float lum = dot(c, vec3(0.3, 0.55, 0.15));
	c = mix(c, AZUL * (0.12 + 0.3 * lum), k);
	// parpado: baja desde arriba, borde con linea oscura y algo de sombra debajo
	if (!esquina && parpado > 0.001) {
		float borde = mix(v_arriba, v_abajo, parpado);
		float dentro = smoothstep(borde - 0.004, borde + 0.004, UV.y);
		vec3 piel = color_parpado * (0.78 + 0.22 * smoothstep(borde, borde + 0.12, UV.y));
		float linea = 1.0 - smoothstep(0.0, 0.016, abs(UV.y - borde));
		piel = mix(piel, color_parpado * 0.28, linea * 0.85);
		c = mix(c, piel, max(dentro, linea * step(borde - 0.016, UV.y)));
		c *= 1.0 - 0.35 * (1.0 - smoothstep(0.0, 0.05, borde - UV.y)) * step(UV.y, borde);
	}
	ALBEDO = c;
	EMISSION = AZUL * k * (0.35 + 0.25 * t);
	float abierto = 1.0;
	if (!esquina && parpado > 0.001) { abierto = 1.0 - step(mix(v_arriba, v_abajo, parpado), UV.y); }
	ROUGHNESS = mix(0.9, 0.05, abierto);                         // ojo humedo; el parpado no
	SPECULAR = mix(0.2, 0.9, abierto);
	CLEARCOAT = abierto;
	CLEARCOAT_ROUGHNESS = 0.02;
}
"""
	return _sh_ojo


func clear() -> void:
	_restore()
	data = {}
	mats.clear()
	tintes.clear()
	ojos.clear()
	chispas = null
	estallido = null
	_last_anim = ""
	_anclas.clear()
	_rayos.clear()
	_skel = null
	if _rayo_mi and is_instance_valid(_rayo_mi):
		_rayo_mi.queue_free()
	_rayo_mi = null
	_rayo_mesh = null
	if _luz and is_instance_valid(_luz):
		_luz.queue_free()
	_luz = null
	_ojo_cfg = {}
	_aura = {}
	for ll in _llamas:
		for mi in ll[1]:
			if is_instance_valid(mi):
				mi.queue_free()
		if is_instance_valid(ll[3]):
			ll[3].queue_free()
	_llamas.clear()
	_fuego = {}
	_flujos.clear()
	if _flujo_mi and is_instance_valid(_flujo_mi):
		_flujo_mi.queue_free()
	_flujo_mi = null
	_flujo_mesh = null
	if _aura_luz and is_instance_valid(_aura_luz):
		_aura_luz.queue_free()
	_aura_luz = null


func setup(path: String, model: Node, skeleton: Skeleton3D) -> void:
	clear()
	if not FileAccess.file_exists(path):
		return
	var d = JSON.parse_string(FileAccess.get_file_as_string(path))
	if typeof(d) != TYPE_DICTIONARY:
		return
	data = d
	_ojo_cfg = data.get("_ojos", {})
	_aura = data.get("_aura", {})
	_fuego = data.get("_fuego", {})
	for mi in model.find_children("*", "MeshInstance3D", true, false):
		var m := mi as MeshInstance3D
		for s in m.mesh.get_surface_count():
			var mat := m.get_active_material(s) as StandardMaterial3D
			if mat == null:
				continue
			var nombre := mat.resource_name
			if "phantire_fuego" in nombre:              # la crin de llamas (herramientas/blender/phan_fuego.py)
				var cr := ShaderMaterial.new()
				cr.shader = _shader_crin()
				cr.set_shader_parameter("semilla", randf() * 50.0)
				var tonos: Array = data.get("_crin", [])          # otros colores de llama, del corazon a la punta (Phantire Oscuro: morada)
				for k in tonos.size():
					cr.set_shader_parameter("c%d" % k, Vector3(tonos[k][0], tonos[k][1], tonos[k][2]))
				m.set_surface_override_material(s, cr)
				m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				mats.append([cr, 1.0])
				_brasas_crin(m, tonos)
			elif "ojo" in nombre:
				var so := ShaderMaterial.new()
				so.shader = _shader_ojo()
				so.set_shader_parameter("tex", mat.albedo_texture)
				so.set_shader_parameter("solo_blanco", _ojo_cfg.is_empty())
				so.set_shader_parameter("t", 0.0)
				if not _ojo_cfg.is_empty():
					so.set_shader_parameter("v_arriba", float(_ojo_cfg.get("v_arriba", 0.8)))
					so.set_shader_parameter("v_abajo", float(_ojo_cfg.get("v_abajo", 0.22)))
					var cp: Array = _ojo_cfg.get("color_parpado", [0.36, 0.48, 0.26])
					so.set_shader_parameter("color_parpado", Color(cp[0], cp[1], cp[2]))
				m.set_surface_override_material(s, so)
				ojos.append(so)
			elif mat.emission_enabled and data.has("_flujo"):
				# venas con ENERGIA QUE FLUYE: pulsos que salen del nucleo del pecho y recorren
				# las venas hacia las patas, la cola y la cabeza, con un parpadeo electrico
				var sf := ShaderMaterial.new()
				sf.shader = _shader_flujo()
				sf.set_shader_parameter("tex", mat.albedo_texture)
				sf.set_shader_parameter("emi_tex", mat.emission_texture)
				if mat.normal_enabled and mat.normal_texture != null:
					sf.set_shader_parameter("nrm_tex", mat.normal_texture)
					sf.set_shader_parameter("con_relieve", true)
				sf.set_shader_parameter("emi_col", Vector3(mat.emission.r, mat.emission.g, mat.emission.b))
				sf.set_shader_parameter("op_mul", mat.emission_operator == BaseMaterial3D.EMISSION_OP_MULTIPLY)
				sf.set_shader_parameter("energia", mat.emission_energy_multiplier)
				var fl: Dictionary = data["_flujo"]
				var nb: Array = fl.get("nucleo", [0, 0, 0])            # Blender (x, y, z)
				sf.set_shader_parameter("nucleo", Vector3(nb[0], nb[2], -float(nb[1])))
				sf.set_shader_parameter("velocidad", float(fl.get("velocidad", 0.9)))
				sf.set_shader_parameter("separacion", float(fl.get("separacion", 0.35)))
				var mt_: Dictionary = data.get("_material", {})
				sf.set_shader_parameter("metal", float(mt_.get("metal", 0.35)))
				sf.set_shader_parameter("brillo", float(mt_.get("brillo", 0.6)))
				sf.set_shader_parameter("plastico", float(mt_.get("plastico", 0.0)))
				sf.set_shader_parameter("depurar", OS.get_cmdline_user_args().has("--depurar_material"))
				if OS.get_cmdline_user_args().has("--sin_material"):
					sf.set_shader_parameter("metal", 0.0); sf.set_shader_parameter("brillo", 0.0)
				m.set_surface_override_material(s, sf)
				mats.append([sf, mat.emission_energy_multiplier])
			elif mat.emission_enabled:
				mats.append([mat, mat.emission_energy_multiplier])
			elif "hueso" in nombre:
				var sm := ShaderMaterial.new()
				sm.shader = _shader_tinte()
				sm.set_shader_parameter("tex", mat.albedo_texture)
				sm.set_shader_parameter("solo_blanco", false)
				sm.set_shader_parameter("fuerza", float(data.get("_tinte", 1.0)))   # por criatura
				sm.set_shader_parameter("t", 0.0)
				sm.set_shader_parameter("plastico", float(data.get("_material", {}).get("plastico", 0.0)))
				m.set_surface_override_material(s, sm)
				tintes.append(sm)
	if skeleton == null or not bool(data.get("_electrico", true)):
		return                     # criaturas que no son electricas ("_electrico": false): sin rayos ni chispas
	_skel = skeleton
	var att := BoneAttachment3D.new()
	skeleton.add_child(att)
	var bi := skeleton.find_bone("spine")
	att.bone_name = skeleton.get_bone_name(bi if bi >= 0 else 0)
	_setup_relampagos()
	if not _fuego.is_empty():
		_setup_fuego()
	if data.has("_flujos"):
		_setup_flujos()
	if not _aura.is_empty() and not _anclas_tipo("aura").is_empty():
		_aura_luz = OmniLight3D.new()
		_aura_luz.light_color = Color(0.45, 0.85, 1.0)
		_aura_luz.omni_range = float(_aura.get("alcance_luz", 1.1))
		_aura_luz.shadow_enabled = false
		add_child(_aura_luz)
	if not _anclas.is_empty():
		return                     # con anclas: todo son relampagos de verdad (sin bolitas)
	chispas = _particulas(60, 0.28, false)
	att.add_child(chispas)
	estallido = _particulas(110, 0.45, true)
	att.add_child(estallido)


# ------------------------------------------------------------------ relampagos ----
func _setup_relampagos() -> void:
	for a in data.get("_anclas", []):
		var bi := _skel.find_bone(String(a[0]))
		if bi < 0:
			continue
		# Blender (x, y, z) -> glTF/Godot (x, z, -y), en el espacio del esqueleto
		var p := Vector3(float(a[1]), float(a[3]), -float(a[2]))
		var off: Vector3 = _skel.get_bone_global_rest(bi).affine_inverse() * p
		# fuego: [.., tamano, [dx, dy, dz] hacia donde sale la llama (Blender, gira con el hueso), alto]
		var dir := Vector3.ZERO
		if a.size() > 6 and a[6] is Array:
			dir = _skel.get_bone_global_rest(bi).basis.inverse() * Vector3(float(a[6][0]), float(a[6][2]), -float(a[6][1]))
		_anclas.append([bi, off, String(a[4]) if a.size() > 4 else "", float(a[5]) if a.size() > 5 else 1.0,
			dir, float(a[7]) if a.size() > 7 else 1.7])
	if _anclas.is_empty():
		return
	_rayo_mesh = ImmediateMesh.new()
	_rayo_mi = MeshInstance3D.new()
	_rayo_mi.mesh = _rayo_mesh
	_rayo_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.vertex_color_use_as_albedo = true
	# degradado a lo ancho de la cinta: centro brillante, bordes que se desvanecen (sin "bloques")
	var gt := GradientTexture2D.new()
	gt.width = 4
	gt.height = 64
	gt.fill_from = Vector2(0, 0)
	gt.fill_to = Vector2(0, 1)
	var gg := Gradient.new()
	gg.offsets = PackedFloat32Array([0.0, 0.5, 1.0])
	gg.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 1), Color(1, 1, 1, 0)])
	gt.gradient = gg
	m.albedo_texture = gt
	_rayo_mi.material_override = m
	_rayo_mi.top_level = true
	add_child(_rayo_mi)
	_luz = OmniLight3D.new()
	_luz.light_color = Color(0.45, 0.85, 1.0)
	_luz.omni_range = 2.2
	_luz.light_energy = 0.0
	_luz.shadow_enabled = false
	add_child(_luz)
	_rng.randomize()


# ----------------------------------------------------------------------- fuego ----
## LLAMA: una "lengua" de fuego dibujada por shader en un quad que siempre mira a la camara. Forma de lagrima
## que ruido animado deforma y rompe por arriba en lenguas; nucleo blanco-cian, cuerpo azul y bordes azul
## intenso. Con la base en el ancla; al moverse la criatura la punta se queda atras (viento).
const FUEGO_SHADER := """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
uniform sampler2D ruido : repeat_enable, filter_linear_mipmap;
instance uniform float semilla = 0.0;
instance uniform float fuerza = 1.0;
instance uniform vec3 viento = vec3(0.0);
instance uniform float alto = 1.7;
varying float h;

void vertex() {
	vec3 org = MODEL_MATRIX[3].xyz;
	float s = length(MODEL_MATRIX[0].xyz);
	h = VERTEX.y;                                       // 0 en la base, 1 en la punta
	vec3 der = normalize(INV_VIEW_MATRIX[0].xyz);
	vec3 arr = normalize(mix(INV_VIEW_MATRIX[1].xyz, vec3(0.0, 1.0, 0.0), 0.5));
	vec3 p = org + der * VERTEX.x * s + arr * VERTEX.y * s * alto + viento * h * h * s;
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(p, 1.0);
}

void fragment() {
	float y = 1.0 - UV.y;
	float x = UV.x - 0.5;
	float t = TIME * (1.1 + 0.3 * fuerza);
	vec2 q = vec2(UV.x * 0.8 + semilla, y * 0.7 - t);
	float n1 = texture(ruido, q).r;
	float n2 = texture(ruido, q * 2.4 + vec2(semilla * 1.7, -t * 0.9)).r;
	float n = n1 * 0.6 + n2 * 0.4;
	x += (n1 - 0.5) * 0.5 * y;                          // la punta se mece mas que la base
	// perfil de lagrima: base redonda, panza ancha y punta fina
	float w = 0.42 * sqrt(clamp(y / 0.22, 0.0, 1.0)) * pow(max(1.0 - y, 0.0), 0.6) * (0.75 + 0.5 * n);
	float cuerpo = 1.0 - smoothstep(w * 0.3, w + 0.001, abs(x));
	float lengua = cuerpo * (1.25 - y * (1.75 - n * 1.1));   // arriba se rompe en lenguas sueltas
	float a = smoothstep(0.02, 0.4, lengua);
	float nucleo = smoothstep(0.75, 1.15, lengua) * (1.0 - smoothstep(0.25, 0.6, y));
	vec3 c = mix(vec3(0.02, 0.08, 0.75), vec3(0.15, 0.55, 1.0), smoothstep(0.08, 0.5, lengua));
	c = mix(c, vec3(0.8, 0.95, 1.0), nucleo);
	ALBEDO = c * (0.9 + 0.4 * fuerza);
	ALPHA = a * clamp(0.55 + 0.45 * fuerza, 0.0, 1.0);
}
"""
var _brasa_mat: StandardMaterial3D


## Un quad con el shader de llama (base en el origen, 1 de alto antes de estirarse). Por instancia:
## "semilla" (que no ardan todas igual), "fuerza" (0..2) y "viento" (hacia donde se tumba la punta).
## Lo usan las llamas del Lightdrog Oscuro y la Runa Oscura.
static func malla_llama() -> QuadMesh:
	var sh := Shader.new()
	sh.code = FUEGO_SHADER
	var nz := FastNoiseLite.new()
	nz.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	nz.frequency = 0.035
	nz.fractal_octaves = 3
	var nt := NoiseTexture2D.new()
	nt.width = 128
	nt.height = 128
	nt.seamless = true
	nt.generate_mipmaps = true
	nt.noise = nz
	var mat := ShaderMaterial.new()
	mat.shader = sh
	mat.set_shader_parameter("ruido", nt)
	var quad := QuadMesh.new()
	quad.size = Vector2(1, 1)
	quad.center_offset = Vector3(0, 0.5, 0)              # la base de la llama, en el ancla
	quad.material = mat
	return quad


func _setup_fuego() -> void:
	var quad := malla_llama()
	# brasas: chispitas que se escapan hacia arriba
	var tex := GradientTexture2D.new()
	tex.width = 32
	tex.height = 32
	tex.fill = GradientTexture2D.FILL_RADIAL
	tex.fill_from = Vector2(0.5, 0.5)
	tex.fill_to = Vector2(0.5, 0.0)
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.3, 1.0])
	g.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 0.6), Color(1, 1, 1, 0)])
	tex.gradient = g
	_brasa_mat = StandardMaterial3D.new()
	_brasa_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_brasa_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_brasa_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_brasa_mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	_brasa_mat.vertex_color_use_as_albedo = true
	_brasa_mat.albedo_texture = tex
	_brasa_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	var rampa := Gradient.new()
	rampa.offsets = PackedFloat32Array([0.0, 0.15, 1.0])
	rampa.colors = PackedColorArray([Color(0.7, 0.92, 1.0, 0.0), Color(0.5, 0.85, 1.0, 1.0), Color(0.1, 0.3, 1.0, 0.0)])
	var bq := QuadMesh.new()
	bq.size = Vector2(0.022, 0.022)
	bq.material = _brasa_mat
	var k := 0
	for i in _anclas_tipo("fuego"):
		var tam: float = _anclas[i][3]
		var llamas: Array = []
		for j in 2:                                        # dos lenguas por ancla: mas volumen
			var mi := MeshInstance3D.new()
			mi.mesh = quad
			mi.top_level = true
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			mi.extra_cull_margin = 1.0                     # el shader la estira y la tumba
			mi.set_instance_shader_parameter("semilla", fmod(float(k) * 0.371 + float(j) * 0.53, 1.0) * 9.0)
			add_child(mi)
			llamas.append(mi)
		var p := CPUParticles3D.new()
		p.mesh = bq
		p.amount = int(5 * clampf(tam, 0.6, 2.0))
		p.lifetime = 0.8
		p.local_coords = false
		p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
		p.emission_sphere_radius = 0.04 * tam
		p.direction = Vector3.UP
		p.spread = 25.0
		p.initial_velocity_min = 0.3
		p.initial_velocity_max = 0.7
		p.gravity = Vector3(0, 1.0, 0)
		p.color_ramp = rampa
		p.top_level = true
		p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(p)
		_llamas.append([i, llamas, tam, p, Vector3.ZERO, Vector3.INF])
		k += 1


func _tick_fuego(intensidad: float) -> void:
	if _llamas.is_empty() or _skel == null:
		return
	var delta := maxf(get_process_delta_time(), 0.001)
	var esc := _skel.global_transform.basis.get_scale().x       # las llamas crecen con la criatura
	for ll in _llamas:
		var pos := _ancla_pos(ll[0])
		var antes: Vector3 = ll[5]
		var vel := Vector3.ZERO if antes == Vector3.INF else (pos - antes) / delta
		ll[5] = pos
		# viento: la punta se va hacia atras del movimiento (suavizado)
		var v_obj := (-vel * 0.12).limit_length(0.9)
		ll[4] = (ll[4] as Vector3).lerp(v_obj, clampf(delta * 8.0, 0.0, 1.0))
		var tam: float = ll[2]
		var base: float = 0.11 * esc * tam * (0.8 + 0.3 * intensidad)
		var anc: Array = _anclas[ll[0]]
		var sale := Vector3.ZERO                       # direccion propia de la llama (los ojos: hacia delante)
		if anc[4] != Vector3.ZERO:
			sale = (_skel.global_transform.basis * _skel.get_bone_global_pose(anc[0]).basis * anc[4]) / esc
		var llamas: Array = ll[1]
		for j in llamas.size():
			var mi: MeshInstance3D = llamas[j]
			var s := base * (1.0 if j == 0 else 0.7) * (1.0 + 0.08 * sin(_t * (7.0 + j * 3.0) + float(ll[0])))
			mi.global_transform = Transform3D(Basis.from_scale(Vector3.ONE * s), pos)
			mi.set_instance_shader_parameter("fuerza", intensidad)
			mi.set_instance_shader_parameter("viento", ll[4] + sale)
			mi.set_instance_shader_parameter("alto", anc[5])
		var p: CPUParticles3D = ll[3]
		p.global_position = pos
		p.scale_amount_min = esc
		p.scale_amount_max = esc * 1.6


# -------------------------------------------------------------- energia que fluye ----
## FLUJOS (opcional, "_flujos" en el json): corrientes de energia azul que nacen en un punto (los ojos del
## Lightdrog Oscuro) y fluyen hacia atras pegadas al cuerpo. Cada una es una cinta que siempre mira a la
## camara, por puntos anclados a huesos: [{"puntos": [[hueso, x, y, z], ...], "ancho": 0.06, "aparece": 3}].
## "aparece" (opcional): indice del punto donde empieza a verse; antes va escondida (p. ej. por dentro del
## craneo, donde la cinta, al mirar a la camara, atravesaria el hueso) y alli nace como un hilo fino.
## El final de la corriente va con retraso (al moverse se queda atras, como una estela). El shader hace
## avanzar la energia del principio al final: un filamento brillante que serpentea dentro de un velo
## azul con pulsos que corren por ella, y bordes rotos que se deshacen.
const FLUJO_SHADER := """
shader_type spatial;
// mezcla normal (no aditiva): sobre el hueso blanco la energia sigue siendo AZUL, no se quema a blanco
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
uniform sampler2D ruido : repeat_enable, filter_linear_mipmap;

void fragment() {
	float u_ = UV.x;                                   // a lo largo de toda la cinta
	float aparece = COLOR.b;                           // antes de aqui no se ve (va por dentro del cuerpo)
	float u = clamp((u_ - aparece) / max(1.0 - aparece, 0.01), 0.0, 1.0);   // 0 = donde nace a la vista
	float v = UV.y * 2.0 - 1.0;                        // a lo ancho
	float semilla = COLOR.g * 10.0;
	float fuerza = COLOR.r;
	float t = TIME * 0.9;
	float n1 = texture(ruido, vec2(u * 1.6 - t, 0.13 + semilla)).r;
	float n2 = texture(ruido, vec2(u * 4.0 - t * 1.8, 0.61 + semilla)).r;
	float n3 = texture(ruido, vec2(u * 9.0 - t * 2.6, UV.y * 0.8 + semilla)).r;
	// nace como un hilo fino en el ojo, se abre y se deshace al final
	float abre = smoothstep(0.02, 0.3, u);
	float env = smoothstep(0.0, 0.06, u) * (1.0 - smoothstep(0.55, 1.0, u));
	float ancho = env * abre * (0.35 + 0.75 * n1);
	float centro = (n2 - 0.5) * 0.9 * abre;            // serpentea mas lejos del ojo
	float d = abs(v - centro);
	float velo = (1.0 - smoothstep(ancho * 0.2, ancho + 0.001, d)) * (0.55 + 0.6 * n3);
	velo *= smoothstep(0.18, 0.3, n3 + 0.4 * (1.0 - u));      // bordes rotos, sobre todo al final
	float hilo = 1.0 - smoothstep(0.0, 0.04 + 0.08 * env, abs(v - centro * 0.8));
	hilo *= smoothstep(0.0, 0.03, u) * (1.0 - smoothstep(0.4, 0.9, u));
	float pulsos = 0.55 + 0.45 * sin(u * 26.0 - TIME * 7.0 + n1 * 5.0);
	vec3 azul = vec3(0.08, 0.35, 1.0);
	vec3 cian = vec3(0.45, 0.85, 1.0);
	float a = clamp(velo * pulsos * 0.75 + hilo * (0.7 + 0.3 * pulsos), 0.0, 1.0);
	ALBEDO = mix(azul, cian, clamp(hilo, 0.0, 1.0)) * (1.3 + 0.5 * pulsos * hilo);
	ALPHA = a * clamp(fuerza, 0.0, 1.0) * step(aparece, u_);
}
"""
var _flujos: Array = []          # [{"pt": [[bone, offset]], "pos": [Vector3], "ancho": float, "semilla": float}]
var _flujo_mi: MeshInstance3D
var _flujo_mesh: ImmediateMesh


func _setup_flujos() -> void:
	var k := 0
	for f in data.get("_flujos", []):
		var pts: Array = []
		for p in f.get("puntos", []):
			var bi := _skel.find_bone(String(p[0]))
			if bi < 0:
				continue
			var q := Vector3(float(p[1]), float(p[3]), -float(p[2]))        # Blender -> Godot
			pts.append([bi, _skel.get_bone_global_rest(bi).affine_inverse() * q])
		if pts.size() >= 2:
			_flujos.append({"pt": pts, "pos": [], "ancho": float(f.get("ancho", 0.06)), "semilla": fmod(k * 0.37, 1.0),
				"aparece": clampi(int(f.get("aparece", 0)), 0, pts.size() - 2)})
			k += 1
	if _flujos.is_empty():
		return
	_flujo_mesh = ImmediateMesh.new()
	_flujo_mi = MeshInstance3D.new()
	_flujo_mi.mesh = _flujo_mesh
	_flujo_mi.top_level = true
	_flujo_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_flujo_mi.extra_cull_margin = 16384.0
	var sm := ShaderMaterial.new()
	sm.shader = Shader.new()
	sm.shader.code = FLUJO_SHADER
	sm.set_shader_parameter("ruido", (malla_llama().material as ShaderMaterial).get_shader_parameter("ruido"))
	_flujo_mi.material_override = sm
	add_child(_flujo_mi)


static func _catmull(a: Vector3, b: Vector3, c: Vector3, d: Vector3, t: float) -> Vector3:
	var t2 := t * t
	var t3 := t2 * t
	return 0.5 * ((2.0 * b) + (-a + c) * t + (2.0 * a - 5.0 * b + 4.0 * c - d) * t2 + (-a + 3.0 * b - 3.0 * c + d) * t3)


func _tick_flujos(intensidad: float) -> void:
	if _flujo_mesh == null or _skel == null:
		return
	var delta := maxf(get_process_delta_time(), 0.001)
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var esc := _skel.global_transform.basis.get_scale().x
	_flujo_mesh.clear_surfaces()
	_flujo_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
	for f in _flujos:
		var pts: Array = f.pt
		var pos: Array = f.pos
		var n := pts.size()
		# cada punto sigue a su hueso; cuanto mas lejos del nacimiento, con mas retraso (estela)
		for i in n:
			var obj: Vector3 = _skel.global_transform * (_skel.get_bone_global_pose(pts[i][0]) * pts[i][1])
			if pos.size() < n:
				pos.append(obj)
			else:
				var rig := lerpf(40.0, 7.0, float(i) / float(n - 1))
				pos[i] = (pos[i] as Vector3).lerp(obj, clampf(delta * rig, 0.0, 1.0))
		# curva suave por los puntos
		var curva: Array = []
		for i in n - 1:
			var a: Vector3 = pos[maxi(i - 1, 0)]
			var b: Vector3 = pos[i]
			var c: Vector3 = pos[i + 1]
			var d: Vector3 = pos[mini(i + 2, n - 1)]
			for s in 8:
				curva.append(_catmull(a, b, c, d, float(s) / 8.0))
		curva.append(pos[n - 1])
		var largo := 0.0
		var acum: Array = [0.0]
		for i in range(1, curva.size()):
			largo += (curva[i] as Vector3).distance_to(curva[i - 1])
			acum.append(largo)
		var w: float = f.ancho * esc
		var col := Color(intensidad, f.semilla, float(acum[int(f.aparece) * 8]) / largo, 1.0)
		var izq: Array = []
		var der: Array = []
		for i in curva.size():
			var p: Vector3 = curva[i]
			var tg: Vector3 = (curva[mini(i + 1, curva.size() - 1)] as Vector3) - (curva[maxi(i - 1, 0)] as Vector3)
			var lado := tg.cross(cam.global_position - p).normalized() * w
			izq.append(p - lado)
			der.append(p + lado)
		for i in curva.size() - 1:
			var u0: float = acum[i] / largo
			var u1: float = acum[i + 1] / largo
			for q in [[izq[i], u0, 0.0], [der[i], u0, 1.0], [der[i + 1], u1, 1.0],
					[izq[i], u0, 0.0], [der[i + 1], u1, 1.0], [izq[i + 1], u1, 0.0]]:
				_flujo_mesh.surface_set_color(col)
				_flujo_mesh.surface_set_uv(Vector2(q[1], q[2]))
				_flujo_mesh.surface_add_vertex(q[0])
	_flujo_mesh.surface_end()


func _ancla_pos(i: int) -> Vector3:
	var a = _anclas[i]
	return _skel.global_transform * (_skel.get_bone_global_pose(a[0]) * a[1])


func _anclas_tipo(tipo: String) -> Array:
	var r: Array = []
	for i in _anclas.size():
		if _anclas[i][2] == tipo:
			r.append(i)
	return r


func _dir_azar(ymin: float) -> Vector3:
	return Vector3(_rng.randf_range(-1, 1), _rng.randf_range(ymin, 1), _rng.randf_range(-1, 1)).normalized()


func _nuevo_rayo(intensidad: float, grande := false) -> Dictionary:
	var cuernos := _anclas_tipo("cuerno")
	var lomo := _anclas_tipo("lomo")
	var pecho := _anclas_tipo("pecho")
	var cola := _anclas_tipo("cola")
	var a := -1
	var b := -1
	var libre := Vector3.ZERO
	var tipo := _rng.randi_range(0, 9)
	if grande and not pecho.is_empty():
		a = pecho[0]
		libre = _dir_azar(-0.3) * _rng.randf_range(0.6, 1.1)
	elif tipo <= 2 and cuernos.size() >= 2:
		a = cuernos[0]; b = cuernos[1]                       # arco entre los cuernos
	elif tipo <= 5 and lomo.size() >= 2:
		var k := _rng.randi_range(0, lomo.size() - 2)
		a = lomo[k]; b = lomo[min(k + _rng.randi_range(1, 2), lomo.size() - 1)]   # salta entre pinchos
	elif tipo <= 7 and not pecho.is_empty() and not lomo.is_empty():
		a = pecho[0]; b = lomo[_rng.randi_range(0, lomo.size() - 1)]
	elif tipo == 8 and not cuernos.is_empty() and not lomo.is_empty():
		a = cuernos[_rng.randi_range(0, cuernos.size() - 1)]; b = lomo[0]
	elif not cola.is_empty():
		a = cola[0]
		libre = _dir_azar(0.2) * 0.35
	else:
		a = _rng.randi_range(0, _anclas.size() - 1)
		libre = _dir_azar(0.0) * 0.3
	return {"a": a, "b": b, "libre": libre, "vida": _rng.randf_range(0.05, 0.14) * (2.2 if grande else 1.0),
		"semilla": _rng.randi(), "ancho": (1.6 if grande else 1.0) * (0.7 + 0.6 * intensidad), "edad": 0.0}


func _rayo_suelo() -> Dictionary:
	# del cuerpo al suelo, cayendo un poco hacia fuera
	var a := _rng.randi_range(0, _anclas.size() - 1)
	var p := _ancla_pos(a)
	var fuera := Vector3(_rng.randf_range(-1, 1), 0, _rng.randf_range(-1, 1)).normalized() * _rng.randf_range(0.3, 0.7)
	var suelo_y := _skel.global_transform.origin.y
	return {"a": a, "b": -1, "libre": Vector3(fuera.x, suelo_y - p.y, fuera.z), "vida": _rng.randf_range(0.18, 0.3),
		"semilla": _rng.randi(), "ancho": 1.4, "edad": 0.0}


## ---- efectos de los ataques especiales (rayos con puntos fijos en el mundo)
func _centro_suelo() -> Vector3:
	var pech := _anclas_tipo("pecho")
	var c: Vector3 = _ancla_pos(pech[0]) if not pech.is_empty() else _skel.global_transform.origin
	c.y = _skel.global_transform.origin.y + 0.02
	return c


func _delante() -> Vector3:
	# Blender -Y (hacia donde mira la criatura) -> glTF/Godot +Z
	var f := _skel.global_transform.basis * Vector3(0, 0, 1)
	f.y = 0.0
	return f.normalized()


func _rayo_fijo(p0: Vector3, p1: Vector3, vida: float, ancho: float) -> Dictionary:
	return {"a": -1, "b": -1, "p0": p0, "p1": p1, "libre": Vector3.ZERO, "vida": vida,
		"semilla": _rng.randi(), "ancho": ancho, "edad": 0.0}


func _disparo_corazon() -> void:
	# rayo gordo que sale del nucleo del pecho hacia delante (con dos o tres ramas paralelas)
	var ori := _anclas_tipo("boca")                 # sale por la boca si la hay, si no del pecho
	if ori.is_empty():
		ori = _anclas_tipo("pecho")
	if ori.is_empty():
		return
	var p0 := _ancla_pos(ori[0])
	var f := _delante()
	for k in 3:
		var fin := p0 + f * _rng.randf_range(2.6, 3.4) + Vector3(_rng.randf_range(-0.2, 0.2), _rng.randf_range(-0.1, 0.35), _rng.randf_range(-0.2, 0.2))
		_rayos.append(_rayo_fijo(p0, fin, _rng.randf_range(0.05, 0.09), 3.2 if k == 0 else 1.6))


func _anillo_suelo() -> void:
	# onda de rayos que sale por el suelo en todas direcciones
	var c := _centro_suelo()
	var n := 16
	if objetivo and is_instance_valid(objetivo):
		# y otra onda que estalla bajo las patas del rival
		var o := objetivo.global_position + Vector3(0, 0.02, 0)
		for k in 12:
			var ang := TAU * (float(k) + _rng.randf_range(-0.3, 0.3)) / 12.0
			var d := Vector3(cos(ang), 0, sin(ang))
			_rayos.append(_rayo_fijo(o + d * 0.1, o + d * _rng.randf_range(0.6, 1.0), _rng.randf_range(0.25, 0.4), 1.6))
	for k in n:
		var ang := TAU * (float(k) + _rng.randf_range(-0.3, 0.3)) / n
		var d := Vector3(cos(ang), 0, sin(ang))
		var p0 := c + d * 0.25
		var p1 := c + d * _rng.randf_range(1.2, 1.9)
		_rayos.append(_rayo_fijo(p0, p1, _rng.randf_range(0.25, 0.4), 1.8))


## La maza de la cola golpea: onda de rayos por el suelo alrededor de la maza, rayos de la maza al suelo y
## otra onda bajo las patas del rival
func _mazazo() -> void:
	var cola := _anclas_tipo("cola")
	if cola.is_empty():
		_anillo_suelo()
		return
	var pech := _anclas_tipo("pecho")
	var ref: Vector3 = _ancla_pos(pech[0]) if not pech.is_empty() else _skel.global_transform.origin
	var maza: Vector3 = _ancla_pos(cola[0])
	for i in cola:                                       # la maza: el punto de la cola mas lejos del pecho
		var p := _ancla_pos(i)
		if p.distance_to(ref) > maza.distance_to(ref):
			maza = p
	var suelo := Vector3(maza.x, _skel.global_transform.origin.y + 0.02, maza.z)
	for k in 14:
		var ang := TAU * (float(k) + _rng.randf_range(-0.3, 0.3)) / 14.0
		var d := Vector3(cos(ang), 0, sin(ang))
		_rayos.append(_rayo_fijo(suelo + d * 0.12, suelo + d * _rng.randf_range(0.8, 1.4), _rng.randf_range(0.22, 0.36), 1.8))
	for k in 5:
		var ang2 := _rng.randf() * TAU
		_rayos.append(_rayo_fijo(maza, suelo + Vector3(cos(ang2), 0, sin(ang2)) * _rng.randf_range(0.2, 0.5), _rng.randf_range(0.08, 0.14), 2.4))
	if objetivo and is_instance_valid(objetivo):
		var o := objetivo.global_position + Vector3(0, 0.02, 0)
		for k in 10:
			var ang3 := TAU * (float(k) + _rng.randf_range(-0.3, 0.3)) / 10.0
			var d3 := Vector3(cos(ang3), 0, sin(ang3))
			_rayos.append(_rayo_fijo(o + d3 * 0.1, o + d3 * _rng.randf_range(0.5, 0.9), _rng.randf_range(0.22, 0.36), 1.6))


func _rayo_cielo() -> void:
	if objetivo and is_instance_valid(objetivo):
		# cae ENCIMA del rival: unos al lomo, otros al suelo pegado a el
		var o := objetivo.global_position
		var ang2 := _rng.randf() * TAU
		var punto: Vector3
		if _rng.randf() < 0.55:
			punto = o + Vector3(_rng.randf_range(-0.15, 0.15), _rng.randf_range(0.35, 0.6), _rng.randf_range(-0.3, 0.3))
		else:
			punto = o + Vector3(cos(ang2), 0, sin(ang2)) * _rng.randf_range(0.2, 0.6) + Vector3(0, 0.02, 0)
		var alto := punto + Vector3(_rng.randf_range(-0.5, 0.5), 4.5, _rng.randf_range(-0.5, 0.5))
		_rayos.append(_rayo_fijo(alto, punto, _rng.randf_range(0.1, 0.2), 2.8))
		return
	# rayo que cae del cielo a un punto del suelo alrededor
	var c := _centro_suelo()
	var ang := _rng.randf() * TAU
	var r := _rng.randf_range(0.7, 2.0)
	var suelo := c + Vector3(cos(ang), 0, sin(ang)) * r
	var cielo := suelo + Vector3(_rng.randf_range(-0.4, 0.4), 4.0, _rng.randf_range(-0.4, 0.4))
	_rayos.append(_rayo_fijo(cielo, suelo, _rng.randf_range(0.09, 0.18), 2.6))


func _rayo_propio(n := 4) -> void:
	var dest := _anclas_tipo("cuerno")
	if dest.is_empty():
		dest = _anclas_tipo("aura")
	if dest.is_empty():
		return
	for k in n:
		var p1 := _ancla_pos(dest[_rng.randi_range(0, dest.size() - 1)])
		var p0 := p1 + Vector3(_rng.randf_range(-0.3, 0.3), 4.5, _rng.randf_range(-0.3, 0.3))
		_rayos.append(_rayo_fijo(p0, p1, _rng.randf_range(0.12, 0.22), 3.0 if k == 0 else 1.8))
	for _k in 6:                                    # la descarga le recorre el cuerpo
		_rayos.append(_nuevo_rayo(1.0, true))


func _en_ventana(lista: Array, pos: float) -> bool:
	for w in lista:
		if pos >= float(w[0]) and pos <= float(w[1]):
			return true
	return false


func _cruza(t: float, pos: float) -> bool:
	return (_last_pos < t and t <= pos) or (pos < _last_pos and (t > _last_pos or t <= pos))


func _mini_rayo(intensidad: float) -> Dictionary:
	# arco corto que "repta" pegado al cuerpo (sustituye a las chispas redondas)
	var a := _rng.randi_range(0, _anclas.size() - 1)
	return {"a": a, "b": -1, "libre": _dir_azar(-0.6) * _rng.randf_range(0.12, 0.26),
		"vida": _rng.randf_range(0.04, 0.09), "semilla": _rng.randi(), "ancho": 0.55 + 0.3 * intensidad, "edad": 0.0}


func _quebrado(p0: Vector3, p1: Vector3, semilla: int, salto: float) -> PackedVector3Array:
	var r := RandomNumberGenerator.new()
	r.seed = semilla
	var pts := PackedVector3Array([p0, p1])
	var amp := p0.distance_to(p1) * 0.20
	for _n in 5:                                    # desplazamiento del punto medio
		var nuevo := PackedVector3Array()
		for i in pts.size() - 1:
			var a := pts[i]
			var b := pts[i + 1]
			nuevo.append(a)
			nuevo.append((a + b) * 0.5 + Vector3(r.randf_range(-1, 1), r.randf_range(-1, 1), r.randf_range(-1, 1)) * amp)
		nuevo.append(pts[pts.size() - 1])
		pts = nuevo
		amp *= 0.55
	var n := pts.size()
	for i in n:                                     # arco hacia arriba (la chispa "salta")
		pts[i] += Vector3.UP * sin(float(i) / float(n - 1) * PI) * salto
	return pts


func _cinta(pts: PackedVector3Array, cam: Vector3, ancho: float, col: Color) -> void:
	var n := pts.size()
	for i in n - 1:
		var a := pts[i]
		var b := pts[i + 1]
		var lado := (b - a).cross(cam - a).normalized() * ancho
		var w0 := sin(float(i) / float(n - 1) * PI) * 0.6 + 0.4          # mas fino en las puntas
		var w1 := sin(float(i + 1) / float(n - 1) * PI) * 0.6 + 0.4
		_rayo_mesh.surface_set_color(col)
		_rayo_mesh.surface_set_uv(Vector2(0.5, 0.0)); _rayo_mesh.surface_add_vertex(a - lado * w0)
		_rayo_mesh.surface_set_uv(Vector2(0.5, 1.0)); _rayo_mesh.surface_add_vertex(a + lado * w0)
		_rayo_mesh.surface_set_uv(Vector2(0.5, 1.0)); _rayo_mesh.surface_add_vertex(b + lado * w1)
		_rayo_mesh.surface_set_uv(Vector2(0.5, 0.0)); _rayo_mesh.surface_add_vertex(a - lado * w0)
		_rayo_mesh.surface_set_uv(Vector2(0.5, 1.0)); _rayo_mesh.surface_add_vertex(b + lado * w1)
		_rayo_mesh.surface_set_uv(Vector2(0.5, 0.0)); _rayo_mesh.surface_add_vertex(b - lado * w1)


func _dibujar_rayos(delta: float, intensidad: float) -> void:
	if _rayo_mesh == null:
		return
	_rayo_mesh.clear_surfaces()
	var objetivo := int(round(intensidad * 6.0))
	var vivos: Array = []
	for r in _rayos:
		r.edad += delta
		if r.edad < r.vida:
			vivos.append(r)
	_rayos = vivos
	while _rayos.size() < objetivo:
		_rayos.append(_nuevo_rayo(intensidad))
	# mini arcos pegados al cuerpo en lugar de bolitas
	var n_mini := int(round(intensidad * 5.0))
	for _k in n_mini:
		if _rng.randf() < 0.5:
			_rayos.append(_mini_rayo(intensidad))
	if _rayos.is_empty():
		return
	var cam3d := get_viewport().get_camera_3d()
	var cam: Vector3 = cam3d.global_position if cam3d else Vector3(0, 1, 5)
	_rayo_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
	for r in _rayos:
		var p0: Vector3 = r.p0 if r.has("p0") else _ancla_pos(r.a)
		var p1: Vector3 = r.p1 if r.has("p1") else (_ancla_pos(r.b) if r.b >= 0 else p0 + r.libre)
		var vida_k: float = 1.0 - pow(r.edad / r.vida, 2.0)
		var sem: int = r.semilla + int(r.edad * 60.0)          # cambia de forma mientras vive
		var largo := p0.distance_to(p1)
		var pts := _quebrado(p0, p1, sem, largo * 0.12)
		var a: float = r.ancho
		_cinta(pts, cam, 0.045 * a, Color(0.10, 0.45, 1.0, 0.30 * vida_k))      # halo ancho y suave
		_cinta(pts, cam, 0.016 * a, Color(0.45, 0.90, 1.0, 0.9 * vida_k))       # cuerpo cian
		_cinta(pts, cam, 0.006 * a, Color(3.0, 3.6, 4.0, vida_k))               # nucleo blanco HDR
		var rr := RandomNumberGenerator.new()
		rr.seed = sem + 77
		for k in rr.randi_range(1, 2):                              # ramas
			var j := rr.randi_range(2, pts.size() - 3)
			var dir := (pts[j + 1] - pts[j - 1]).normalized()
			var lat := dir.cross(Vector3(rr.randf_range(-1, 1), rr.randf_range(-1, 1), rr.randf_range(-1, 1))).normalized()
			var fin := pts[j] + (dir * 0.5 + lat).normalized() * largo * rr.randf_range(0.15, 0.35)
			var rama := _quebrado(pts[j], fin, sem + 13 * (k + 1), 0.0)
			_cinta(rama, cam, 0.022 * a, Color(0.10, 0.45, 1.0, 0.22 * vida_k))
			_cinta(rama, cam, 0.005 * a, Color(2.0, 2.8, 3.4, 0.8 * vida_k))
	_rayo_mesh.surface_end()


func _particulas(n: int, vida: float, burst: bool) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = n
	p.lifetime = vida
	p.one_shot = burst
	p.explosiveness = 1.0 if burst else 0.0
	p.emitting = false
	p.local_coords = false
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.40 if not burst else 0.30
	p.direction = Vector3.UP
	p.spread = 180.0
	p.gravity = Vector3.ZERO
	p.initial_velocity_min = 0.6 if not burst else 2.0
	p.initial_velocity_max = 1.5 if not burst else 4.0
	p.damping_min = 2.0
	p.damping_max = 4.0
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.3
	var sc := Curve.new()
	sc.add_point(Vector2(0, 1)); sc.add_point(Vector2(1, 0))
	p.scale_amount_curve = sc
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 1))
	g.set_color(1, Color(0.3, 0.9, 1.0, 0.0))
	p.color_ramp = g
	var q := QuadMesh.new()
	q.size = Vector2(0.06, 0.06)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_color = Color(2.2, 2.8, 3.2)        # HDR: chispas que brillan de verdad
	var gt := GradientTexture2D.new()          # punto de luz redondo
	gt.fill = GradientTexture2D.FILL_RADIAL
	gt.fill_from = Vector2(0.5, 0.5)
	gt.fill_to = Vector2(1.0, 0.5)
	var gg := Gradient.new()
	gg.set_color(0, Color(1, 1, 1, 1))
	gg.set_color(1, Color(0.4, 0.95, 1.0, 0.0))
	gt.gradient = gg
	m.albedo_texture = gt
	q.material = m
	p.mesh = q
	return p


func _sample(keys: Array, t: float) -> float:
	if keys.is_empty():
		return 0.0
	if t <= keys[0][0]:
		return keys[0][1]
	var lo := 0
	var hi := keys.size() - 1
	while hi - lo > 1:                          # busqueda binaria (claves cada 0.04 s)
		var mid := (lo + hi) / 2
		if keys[mid][0] <= t:
			lo = mid
		else:
			hi = mid
	var a = keys[lo]
	var b = keys[hi]
	return lerp(float(a[1]), float(b[1]), clamp((t - a[0]) / max(b[0] - a[0], 0.0001), 0.0, 1.0))


func _restore() -> void:
	for e in mats:
		if is_instance_valid(e[0]):
			_set_energia(e[0], e[1])
	if chispas and is_instance_valid(chispas):
		chispas.emitting = false
	for m in tintes:
		if is_instance_valid(m):
			m.set_shader_parameter("t", 0.0)
	for m in ojos:
		if is_instance_valid(m):
			m.set_shader_parameter("t", 0.0)
	_rayos.clear()
	if _rayo_mesh:
		_rayo_mesh.clear_surfaces()
	if _luz and is_instance_valid(_luz):
		_luz.light_energy = 0.0


# ------------------------------------------------------------------------ ojos ----
func _tick_ojos(delta: float, d: Dictionary, pos: float, tinte: float) -> void:
	if ojos.is_empty() or _ojo_cfg.is_empty():
		return
	# parpadeo automatico (a veces doble)
	_parp_t -= delta
	if _parp_t <= 0.0 and _parp_fase < 0.0:
		_parp_fase = 0.0
	var p_auto := 0.0
	if _parp_fase >= 0.0:
		_parp_fase += delta
		var dur := 0.16
		p_auto = sin(clamp(_parp_fase / dur, 0.0, 1.0) * PI)
		if _parp_fase >= dur:
			_parp_fase = -1.0
			_parp_t = _rng.randf_range(0.18, 0.3) if _rng.randf() < 0.2 else _rng.randf_range(2.2, 5.0)
	# mirada: pequenos saltos de un punto a otro, suavizados
	_mirar_t -= delta
	if _mirar_t <= 0.0:
		var mm: Array = _ojo_cfg.get("mirar", [0.035, 0.025])
		_mirar_obj = Vector2(_rng.randf_range(-0.4, 1.0) * mm[0], _rng.randf_range(-1.0, 0.6) * mm[1])
		if _rng.randf() < 0.4:
			_mirar_obj = Vector2(mm[0] * 0.6, 0.0)          # mirar al frente
		_mirar_t = _rng.randf_range(0.8, 2.6)
	_mirar = _mirar.lerp(_mirar_obj, clamp(delta * 18.0, 0.0, 1.0))
	# al cargarse entorna los ojos; las animaciones pueden traer su propia curva
	var p_anim := _sample(d.get("parpado", []), pos) if d.has("parpado") else 0.0
	var p := clampf(max(max(p_auto, p_anim), 0.32 * smoothstep(0.2, 0.9, tinte)), 0.0, 1.0)
	for m in ojos:
		m.set_shader_parameter("parpado", p)
		m.set_shader_parameter("mirar", _mirar * (1.0 - 0.6 * tinte))


func _tick_aura(delta: float) -> void:
	var au := _anclas_tipo("aura")
	if au.is_empty():
		return
	var ritmo: float = float(_aura.get("ritmo", 26.0))            # lenguas por segundo
	var n := int(ritmo * delta) + (1 if _rng.randf() < fmod(ritmo * delta, 1.0) else 0)
	for _k in n:
		var a: int = au[_rng.randi_range(0, au.size() - 1)]
		if _rng.randf() < 0.3 and au.size() > 1:
			var b: int = au[_rng.randi_range(0, au.size() - 1)]
			if b != a:                                           # arco entre dos puntos de la cabeza
				_rayos.append({"a": a, "b": b, "libre": Vector3.ZERO, "vida": _rng.randf_range(0.05, 0.11),
					"semilla": _rng.randi(), "ancho": 0.7, "edad": 0.0})
				continue
		# lengua que sube como una llama electrica
		var dir := Vector3(_rng.randf_range(-0.6, 0.6), _rng.randf_range(0.5, 1.0), _rng.randf_range(-0.6, 0.6)).normalized()
		_rayos.append({"a": a, "b": -1, "libre": dir * _rng.randf_range(0.07, 0.2) * float(_aura.get("tamano", 1.0)),
			"vida": _rng.randf_range(0.06, 0.15), "semilla": _rng.randi(), "ancho": _rng.randf_range(0.45, 0.85), "edad": 0.0})
	if _aura_luz:
		var c := Vector3.ZERO
		for i in au:
			c += _ancla_pos(i)
		_aura_luz.global_position = c / au.size() + Vector3(0, float(_aura.get("altura_luz", 0.35)), 0)   # por encima de la cabeza (no dentro de la boca)
		var parp := 0.7 + 0.3 * sin(_t * 31.0) * sin(_t * 17.0 + 0.8)
		_aura_luz.light_energy = float(_aura.get("luz", 1.6)) * parp


func tick(anim: String, pos: float, playing: bool) -> void:
	var delta := get_process_delta_time()
	_t += delta
	if not _aura.is_empty():
		_tick_aura(delta)
	if not _llamas.is_empty():                   # el fuego se aviva con el brillo de la animacion
		var dd: Dictionary = data.get(anim, {})
		_tick_fuego(clampf(_sample(dd.get("brillo", []), pos) if dd.has("brillo") else 0.5, 0.3, 2.0))
	if _flujo_mesh:                              # la energia se aviva con el brillo de la animacion
		var df: Dictionary = data.get(anim, {})
		_tick_flujos(clampf(0.7 + 0.3 * (_sample(df.get("brillo", []), pos) if df.has("brillo") else 0.0), 0.7, 1.6))
	if not data.has(anim):
		if _last_anim != "":
			_restore()
		_last_anim = ""
		_tick_ojos(delta, {}, 0.0, 0.0)
		if not _aura.is_empty():
			_dibujar_rayos(delta, 0.0)          # el aura se sigue viendo en idle / walk
		return
	var d: Dictionary = data[anim]
	var br := _sample(d.get("brillo", []), pos) if d.has("brillo") else 1.0
	for e in mats:
		_set_energia(e[0], e[1] * br)
	var ti := _sample(d.get("tinte", []), pos)
	for m in tintes:
		m.set_shader_parameter("t", ti)
	for m in ojos:
		m.set_shader_parameter("t", ti if _ojo_cfg.is_empty() else 0.0)
	var ch := _sample(d.get("chispas", []), pos)
	if chispas:
		chispas.emitting = playing and ch > 0.15
	if playing and anim == _last_anim:
		for t in d.get("estallido", []):
			var hit: bool = (_last_pos < t and t <= pos) or (pos < _last_pos and (t > _last_pos or t <= pos))
			if hit:
				if estallido:
					estallido.restart()
					estallido.emitting = true
				_flash = 1.0
				if not _anclas.is_empty():
					for _k in 9:                         # descarga: rayos grandes desde el pecho
						_rayos.append(_nuevo_rayo(1.0, true))
					for _k in 4:                         # y rayos que bajan al suelo
						_rayos.append(_rayo_suelo())
		# ataques especiales
		if not _anclas.is_empty():
			for t in d.get("anillo", []):
				if _cruza(float(t), pos):
					_anillo_suelo()
					_flash = 1.0
			for t in d.get("maza", []):              # Mazazo de cola: la maza se estrella contra el suelo
				if _cruza(float(t), pos):
					_mazazo()
					_flash = 1.0
			# RAYO PROPIO: la criatura se lo provoca -> cae del cielo sobre su cabeza / cuernos
			for t in d.get("rayo_propio", []):
				if _cruza(float(t), pos):
					_rayo_propio()
					_flash = 1.0
			if _en_ventana(d.get("rayo_propio_tormenta", []), pos) and _rng.randf() < 0.5:
				_rayo_propio(1)
				_flash = max(_flash, 0.7)
			if _en_ventana(d.get("disparo", []), pos):
				_disparo_corazon()
				_flash = max(_flash, 0.8)
			if _en_ventana(d.get("tormenta", []), pos) and _rng.randf() < 0.55:
				_rayo_cielo()
				_flash = max(_flash, 0.6)
	_flash = max(0.0, _flash - delta * 3.5)
	var intens := clampf(ch, 0.0, 1.0) if playing else 0.0
	# parado (el visor en pausa) los rayos se congelan... salvo con aura: esa sigue soltando lenguas aunque la
	# animacion acabe (p.ej. el Max derrotado en el suelo), y si no envejecen se amontonan sin fin
	_dibujar_rayos(delta if playing or not _aura.is_empty() else 0.0, intens)
	if _luz:
		var pech := _anclas_tipo("pecho")
		if not pech.is_empty():
			_luz.global_position = _ancla_pos(pech[0]) + Vector3(0, 0.15, 0)
		var parpadeo := 0.65 + 0.35 * sin(_t * 47.0) * sin(_t * 23.0 + 1.7)
		_luz.light_energy = (1.8 * intens * parpadeo + 6.0 * _flash) if playing else 0.0
	_tick_ojos(delta, d, pos, ti)
	_last_anim = anim
	_last_pos = pos
