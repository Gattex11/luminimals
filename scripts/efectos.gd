extends Node3D
## Efectos de particulas de las criaturas recuperadas (lee <criatura>.efectos/efectos.json).
## - startfx: efectos permanentes enganchados a sus anclajes (p. ej. llamas de las pinzas).
## - eventos: efectos que se disparan en un instante de cada animacion.

const FLIPBOOK := """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
uniform sampler2D tex : source_color, filter_linear_mipmap;
uniform vec2 grid = vec2(1.0);
uniform float fps = 10.0;
void fragment() {
	float n = grid.x * grid.y;
	float f = mod(floor(TIME * fps), n);
	vec2 cell = vec2(mod(f, grid.x), floor(f / grid.x));
	vec4 c = texture(tex, (fract(UV) + cell) / grid);
	ALBEDO = c.rgb * COLOR.rgb;
	ALPHA = c.a * COLOR.a;
}
"""

var dir := ""
var data: Dictionary = {}
var skeleton: Skeleton3D
var tex_cache: Dictionary = {}
var mesh_cache: Dictionary = {}
var anchors: Array = []          # [{group, node}]
var followers: Array = []        # [{node, bone, offset}]
var active: Array = []           # [{nodes, until}]
var enabled := true
var _last_anim := ""
var _last_pos := -1.0
var _clock := 0.0
var _flip_shader: Shader


func setup(fx_dir: String, skel: Skeleton3D) -> bool:
	clear()
	dir = fx_dir
	skeleton = skel
	var jf := dir.path_join("efectos.json")
	if skel == null or not FileAccess.file_exists(jf):
		return false
	var d = JSON.parse_string(FileAccess.get_file_as_string(jf))
	if not (d is Dictionary):
		return false
	data = d
	_flip_shader = Shader.new()
	_flip_shader.code = FLIPBOOK
	for dl in data.get("dlinks", []):
		var n := _anchor(dl.bone, dl.rest)
		if n:
			anchors.append({"group": int(dl.group), "node": n})
	for ev in data.get("startfx", []):
		for n in _targets(ev):
			_spawn(ev, n, -1.0)
	return true


func clear() -> void:
	for c in get_children():
		c.queue_free()
	if skeleton and is_instance_valid(skeleton):
		for c in skeleton.get_children():
			if c.has_meta("fx"):
				c.queue_free()
	anchors.clear()
	followers.clear()
	active.clear()
	data = {}


func _process(_delta: float) -> void:
	if skeleton == null or not is_instance_valid(skeleton):
		return
	for f in followers:
		if is_instance_valid(f.node):
			f.node.transform = skeleton.get_bone_global_pose(f.bone) * f.offset


func count_systems() -> int:
	return data.get("systems", {}).size()


func set_enabled(on: bool) -> void:
	enabled = on
	for a in anchors:
		a.node.visible = on
	for c in get_children():
		c.visible = on


# --------------------------------------------------------------- anclajes ----
func _bone_index(name: String) -> int:
	var i := skeleton.find_bone(name)
	if i < 0:
		i = skeleton.find_bone(name.replace(" ", "_"))
	return i


func _xf(r: Dictionary) -> Transform3D:
	var b := Basis(Vector3(r.x[0], r.x[1], r.x[2]), Vector3(r.y[0], r.y[1], r.y[2]), Vector3(r.z[0], r.z[1], r.z[2]))
	return Transform3D(b.orthonormalized(), Vector3(r.o[0], r.o[1], r.o[2]))


func _anchor(bone: String, rest: Dictionary) -> Node3D:
	var bi := _bone_index(bone)
	if bi < 0:
		return null
	# seguimos al hueso a mano cada fotograma (pose animada * desfase en reposo)
	var holder := Node3D.new()
	holder.set_meta("fx", true)
	skeleton.add_child(holder)
	var offset := skeleton.get_bone_global_rest(bi).affine_inverse() * _xf(rest)
	followers.append({"node": holder, "bone": bi, "offset": offset})
	holder.transform = skeleton.get_bone_global_pose(bi) * offset
	if OS.get_cmdline_user_args().has("--debug-fx"):
		print("[fxdbg] ", bone, " rest_origin=", skeleton.get_bone_global_rest(bi).origin,
			" anchor=", _xf(rest).origin, " skel_xform=", skeleton.transform)
	return holder


func _targets(ev: Dictionary) -> Array:
	var out := []
	if ev.get("group") != null:
		for a in anchors:
			if a.group == int(ev.group):
				out.append(a.node)
	elif ev.get("bone") != null and data.get("bones", {}).has(ev.bone):
		var n := _anchor(ev.bone, data.bones[ev.bone])
		if n:
			out.append(n)
	return out


# ------------------------------------------------------------- particulas ----
func _tex(name) -> Texture2D:
	if name == null:
		return null
	if not tex_cache.has(name):
		var img := Image.load_from_file(dir.path_join(name))
		if img:
			img.generate_mipmaps()
		tex_cache[name] = ImageTexture.create_from_image(img) if img else null
	return tex_cache[name]


func _mesh(name) -> Mesh:
	if not mesh_cache.has(name):
		var j = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join(name)))
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for i in j.pos.size():
			st.set_uv(Vector2(j.uv[i][0], j.uv[i][1]))
			st.set_color(Color.WHITE)
			st.add_vertex(Vector3(j.pos[i][0], j.pos[i][1], j.pos[i][2]))
		mesh_cache[name] = st.commit()
	return mesh_cache[name]


func _sample(keys: Array, t: float) -> float:
	if keys.is_empty():
		return 1.0
	if t <= keys[0][0]:
		return keys[0][1]
	for i in range(1, keys.size()):
		if t <= keys[i][0]:
			var a = keys[i - 1]
			var b = keys[i]
			return lerp(float(a[1]), float(b[1]), (t - a[0]) / max(b[0] - a[0], 0.0001))
	return keys[-1][1]


func _emitter(e: Dictionary, tint: Color, scale: float, burst: bool) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	var life: float = max(float(e.life_ms), 50.0) / 1000.0
	p.lifetime = life
	p.amount = clampi(int(e["count"]), 1, 64)
	p.one_shot = burst
	p.explosiveness = 0.0
	p.local_coords = e.mesh != null
	p.direction = Vector3(1, 0, 0)          # eje X del anclaje
	p.spread = 18.0
	p.gravity = Vector3.ZERO
	p.initial_velocity_min = e.speed[0] * scale
	p.initial_velocity_max = e.speed[1] * scale
	var smax: float = max(float(e.size[1]), 0.05)
	var smin: float = float(e.size[0]) if e.size[0] > 0 else smax
	p.scale_amount_min = smin * scale
	p.scale_amount_max = smax * scale
	# curva A = multiplicador de velocidad a lo largo de la vida (frena o acelera)
	if e.alpha.size() > 1:
		var v0: float = float(e.alpha[0][1])
		var v1: float = float(e.alpha[-1][1])
		var vmax: float = e.speed[1] * scale
		if v1 < v0 and v0 > 0.001:
			p.damping_min = vmax * (v0 - v1) / v0 / life
			p.damping_max = p.damping_min
		elif v1 > v0:
			p.linear_accel_min = vmax * (v1 - v0) / life
			p.linear_accel_max = p.linear_accel_min
	p.angular_velocity_min = e.rot_speed * 0.8
	p.angular_velocity_max = e.rot_speed
	if e.rot_start != 0:
		p.angle_min = -180.0
		p.angle_max = 180.0
	# curva de tamano
	if e.scale.size() > 0:
		var cv := Curve.new()
		var mx := 0.01
		for k in e.scale:
			mx = max(mx, float(k[1]))
		cv.max_value = mx
		for k in e.scale:
			cv.add_point(Vector2(clamp(k[0], 0.0, 1.0), k[1]))
		p.scale_amount_curve = cv
	# color * opacidad * tinte
	var g := Gradient.new()
	var times := []
	for k in e.color:
		times.append(clamp(float(k[0]), 0.0, 1.0))
	if times.is_empty():
		times = [0.0, 1.0]
	times.sort()
	var offs := PackedFloat32Array()
	var cols := PackedColorArray()
	for t in times:
		var c := Color.WHITE
		if not e.color.is_empty():
			c = Color(_sample_c(e.color, t, 0), _sample_c(e.color, t, 1), _sample_c(e.color, t, 2), _sample_c(e.color, t, 3))
		c *= tint
		offs.append(t)
		cols.append(c)
	g.offsets = offs
	g.colors = cols
	p.color_ramp = g
	# material / malla
	var frames: int = int(e.atlas[0]) * int(e.atlas[1])
	if e.mesh != null:
		p.mesh = _mesh(e.mesh)
		var sm := ShaderMaterial.new()
		sm.shader = _flip_shader
		sm.set_shader_parameter("tex", _tex(e.texture))
		sm.set_shader_parameter("grid", Vector2(e.atlas[0], e.atlas[1]))
		sm.set_shader_parameter("fps", frames / life)
		p.material_override = sm
		p.scale_amount_min = scale
		p.scale_amount_max = scale
		p.initial_velocity_min = 0.0
		p.initial_velocity_max = 0.0
	else:
		var q := QuadMesh.new()
		q.size = Vector2.ONE
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD  # el flag 0xD8 no es "mezcla normal": con MIX salen cuadros negros
		m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		m.vertex_color_use_as_albedo = true
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		m.no_depth_test = false
		m.albedo_texture = _tex(e.texture)
		if frames > 1:
			m.particles_anim_h_frames = int(e.atlas[0])
			m.particles_anim_v_frames = int(e.atlas[1])
			m.particles_anim_loop = false
			p.anim_speed_min = 1.0
			p.anim_speed_max = 1.0
		q.material = m
		p.mesh = q
	return p


func _sample_c(keys: Array, t: float, ch: int) -> float:
	if t <= keys[0][0]:
		return keys[0][1][ch]
	for i in range(1, keys.size()):
		if t <= keys[i][0]:
			var a = keys[i - 1]
			var b = keys[i]
			return lerp(float(a[1][ch]), float(b[1][ch]), (t - a[0]) / max(b[0] - a[0], 0.0001))
	return keys[-1][1][ch]


func _spawn(ev: Dictionary, target: Node3D, duration: float) -> void:
	var sys = data.get("systems", {}).get(ev.name)
	if sys == null:
		return
	var tint := Color(ev.tint[0], ev.tint[1], ev.tint[2], ev.tint[3])
	if tint.r + tint.g + tint.b < 0.01:
		tint = Color(1, 1, 1, tint.a)
	var scale: float = ev.get("scale", 1.0)
	var nodes := []
	var burst := duration >= 0.0 and duration < 0.01
	for e in sys:
		var p := _emitter(e, tint, scale, burst)
		target.add_child(p)
		p.visible = enabled
		p.emitting = true
		nodes.append(p)
	if duration >= 0.0:
		var life := 0.0
		for e in sys:
			life = max(life, float(e.life_ms) / 1000.0)
		active.append({"nodes": nodes, "stop": _clock + max(duration, 0.05), "free": _clock + max(duration, 0.05) + life + 0.2})


# ---------------------------------------------------------------- eventos ----
func reset() -> void:
	for a in active:
		for n in a.nodes:
			if is_instance_valid(n):
				n.queue_free()
	active.clear()
	_last_pos = -0.001


func tick(delta: float, anim: String, pos: float, length: float, playing: bool) -> void:
	_clock += delta
	for a in active.duplicate():
		if _clock >= a.stop:
			for n in a.nodes:
				if is_instance_valid(n):
					n.emitting = false
		if _clock >= a.free:
			for n in a.nodes:
				if is_instance_valid(n):
					n.queue_free()
			active.erase(a)
	if data.is_empty():
		return
	if anim != _last_anim:
		_last_anim = anim
		_last_pos = pos - 0.001
	var evs: Array = data.get("events", {}).get(anim, [])
	if playing and enabled and not evs.is_empty():
		for ev in evs:
			var t: float = ev.time
			var hit := (t > _last_pos and t <= pos) if pos >= _last_pos else (t > _last_pos or t <= pos)
			if hit:
				for n in _targets(ev):
					_spawn(ev, n, ev.duration)
	_last_pos = pos
