extends Node3D
## RUNA OSCURA: el premio de ganar el Coliseo Relampago por primera vez. Usada en el bestiario sobre un
## Lightdrog Max lo vuelve OSCURO para siempre (DatosCombate.OSCUROS).
## Todo hecho aqui, sin modelo externo: una esquirla de obsidiana facetada con un sigilo grabado que brilla
## en azul (un ojo de pupila rasgada dentro de un anillo, con dos cuernos), flotando sobre llamas azules.
## Mide 1 de alto. vista(tam) la mete en un recuadro de UI (SubViewport con su propio mundo).

const Rayos := preload("res://scripts/rayos.gd")

const SHADER := """
shader_type spatial;
uniform float brillo = 1.0;

float seg(vec2 p, vec2 a, vec2 b) {
	vec2 pa = p - a, ba = b - a;
	float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
	return length(pa - ba * h);
}

// el sigilo: anillo, ojo (dos arcos) con la pupila rasgada, cuernos y dos marcas a los lados
float glifo(vec2 p) {
	float d = abs(length(p) - 0.5);
	float ojo = max(length(p - vec2(0.0, -0.3)) - 0.42, length(p - vec2(0.0, 0.3)) - 0.42);
	d = min(d, abs(ojo));
	d = min(d, seg(p, vec2(0.0, -0.2), vec2(0.0, 0.2)));          // pupila
	d = min(d, seg(p, vec2(0.0, -0.5), vec2(0.0, -0.92)));        // cola del sigilo
	d = min(d, seg(p, vec2(0.2, 0.46), vec2(0.36, 0.86)));        // cuernos
	d = min(d, seg(p, vec2(-0.2, 0.46), vec2(-0.36, 0.86)));
	d = min(d, seg(p, vec2(0.5, 0.0), vec2(0.72, 0.1)));
	d = min(d, seg(p, vec2(-0.5, 0.0), vec2(-0.72, 0.1)));
	return d;
}

void fragment() {
	float m = 0.0;
	float halo = 0.0;
	if (UV.x >= 0.0) {                                   // solo las dos caras grandes llevan grabado
		vec2 p = (UV - 0.5) * 2.0;
		float d = glifo(p);
		m = 1.0 - smoothstep(0.03, 0.06, d);
		halo = exp(-d * 14.0) * 0.6;
	}
	float pulso = 0.7 + 0.3 * sin(TIME * 2.3);
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	ALBEDO = mix(vec3(0.02, 0.025, 0.04), vec3(0.5, 0.8, 1.0), m * 0.35);
	METALLIC = 0.1;
	ROUGHNESS = 0.22;
	SPECULAR = 0.3;
	EMISSION = vec3(0.15, 0.55, 1.0) * (m * 3.2 + halo) * pulso * brillo + vec3(0.1, 0.3, 1.0) * rim * 0.5 * brillo;
}
"""

var brillo := 1.0                 # se puede animar (al usarla en el bestiario la runa se enciende del todo)
var flotar := true
var pieza: Node3D
var _mat: ShaderMaterial
var _luz: OmniLight3D
var _llamas: Array = []
var _t := 0.0


func _ready() -> void:
	pieza = Node3D.new()
	add_child(pieza)
	var mi := MeshInstance3D.new()
	mi.mesh = _malla()
	_mat = ShaderMaterial.new()
	_mat.shader = Shader.new()
	_mat.shader.code = SHADER
	mi.material_override = _mat
	pieza.add_child(mi)
	_luz = OmniLight3D.new()
	_luz.light_color = Color(0.3, 0.6, 1.0)
	_luz.omni_range = 2.2
	_luz.shadow_enabled = false
	_luz.position = Vector3(0, -0.75, 0.15)          # desde las llamas, por debajo
	add_child(_luz)
	# llamas azules debajo de la punta: la runa levita sobre ellas
	var quad := Rayos.malla_llama()
	for i in 5:
		var ll := MeshInstance3D.new()
		ll.mesh = quad
		ll.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		ll.extra_cull_margin = 1.0
		var ang := TAU * float(i) / 5.0
		ll.position = Vector3(cos(ang) * 0.09, -0.66, sin(ang) * 0.09)
		ll.scale = Vector3.ONE * (0.34 if i % 2 == 0 else 0.26)
		ll.set_instance_shader_parameter("semilla", float(i) * 1.83)
		add_child(ll)
		_llamas.append(ll)
	# chispas que suben girando alrededor
	var p := CPUParticles3D.new()
	var bq := QuadMesh.new()
	bq.size = Vector2(0.03, 0.03)
	var bm := StandardMaterial3D.new()
	bm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	bm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	bm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	bm.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	bm.vertex_color_use_as_albedo = true
	var bt := GradientTexture2D.new()
	bt.width = 32
	bt.height = 32
	bt.fill = GradientTexture2D.FILL_RADIAL
	bt.fill_from = Vector2(0.5, 0.5)
	bt.fill_to = Vector2(0.5, 0.0)
	var bg := Gradient.new()
	bg.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 0)])
	bt.gradient = bg
	bm.albedo_texture = bt
	bq.material = bm
	p.mesh = bq
	p.amount = 26
	p.lifetime = 1.6
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_RING
	p.emission_ring_axis = Vector3.UP
	p.emission_ring_radius = 0.42
	p.emission_ring_inner_radius = 0.25
	p.emission_ring_height = 0.05
	p.position.y = -0.55
	p.direction = Vector3.UP
	p.spread = 10.0
	p.gravity = Vector3.ZERO
	p.initial_velocity_min = 0.25
	p.initial_velocity_max = 0.5
	p.orbit_velocity_min = 0.15
	p.orbit_velocity_max = 0.3
	var rampa := Gradient.new()
	rampa.offsets = PackedFloat32Array([0.0, 0.2, 1.0])
	rampa.colors = PackedColorArray([Color(0.6, 0.9, 1.0, 0.0), Color(0.45, 0.8, 1.0, 1.0), Color(0.1, 0.3, 1.0, 0.0)])
	p.color_ramp = rampa
	add_child(p)


func _process(delta: float) -> void:
	_t += delta
	if flotar:
		pieza.rotation.y += delta * 0.9
		pieza.position.y = sin(_t * 1.6) * 0.04
	_mat.set_shader_parameter("brillo", brillo)
	_luz.light_energy = (0.8 + 0.3 * sin(_t * 2.3)) * brillo
	for ll in _llamas:
		ll.set_instance_shader_parameter("fuerza", 0.6 + 0.6 * brillo)


## La esquirla: contorno de 8 puntas (punta arriba larga, hombros, punta abajo), caras grandes delante y
## detras con bisel hasta el canto; facetada (normales planas) y con un poco de irregularidad de piedra.
func _malla() -> ArrayMesh:
	var borde := [Vector2(0, 0.62), Vector2(0.17, 0.36), Vector2(0.27, 0.12), Vector2(0.24, -0.22),
		Vector2(0.12, -0.44), Vector2(0, -0.6), Vector2(-0.13, -0.42), Vector2(-0.25, -0.2),
		Vector2(-0.26, 0.14), Vector2(-0.16, 0.38)]
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	var fuera: Array = []        # canto (z = 0)
	var dentro: Array = []       # cara grande (un poco mas pequena), delante (+z) y detras (-z)
	for v in borde:
		var j := Vector2(rng.randf_range(-0.015, 0.015), rng.randf_range(-0.015, 0.015))
		fuera.append(Vector3(v.x + j.x, v.y + j.y, rng.randf_range(-0.01, 0.01)))
		dentro.append(Vector2(v.x * 0.72, v.y * 0.8 + 0.01))
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(-1)                                  # facetas planas
	var n: int = borde.size()
	var gros := [0.11, -0.11]
	for lado in 2:
		var z: float = gros[lado]
		var cara: Array = []
		for i in n:
			var d: Vector2 = dentro[i]
			cara.append(Vector3(d.x, d.y, z + rng.randf_range(-0.006, 0.006)))
		# UV de la cara: el sigilo ocupa el centro (detras, en espejo para que se lea igual)
		var uv := func(q: Vector3) -> Vector2:
			var x := q.x if lado == 0 else -q.x
			return Vector2(x / 0.5 + 0.5, 0.5 - (q.y - 0.02) / 0.5)
		var c := Vector3(0, 0.01, z * 1.15)                   # el centro, algo abombado
		for i in n:
			var a: Vector3 = cara[i]
			var b: Vector3 = cara[(i + 1) % n]
			var tri := [c, a, b] if lado == 0 else [c, b, a]
			for q in tri:
				st.set_uv(uv.call(q))
				st.add_vertex(q)
			# bisel hasta el canto (sin grabado: UV fuera)
			var fa: Vector3 = fuera[i]
			var fb: Vector3 = fuera[(i + 1) % n]
			var quad := [a, fa, fb, a, fb, b] if lado == 0 else [a, fb, fa, a, b, fb]
			for q in quad:
				st.set_uv(Vector2(-1, -1))
				st.add_vertex(q)
	st.generate_normals()
	return st.commit()


## Un recuadro de UI con la runa girando (fondo transparente, su propia luz)
static func vista(tam: Vector2) -> SubViewportContainer:
	var cont := SubViewportContainer.new()
	cont.custom_minimum_size = tam
	cont.stretch = true
	cont.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var vp := SubViewport.new()
	vp.own_world_3d = true
	vp.transparent_bg = true
	vp.msaa_3d = Viewport.MSAA_4X
	cont.add_child(vp)
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#9fb4d8")
	env.ambient_light_energy = 0.5
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	env.glow_intensity = 0.6
	var we := WorldEnvironment.new()
	we.environment = env
	vp.add_child(we)
	var sol := DirectionalLight3D.new()
	sol.rotation_degrees = Vector3(-35, 35, 0)
	sol.light_energy = 1.4
	vp.add_child(sol)
	var cam := Camera3D.new()
	cam.fov = 35
	cam.position = Vector3(0, 0.05, 2.9)
	vp.add_child(cam)
	var r = load("res://scripts/runa_oscura.gd").new()
	vp.add_child(r)
	return cont
