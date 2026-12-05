extends Node3D
## Chispa recogible (moneda) en 3D: cristal de energia dorado facetado (bipiramide de 8 caras),
## nucleo blanco que late, brillo de borde y halo. Sale disparada, rebota y se queda flotando
## y girando sobre la arena hasta que el jugador la recoge con un clic.

const GRAVEDAD := 7.5
const ALTURA_FLOTA := 0.32
const RADIO_ARENA := 3.7

var valor := 1
var vel := Vector3.ZERO
var en_suelo := false
var recogida := false
var resaltada := false
var _t := 0.0
var _fase := 0.0
var _cristal: MeshInstance3D
var _halo: MeshInstance3D
var _mat: ShaderMaterial
var _rebotes := 0
var _resalte := 0.0

static var _malla: ArrayMesh
static var _sh_cristal: Shader
static var _sh_halo: Shader


static func _crear_malla() -> ArrayMesh:
	# bipiramide de 8 lados: punta arriba, punta abajo (mas corta) y un anillo con aristas
	var n := 8
	var arriba := Vector3(0, 0.62, 0)
	var abajo := Vector3(0, -0.42, 0)
	var anillo: Array = []
	for i in n:
		var a := TAU * i / n
		var r := 0.26 if i % 2 == 0 else 0.2           # aristas alternas: facetas irregulares
		anillo.append(Vector3(cos(a) * r, 0.05 * (1 if i % 2 == 0 else -1), sin(a) * r))
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in n:
		var a: Vector3 = anillo[i]
		var b: Vector3 = anillo[(i + 1) % n]
		for tri in [[arriba, b, a], [abajo, a, b]]:
			var nn: Vector3 = (tri[1] - tri[0]).cross(tri[2] - tri[0]).normalized()
			for v in tri:
				st.set_normal(nn)                         # caras planas: se ven las facetas
				st.set_uv(Vector2(float(i) / n, v.y))
				st.add_vertex(v)
	return st.commit()


func _ready() -> void:
	if _malla == null:
		_malla = _crear_malla()
		_sh_cristal = Shader.new()
		_sh_cristal.code = """
shader_type spatial;
render_mode cull_back, specular_schlick_ggx;
uniform float brillo = 1.0;
uniform float resalte = 0.0;
void fragment() {
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.0);
	float pulso = 0.6 + 0.4 * sin(TIME * 6.0 + UV.x * 6.2832);
	vec3 oro = vec3(1.0, 0.74, 0.18);
	vec3 claro = vec3(1.0, 0.95, 0.7);
	ALBEDO = mix(oro, claro, rim * 0.6);
	METALLIC = 0.3;
	ROUGHNESS = 0.15;
	EMISSION = (oro * (0.9 + 0.6 * pulso) + claro * rim * 2.2) * brillo + vec3(1.0) * resalte * 0.8;
}
"""
		_sh_halo = Shader.new()
		_sh_halo.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled;
uniform float fuerza = 0.55;
void vertex() {
	// siempre mirando a la camara
	float s = length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0] * s, INV_VIEW_MATRIX[1] * s, INV_VIEW_MATRIX[2] * s, MODEL_MATRIX[3]);
}
void fragment() {
	float d = length(UV - 0.5) * 2.0;
	float g = pow(max(0.0, 1.0 - d), 2.4);
	float rayos = pow(abs(sin(atan(UV.y - 0.5, UV.x - 0.5) * 4.0 + TIME * 1.5)), 12.0) * max(0.0, 1.0 - d) * 0.6;
	ALBEDO = vec3(1.0, 0.8, 0.3) * (g + rayos) * fuerza;
}
"""
	_cristal = MeshInstance3D.new()
	_cristal.mesh = _malla
	_mat = ShaderMaterial.new()
	_mat.shader = _sh_cristal
	_cristal.material_override = _mat
	_cristal.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_cristal)
	_halo = MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(2.6, 2.6)
	_halo.mesh = q
	var hm := ShaderMaterial.new()
	hm.shader = _sh_halo
	_halo.material_override = hm
	_halo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_halo)
	var s := 0.16 + 0.05 * clampf(valor - 1, 0, 3)    # las que valen mas son mas grandes
	scale = Vector3.ONE * s
	_fase = randf() * TAU
	rotation.y = randf() * TAU


func _process(delta: float) -> void:
	if recogida:
		return
	_t += delta
	if not en_suelo:
		vel.y -= GRAVEDAD * delta
		position += vel * delta
		# que no se salgan de la arena
		var xz := Vector2(position.x, position.z)
		if xz.length() > RADIO_ARENA:
			xz = xz.normalized() * RADIO_ARENA
			position.x = xz.x
			position.z = xz.y
			vel.x *= -0.4
			vel.z *= -0.4
		if position.y <= ALTURA_FLOTA * 0.6 and vel.y < 0.0:
			position.y = ALTURA_FLOTA * 0.6
			_rebotes += 1
			vel.y = -vel.y * 0.45
			vel.x *= 0.6
			vel.z *= 0.6
			if _rebotes >= 3 or vel.y < 0.6:
				en_suelo = true
		rotate_object_local(Vector3(1, 0, 0.3).normalized(), delta * 8.0)
	else:
		# flota y gira; se endereza poco a poco
		rotation.x = lerp_angle(rotation.x, 0.0, delta * 4.0)
		rotation.z = lerp_angle(rotation.z, 0.0, delta * 4.0)
		rotation.y += delta * 1.6
		position.y = lerpf(position.y, ALTURA_FLOTA + 0.06 * sin(_t * 2.6 + _fase), delta * 6.0)
	var objetivo := 1.0 + (0.35 if resaltada else 0.0)
	_resalte = lerpf(_resalte, 1.0 if resaltada else 0.0, minf(1.0, delta * 10.0))
	_mat.set_shader_parameter("resalte", _resalte)
	_halo.scale = _halo.scale.lerp(Vector3.ONE * objetivo, delta * 10.0)


func lanzar(desde: Vector3, fuerza: float) -> void:
	position = desde
	var ang := randf() * TAU
	var h := randf_range(1.0, 2.2) * fuerza
	vel = Vector3(cos(ang) * h, randf_range(2.6, 4.2), sin(ang) * h)


## La recoge: pequeno destello y desaparece. Devuelve el valor.
func recoger() -> int:
	if recogida:
		return 0
	recogida = true
	var tw := create_tween().set_parallel(true)
	tw.tween_property(self, "scale", scale * 1.8, 0.12)
	tw.tween_property(self, "position:y", position.y + 0.3, 0.12)
	tw.chain().tween_property(self, "scale", Vector3.ONE * 0.01, 0.12)
	tw.chain().tween_callback(queue_free)
	return valor
