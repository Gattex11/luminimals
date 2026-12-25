extends RefCounted
## AGUA DE VERDAD para los ataques del Skylance y del Isopod (la usan proyectil.gd y combate.gd).
## Una superficie de agua NO es un color: deja ver lo que hay detras, deformado (refraccion), refleja el cielo en los bordes
## (fresnel), brilla con la luz y se rompe en espuma blanca donde va rapida.
##   manguera(color, radio, espuma)       -> chorro a presion que nace en la boca y se alarga hasta la punta (manguera_largo)
##   burbuja(radio)                       -> pompa con borde irisado
##   salpicon(padre, pos, color, escala)  -> corona de agua, gotas que caen, bruma y ondas en el suelo
##   remolino(color, radio, alto)         -> tromba que gira alrededor de la criatura
##   ola(padre, desde, hasta, color, escala)  -> una ola que crece, avanza y rompe encima del rival
##   tajo(padre, pos, color, escala, giro)    -> abanico de agua que deja un coletazo
##   goteo(color, caja)                   -> gotas que le van cayendo a una criatura mojada

const AZUL := Color(0.30, 0.68, 0.92)
const ABISMO := Color(0.42, 0.24, 0.95)

const RUIDO := """
float azar(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
float ruido(vec3 p) {
	vec3 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(azar(i), azar(i + vec3(1,0,0)), f.x), mix(azar(i + vec3(0,1,0)), azar(i + vec3(1,1,0)), f.x), f.y),
		mix(mix(azar(i + vec3(0,0,1)), azar(i + vec3(1,0,1)), f.x), mix(azar(i + vec3(0,1,1)), azar(i + vec3(1,1,1)), f.x), f.y), f.z);
}
float olas(vec3 p) { return ruido(p) * 0.6 + ruido(p * 2.3 + 7.0) * 0.28 + ruido(p * 5.1 + 3.0) * 0.12; }
"""

## modo: 0 manguera (la espuma crece hacia la punta) · 1 remolino · 2 ola (cresta) · 3 corona · 4 tajo
const SUPERFICIE := """
shader_type spatial;
render_mode cull_disabled, depth_draw_never, shadows_disabled;
uniform sampler2D pantalla : hint_screen_texture, filter_linear_mipmap, repeat_disable;
uniform vec3 tinte : source_color = vec3(0.30, 0.68, 0.92);
uniform float opaco = 1.0;
uniform float espuma = 0.4;
uniform float cuerpo = 0.42;           // 0 cristalina .. 1 agua densa
uniform float corre = 3.0;             // a que velocidad fluye a lo largo de UV.y
uniform vec2 grano = vec2(3.0, 4.0);   // vueltas del dibujo alrededor y a lo largo
uniform float bulto = 0.03;            // cuanto sobresalen las ondas
uniform float rompe = 0.0;             // 0 entera .. 1 deshecha en jirones
uniform int modo = 0;
varying float alt;
""" + RUIDO + """
vec3 punto(vec2 uv, float t) {
	float a = uv.x * 6.28318;
	return vec3(cos(a) * grano.x * 0.5, sin(a) * grano.x * 0.5, uv.y * grano.y - t * corre);
}
void vertex() {
	alt = olas(punto(UV, TIME));
	VERTEX += NORMAL * (alt - 0.5) * 2.0 * bulto;
}
void fragment() {
	float t = TIME;
	vec3 p = punto(UV, t);
	float h = olas(p * 1.7);
	float hx = olas(punto(UV + vec2(0.012, 0.0), t) * 1.7) - h;
	float hy = olas(punto(UV + vec2(0.0, 0.012), t) * 1.7) - h;
	vec3 n = normalize(NORMAL);
	n *= dot(n, VIEW) < 0.0 ? -1.0 : 1.0;                    // siempre mirando a la camara
	n = normalize(n + (TANGENT * hx + BINORMAL * hy) * -5.0);
	NORMAL = n;
	float fr = pow(1.0 - clamp(dot(n, VIEW), 0.0, 1.0), 3.0);
	vec3 det = textureLod(pantalla, clamp(SCREEN_UV - n.xy * 0.045, 0.002, 0.998), 1.2).rgb;
	// espuma: hilos blancos que corren con el agua
	float hilos = olas(vec3(p.xy * 2.6, p.z * 0.9));
	float mucha = espuma;
	float borde = 1.0;
	if (modo == 0) { mucha += 0.40 * smoothstep(0.30, 0.0, UV.y); }
	if (modo == 1) { mucha += 0.35 * smoothstep(0.75, 1.0, UV.y); borde = smoothstep(0.0, 0.12, UV.y) * smoothstep(1.0, 0.86, UV.y); }
	if (modo == 2) { mucha += 0.75 * smoothstep(0.62, 0.95, UV.y); borde = smoothstep(0.0, 0.10, UV.x) * smoothstep(1.0, 0.90, UV.x) * smoothstep(0.0, 0.12, UV.y); }
	if (modo == 3) { mucha += 0.45 * smoothstep(0.45, 1.0, UV.y); borde = smoothstep(1.0, 0.70, UV.y + (h - 0.5) * 0.9); }
	if (modo == 4) { mucha += 0.35 * smoothstep(0.55, 1.0, UV.y); borde = smoothstep(0.0, 0.35, UV.x) * smoothstep(1.0, 0.92, UV.x) * smoothstep(0.0, 0.45, UV.y + (h - 0.5) * 0.6); }
	float encaje = olas(p * vec3(6.0, 6.0, 4.0) + 11.0);          // la espuma no es una mancha: es un encaje de burbujitas
	float blanco = smoothstep(1.02 - mucha * 0.62, 1.22 - mucha * 0.52, hilos + 0.22 + (encaje - 0.5) * 0.55);
	// cuerpo del agua: oscura donde es gruesa, turquesa luminosa donde le pasa la luz (ondas altas y cresta)
	vec3 honda = tinte * tinte * 0.55;
	vec3 clara = mix(tinte, vec3(0.55, 1.0, 0.98) * (0.4 + tinte), 0.45);
	float luz = clamp(h * 1.25 - 0.25 + (modo == 2 ? UV.y * 0.55 - 0.15 : 0.12), 0.0, 1.0);
	vec3 agua = mix(det * mix(vec3(1.0), tinte * 1.35, 0.7), mix(honda, clara, luz), cuerpo);
	agua = mix(agua, mix(tinte, vec3(0.92, 0.97, 1.0), 0.6), fr * 0.6);
	ALBEDO = mix(vec3(0.0), mix(tinte, vec3(1.0), 0.80), blanco) * 0.55;
	EMISSION = agua * (1.0 - blanco) + mix(tinte, vec3(1.0), 0.72) * blanco * 0.62;
	ROUGHNESS = mix(0.06, 0.65, blanco);
	SPECULAR = 0.75;
	float jir = smoothstep(rompe - 0.12, rompe + 0.10, h * 0.9 + 0.12);
	ALPHA = clamp(opaco * borde * (rompe > 0.001 ? jir : 1.0), 0.0, 1.0);
}
"""

const POMPA := """
shader_type spatial;
render_mode cull_back, depth_draw_never, shadows_disabled;
uniform sampler2D pantalla : hint_screen_texture, filter_linear_mipmap, repeat_disable;
uniform vec3 tinte : source_color = vec3(0.30, 0.68, 0.92);
uniform float fase = 0.0;
void vertex() {
	float t = TIME * 7.0 + fase;
	VERTEX *= 1.0 + 0.07 * vec3(sin(t), sin(t + 2.1), sin(t + 4.2));
}
void fragment() {
	float f = 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fr = pow(f, 2.6);
	vec3 det = textureLod(pantalla, clamp(SCREEN_UV - NORMAL.xy * 0.06 * f, 0.002, 0.998), 0.0).rgb;
	vec3 iris = 0.5 + 0.5 * cos(6.283 * (vec3(0.0, 0.33, 0.67) + f * 1.4 + NORMAL.y * 0.35 + fase * 0.1));
	EMISSION = det * 0.96 + mix(tinte, iris, 0.35) * fr * 0.95 + tinte * 0.05;
	ALBEDO = vec3(0.0);
	ROUGHNESS = 0.03;
	SPECULAR = 1.0;
	ALPHA = 0.92;
}
"""

## ondas que se abren en el suelo mojado
const CHARCO := """
shader_type spatial;
render_mode cull_disabled, depth_draw_never, shadows_disabled;
uniform sampler2D pantalla : hint_screen_texture, filter_linear_mipmap, repeat_disable;
uniform vec3 tinte : source_color = vec3(0.30, 0.68, 0.92);
uniform float edad = 0.0;              // 0 recien caida .. 1 seca
""" + RUIDO + """
void fragment() {
	vec2 q = (UV - 0.5) * 2.0;
	float r = length(q);
	float a = atan(q.y, q.x);
	float filo = 0.30 + 0.60 * sqrt(edad) + (ruido(vec3(cos(a) * 2.2, sin(a) * 2.2, 4.0)) - 0.5) * 0.22;
	float dentro = smoothstep(filo, filo - 0.07, r);
	float fren = sqrt(edad) * 1.15;
	float o = sin((r - fren) * 38.0) * exp(-abs(r - fren) * 7.0) * (1.0 - edad);
	vec2 em = (q / max(r, 0.01)) * o * 0.05 + (vec2(ruido(vec3(q * 7.0, TIME)), ruido(vec3(q * 7.0 + 9.0, TIME))) - 0.5) * 0.02;
	vec3 det = textureLod(pantalla, clamp(SCREEN_UV + em, 0.002, 0.998), 1.0).rgb;
	float cresta = smoothstep(0.25, 0.85, o);
	EMISSION = det * mix(vec3(1.0), tinte * 1.4, 0.45) + tinte * 0.05 + vec3(0.75, 0.9, 1.0) * cresta * 0.55;
	ALBEDO = vec3(0.0);
	NORMAL = normalize(NORMAL + vec3(em * 9.0, 0.0));
	ROUGHNESS = 0.05;
	SPECULAR = 0.9;
	ALPHA = dentro * smoothstep(1.0, 0.55, edad) * 0.92;
}
"""

static var _sh := {}


static func _mat(cod: String, col: Color) -> ShaderMaterial:
	if not _sh.has(cod):
		var s := Shader.new()
		s.code = cod.replace("cull_disabled", "cull_back") if cod == SUPERFICIE else cod
		_sh[cod] = s
		if cod == SUPERFICIE:
			var s2 := Shader.new()
			s2.code = cod.replace("cull_disabled", "cull_front")
			_sh[cod + "lejos"] = s2
	var m := ShaderMaterial.new()
	m.shader = _sh[cod]
	if cod == SUPERFICIE:                       # primero la pared de lejos y luego la de cerca (si no, los triangulos se pisan a rayas)
		m.shader = _sh[cod + "lejos"]
		m.next_pass = ShaderMaterial.new()
		m.next_pass.shader = _sh[cod]
	_pon(m, "tinte", col)
	return m


static func _pon(m: ShaderMaterial, que: String, v) -> void:
	m.set_shader_parameter(que, v)
	if m.next_pass:
		m.next_pass.set_shader_parameter(que, v)


static func _pieza(malla: Mesh, mat: Material) -> MeshInstance3D:
	var n := MeshInstance3D.new()
	n.mesh = malla
	n.material_override = mat
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return n


## Rejilla nu x nv puesta donde diga f(u, v) -> Vector3
static func _rejilla(nu: int, nv: int, f: Callable) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for j in nv + 1:
		for i in nu + 1:
			var uv := Vector2(float(i) / nu, float(j) / nv)
			st.set_uv(uv)
			st.add_vertex(f.call(uv.x, uv.y))
	for j in nv:
		for i in nu:
			var a := j * (nu + 1) + i
			for k in [a, a + 1, a + nu + 1, a + 1, a + nu + 2, a + nu + 1]:
				st.add_index(k)
	st.generate_normals()
	st.generate_tangents()
	return st.commit()


## GOTAS: se estiran en la direccion en que vuelan y caen con su peso
static func gotas(col: Color, r: float, cantidad: int, vida: float, vel: Vector2, gravedad: float) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.local_coords = false
	p.amount = cantidad
	p.lifetime = vida
	p.lifetime_randomness = 0.35
	var s := SphereMesh.new()
	s.radius = r
	s.height = r * 5.5                         # alargada: el eje Y sigue a la velocidad
	s.radial_segments = 8
	s.rings = 5
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(col.lerp(Color.WHITE, 0.55), 0.78)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.05
	m.metallic_specular = 0.9
	m.emission_enabled = true
	m.emission = col.lerp(Color.WHITE, 0.35)
	m.emission_energy_multiplier = 0.28
	m.rim_enabled = true
	m.rim = 0.8
	s.material = m
	p.mesh = s
	p.particle_flag_align_y = true
	p.direction = Vector3.UP
	p.spread = 180.0
	p.initial_velocity_min = vel.x
	p.initial_velocity_max = vel.y
	p.gravity = Vector3(0, gravedad, 0)
	p.scale_amount_min = 0.3
	p.scale_amount_max = 1.25
	var c := Curve.new()
	c.add_point(Vector2(0, 0.7))
	c.add_point(Vector2(0.15, 1))
	c.add_point(Vector2(1, 0.25))
	p.scale_amount_curve = c
	return p


static var _nube: GradientTexture2D

## BRUMA: agua pulverizada, una nubecilla blanda
static func bruma(col: Color, r: float, cantidad: int, vida: float, vel: float) -> CPUParticles3D:
	if _nube == null:
		_nube = GradientTexture2D.new()
		_nube.fill = GradientTexture2D.FILL_RADIAL
		_nube.fill_from = Vector2(0.5, 0.5)
		_nube.fill_to = Vector2(0.5, 0.0)
		var g := Gradient.new()
		g.set_color(0, Color(1, 1, 1, 0.55))
		g.set_color(1, Color(1, 1, 1, 0))
		_nube.gradient = g
	var p := CPUParticles3D.new()
	p.local_coords = false
	p.amount = cantidad
	p.lifetime = vida
	var q := QuadMesh.new()
	q.size = Vector2.ONE * r * 2.0
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_texture = _nube
	m.vertex_color_use_as_albedo = true
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.billboard_keep_scale = true
	q.material = m
	p.mesh = q
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = r * 0.5
	p.spread = 180.0
	p.initial_velocity_min = vel * 0.3
	p.initial_velocity_max = vel
	p.damping_min = vel * 1.2
	p.damping_max = vel * 1.6
	p.gravity = Vector3(0, -0.25, 0)
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.3
	var c := Curve.new()
	c.add_point(Vector2(0, 0.4))
	c.add_point(Vector2(1, 1))
	p.scale_amount_curve = c
	var g2 := Gradient.new()
	g2.set_color(0, Color(col.lerp(Color.WHITE, 0.6), 0.5))
	g2.set_color(1, Color(col.lerp(Color.WHITE, 0.6), 0.0))
	p.color_ramp = g2
	return p


## CHORRO A PRESION: el nodo es la PUNTA (vuela hacia -Z); el tubo llega por detras (+Z) hasta la boca
static func manguera(col: Color, radio: float, espuma: float) -> Node3D:
	var n := Node3D.new()
	for k in 2:                                 # un corazon denso y una funda deshilachada
		var rr := radio * (1.0 if k == 0 else 1.45)
		var malla := _rejilla(18, 30, func(u: float, v: float) -> Vector3:
			var a := u * TAU
			var g := rr * (0.55 + 0.45 * (1.0 - v)) * smoothstep(-0.02, 0.10, v)     # fino en la boca, gordo al llegar, y la punta redonda
			return Vector3(cos(a) * g, sin(a) * g, v))
		var m := _mat(SUPERFICIE, col)
		_pon(m, "espuma", espuma + 0.25 * k)
		_pon(m, "corre", -7.0)
		_pon(m, "grano", Vector2(2.4, 5.0))
		_pon(m, "bulto", rr * 0.30)
		_pon(m, "rompe", 0.0 if k == 0 else 0.55)
		var t := _pieza(malla, m)
		t.name = "Tubo%d" % k
		t.scale.z = 0.01
		n.add_child(t)
	var g1 := gotas(col, radio * 0.10, 180, 0.55, Vector2(0.4, 2.2) * radio * 9.0, -7.0)
	g1.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	g1.emission_sphere_radius = radio * 0.9
	n.add_child(g1)
	n.add_child(bruma(col, radio * 1.7, 34, 0.5, radio * 6.0))
	return n


static func manguera_largo(n: Node3D, largo: float) -> void:
	for k in 2:
		var t := n.get_node_or_null("Tubo%d" % k)
		if t:
			t.scale.z = maxf(largo, 0.01)


static func burbuja(r: float, col := AZUL) -> MeshInstance3D:
	var s := SphereMesh.new()
	s.radius = r
	s.height = r * 2.0
	s.radial_segments = 20
	s.rings = 12
	var m := _mat(POMPA, col)
	_pon(m, "fase", randf() * TAU)
	return _pieza(s, m)


static func charco(padre: Node, pos: Vector3, col: Color, radio: float, dura := 1.7) -> void:
	var q := PlaneMesh.new()
	q.size = Vector2.ONE * radio * 2.0
	var m := _mat(CHARCO, col)
	var n := _pieza(q, m)
	padre.add_child(n)
	n.global_position = Vector3(pos.x, 0.012 + randf() * 0.006, pos.z)
	n.rotation.y = randf() * TAU
	var tw := n.create_tween()
	tw.tween_method(func(x: float): _pon(m, "edad", x), 0.02, 1.0, dura)
	tw.tween_callback(n.queue_free)


## SALPICON: la corona se abre y se deshace, las gotas saltan y caen, y el suelo queda haciendo ondas
static func salpicon(padre: Node, pos: Vector3, col: Color, escala: float, pompas := 0) -> void:
	var raiz := Node3D.new()
	padre.add_child(raiz)
	raiz.global_position = pos
	for k in 2:
		var m := _mat(SUPERFICIE, col)
		_pon(m, "modo", 3)
		_pon(m, "espuma", 0.45)
		_pon(m, "corre", 1.2)
		_pon(m, "grano", Vector2(5.0, 1.6))
		_pon(m, "bulto", 0.10 * escala)
		var fase := randf() * TAU
		var cor := _pieza(_rejilla(40, 10, func(u: float, v: float) -> Vector3:
			var a := u * TAU
			var pico := 0.72 + 0.28 * sin(a * 7.0 + fase) * sin(a * 3.0 + fase * 2.0)
			var r := 0.22 + 0.34 * v * v + 0.10 * v
			return Vector3(cos(a) * r, v * 0.62 * pico, sin(a) * r)), m)
		raiz.add_child(cor)
		var fin := (1.7 if k == 0 else 1.05) * escala
		cor.scale = Vector3(0.3, 0.2, 0.3) * escala
		cor.position.y = -0.12 * escala
		cor.rotation = Vector3(randf_range(-0.2, 0.2), 0, randf_range(-0.2, 0.2))
		var tw := cor.create_tween().set_parallel()
		tw.tween_property(cor, "scale", Vector3(fin, fin * (0.95 if k == 0 else 1.7), fin), 0.42).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
		tw.tween_property(cor, "position:y", -0.55 * escala, 0.5).set_delay(0.22).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		tw.tween_method(func(x: float): _pon(m, "rompe", x), 0.0, 1.05, 0.58).set_delay(0.12)
	for d in [[0.017, 130, 0.95, Vector2(1.4, 4.4)], [0.008, 220, 0.8, Vector2(1.8, 6.0)]]:
		var g := gotas(col, d[0] * escala, d[1], d[2], d[3] * escala, -9.0 * escala)
		g.one_shot = true
		g.explosiveness = 0.94
		g.spread = 75.0
		g.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
		g.emission_sphere_radius = 0.16 * escala
		raiz.add_child(g)
		g.emitting = true
	var b := bruma(col, 0.34 * escala, 16, 0.75, 1.5 * escala)
	b.one_shot = true
	b.explosiveness = 0.9
	raiz.add_child(b)
	b.emitting = true
	for i in pompas:
		var p := burbuja(randf_range(0.04, 0.11) * escala, col)
		raiz.add_child(p)
		p.position = Vector3(randf_range(-1, 1), randf_range(-0.6, 0.8), randf_range(-1, 1)) * 0.3 * escala
		var tw := p.create_tween().set_parallel()
		var dura := randf_range(0.5, 1.15)
		tw.tween_property(p, "position", p.position + Vector3(randf_range(-0.7, 0.7), randf_range(0.5, 1.3), randf_range(-0.7, 0.7)) * escala, dura).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		tw.tween_property(p, "scale", Vector3.ONE * 1.5, 0.07).set_delay(dura - 0.07)
		tw.chain().tween_callback(p.hide)
	charco(padre, pos, col, 1.25 * escala)
	raiz.get_tree().create_timer(1.6).timeout.connect(raiz.queue_free)


## REMOLINO: dos trombas, una dentro de otra, que giran cada una a su ritmo. Va dentro de la criatura.
static func remolino(col: Color, radio: float, alto: float) -> Node3D:
	var n := Node3D.new()
	for k in 2:
		var f := 1.0 if k == 0 else 0.72
		var m := _mat(SUPERFICIE, col)
		_pon(m, "modo", 1)
		_pon(m, "espuma", 0.36)
		_pon(m, "corre", 1.3 + k)
		_pon(m, "grano", Vector2(5.0, 3.0))
		_pon(m, "bulto", radio * 0.07)
		_pon(m, "rompe", 0.46 if k == 0 else 0.38)
		_pon(m, "opaco", 0.0)
		# el dibujo sube en espiral: la malla ya viene retorcida
		var t := _pieza(_rejilla(48, 22, func(u: float, v: float) -> Vector3:
			var a := u * TAU + v * 2.6
			var r := radio * f * (0.62 + 0.50 * v * v + 0.16 * (1.0 - v) * (1.0 - v))
			return Vector3(cos(a) * r, v * alto * (1.25 if k == 0 else 1.0), sin(a) * r)), m)
		t.set_meta("giro", 9.0 if k == 0 else 13.0)
		n.add_child(t)
	var g := gotas(col, radio * 0.017, 170, 0.7, Vector2(0.5, 1.4) * radio, -3.0)
	g.emission_shape = CPUParticles3D.EMISSION_SHAPE_RING
	g.emission_ring_axis = Vector3.UP
	g.emission_ring_radius = radio * 1.1
	g.emission_ring_inner_radius = radio * 0.7
	g.emission_ring_height = alto
	g.position.y = alto * 0.5
	g.tangential_accel_min = 6.0 * radio
	g.tangential_accel_max = 12.0 * radio
	n.add_child(g)
	return n


static func remolino_pon(n: Node3D, opaco: float, delta: float) -> void:
	for t in n.get_children():
		if t is MeshInstance3D:
			t.rotation.y += delta * float(t.get_meta("giro", 9.0))
			_pon(t.material_override, "opaco", opaco)


## OLA: crece del suelo, avanza de 'desde' a 'hasta' y rompe encima. El perfil se enrosca hacia delante.
static func ola(padre: Node, desde: Vector3, hasta: Vector3, col: Color, escala: float) -> void:
	desde.y = 0.0
	hasta.y = 0.0
	var raiz := Node3D.new()
	padre.add_child(raiz)
	raiz.look_at_from_position(desde, hasta, Vector3.UP)        # -Z = hacia el rival
	var perfil := Curve3D.new()
	for q in [Vector2(1.5, 0.0), Vector2(0.8, 0.22), Vector2(0.32, 0.62), Vector2(0.02, 1.0), Vector2(-0.34, 1.16), Vector2(-0.66, 1.02), Vector2(-0.74, 0.76), Vector2(-0.60, 0.60)]:
		perfil.add_point(Vector3(0, q.y, q.x))
	for i in range(1, perfil.point_count - 1):                 # suavizada
		var tg := (perfil.get_point_position(i + 1) - perfil.get_point_position(i - 1)) * 0.17
		perfil.set_point_in(i, -tg)
		perfil.set_point_out(i, tg)
	var lar := perfil.get_baked_length()
	var ancho := 1.7
	var m := _mat(SUPERFICIE, col)
	_pon(m, "modo", 2)
	_pon(m, "espuma", 0.26)
	_pon(m, "cuerpo", 0.72)
	_pon(m, "corre", 2.6)
	_pon(m, "grano", Vector2(4.0, 3.0))
	_pon(m, "bulto", 0.07)
	var w := _pieza(_rejilla(44, 30, func(u: float, v: float) -> Vector3:
		var p := perfil.sample_baked(v * lar)
		var x := (u - 0.5) * 2.0
		var alto := pow(maxf(1.0 - x * x, 0.0), 0.6) * (0.92 + 0.10 * sin(u * 17.0))
		return Vector3(x * ancho, p.y * alto, p.z * (0.55 + 0.45 * alto) + x * x * 0.7)), m)
	raiz.add_child(w)
	w.scale = Vector3(0.6, 0.05, 0.7) * escala
	var g := gotas(col, 0.013 * escala, 220, 0.7, Vector2(0.6, 2.4) * escala, -7.0 * escala)
	g.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	g.emission_box_extents = Vector3(1.2, 0.12, 0.2) * escala
	g.position = Vector3(0, 1.0, -0.4) * escala
	raiz.add_child(g)
	var b := bruma(col, 0.30 * escala, 40, 0.6, 1.0 * escala)
	b.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	b.emission_box_extents = Vector3(1.2, 0.1, 0.2) * escala
	b.position = g.position
	raiz.add_child(b)
	var tw := raiz.create_tween()
	tw.tween_property(w, "scale", Vector3.ONE * escala, 0.24).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.parallel().tween_property(raiz, "global_position", desde.lerp(hasta, 0.75), 0.34).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
	tw.tween_callback(func():
		g.emitting = false
		b.emitting = false
		salpicon(padre, hasta + Vector3.UP * 0.35 * escala, col, escala * 1.35))
	tw.tween_property(w, "scale", Vector3(1.15, 0.12, 1.5) * escala, 0.42).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.parallel().tween_property(raiz, "global_position", desde.lerp(hasta, 1.35), 0.42)
	tw.parallel().tween_method(func(x: float): _pon(m, "rompe", x), 0.0, 1.05, 0.42)
	tw.tween_interval(0.5)
	tw.tween_callback(raiz.queue_free)


## TAJO: el abanico de agua que deja la cola al azotar
static func tajo(padre: Node, pos: Vector3, col: Color, escala: float, giro := Vector3.ZERO) -> void:
	var m := _mat(SUPERFICIE, col)
	_pon(m, "modo", 4)
	_pon(m, "espuma", 0.45)
	_pon(m, "corre", -1.5)
	_pon(m, "grano", Vector2(2.0, 2.5))
	_pon(m, "bulto", 0.05 * escala)
	var n := _pieza(_rejilla(40, 8, func(u: float, v: float) -> Vector3:
		var a := lerpf(-2.0, 1.1, u)
		var gr := sin(u * PI) * 0.42
		var r := 1.0 - gr * (1.0 - v)
		return Vector3(cos(a) * r, sin(a) * r, 0.10 * sin(v * PI))), m)
	padre.add_child(n)
	n.global_position = pos
	n.rotation = giro
	n.scale = Vector3.ONE * escala * 0.55
	var tw := n.create_tween().set_parallel()
	tw.tween_property(n, "scale", Vector3.ONE * escala * 1.15, 0.38).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
	tw.tween_property(n, "rotation:z", giro.z + 0.8, 0.38).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
	tw.tween_method(func(x: float): _pon(m, "rompe", x), 0.0, 1.05, 0.40).set_delay(0.10)
	tw.chain().tween_callback(n.queue_free)


static func goteo(col: Color, caja: Vector3) -> CPUParticles3D:
	var g := gotas(col, 0.013, 9, 0.8, Vector2(0.0, 0.12), -5.0)
	g.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	g.emission_box_extents = caja
	return g
