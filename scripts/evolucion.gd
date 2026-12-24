extends Node3D
## EVOLUCION: tras ganar un combate, tu criatura (Engine meta "luchador": Lightdrog o Skylance) pasea
## tranquila por un prado al atardecer y, de repente, evoluciona a su siguiente forma
## (Lightdrog: chispas -> rayos; Skylance: burbujas que suben; luego cuerpo blanco brillante -> destello).
## Al terminar se guarda la nueva forma en user://progreso.json ("fase" o "fase_sky") y se vuelve al bestiario.
## Pruebas: --luchador=skylance  --captura=t1,t2 (capturas/evo_XX.png)

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const Luchador := preload("res://scripts/luchador.gd")
const DatosCombate := preload("res://scripts/datos_combate.gd")
var luchador := "lightdrog"
var datos: Dictionary
var fase_ini := 1            # 1: Pup -> Colt ; 2: Colt -> Max
var _burbujas: CPUParticles3D   # el Skylance (agua) se carga con burbujas en lugar de rayos
const PROGRESO := "user://progreso.json"
const VEL_PASO := 0.55          # m/s andando (con la animacion de walk)

var base_dir := ""
var bicho                        # Luchador actual (Pup y luego Colt)
var cam: Camera3D
var _t := 0.0
var _fase := "paseo"             # paseo -> para -> carga -> destello -> colt -> fin
var _brillo_mats: Array = []
var _overlay_sh: Shader
var _luz: OmniLight3D
var _rng := RandomNumberGenerator.new()
var _musica: AudioStreamPlayer
var fundido: ColorRect
var blanco: ColorRect
var titulo: Label
var subtitulo: Label
var aviso: Label
var _capturas: Array = []
var _sonado := {}
var _color: Dictionary = {}     # el color propio de tu criatura (elegido en el bestiario)


func _ready() -> void:
	_rng.randomize()
	base_dir = ProjectSettings.globalize_path("res://") if OS.has_feature("editor") \
		else OS.get_executable_path().get_base_dir() + "/"
	luchador = String(Engine.get_meta("luchador", "lightdrog"))
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
		elif a.begins_with("--luchador="):
			luchador = a.get_slice("=", 1)
	if not DatosCombate.LUCHADORES.has(luchador):
		luchador = "lightdrog"
	datos = DatosCombate.LUCHADORES[luchador]
	var dp = {}
	if FileAccess.file_exists(PROGRESO):
		dp = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
	_color = DatosCombate.color_de(luchador, dp if dp is Dictionary else {})
	fase_ini = clampi(DatosCombate.fase_de(luchador, dp if dp is Dictionary else {}), 1, datos.glb.size() - 1)
	_prado()
	bicho = _cargar(datos.glb[fase_ini - 1])
	bicho.position = Vector3(0, 0, -6.0)
	bicho.reproducir("walk", 1.0)
	_ui()
	_musica_prado()


# --------------------------------------------------------------------- prado ----
func _prado() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color("#3b5a9a")
	sm.sky_horizon_color = Color("#f6b27a")
	sm.ground_horizon_color = Color("#c9a070")
	sm.ground_bottom_color = Color("#2d4a2a")
	sm.sun_angle_max = 20.0
	sky.sky_material = sm
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.9
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	env.glow_intensity = 0.5
	env.fog_enabled = true
	env.fog_light_color = Color("#f2c59a")
	env.fog_density = 0.012
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sol := DirectionalLight3D.new()
	sol.rotation_degrees = Vector3(-24, 65, 0)             # luz de atardecer desde el lado de la camara
	sol.light_color = Color("#ffd2a0")
	sol.light_energy = 1.3
	sol.shadow_enabled = true
	add_child(sol)

	# suelo de hierba
	var suelo := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(120, 120)
	pm.subdivide_width = 60
	pm.subdivide_depth = 60
	suelo.mesh = pm
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
float h(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float ruido(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y);
}
void fragment() {
	vec3 w = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float n = ruido(w.xz * 0.35) * 0.6 + ruido(w.xz * 2.5) * 0.3 + ruido(w.xz * 18.0) * 0.1;
	float camino = 1.0 - smoothstep(0.6, 1.4, abs(w.x + 0.15 * sin(w.z * 0.3)));
	vec3 hierba = mix(vec3(0.20, 0.42, 0.14), vec3(0.42, 0.62, 0.22), n);
	vec3 tierra = mix(vec3(0.45, 0.36, 0.24), vec3(0.58, 0.48, 0.32), n);
	ALBEDO = mix(hierba, tierra, camino * 0.85);
	ROUGHNESS = 0.95;
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = sh
	suelo.material_override = mat
	add_child(suelo)

	# matas de hierba, flores, piedras y arboles (todo procedural)
	var tronco_m := StandardMaterial3D.new(); tronco_m.albedo_color = Color("#5a3d27")
	var copa_m := StandardMaterial3D.new(); copa_m.albedo_color = Color("#3f6e2c")
	var copa2_m := StandardMaterial3D.new(); copa2_m.albedo_color = Color("#6f8f35")
	var piedra_m := StandardMaterial3D.new(); piedra_m.albedo_color = Color("#8a857c")
	for k in 46:
		var x := _rng.randf_range(4.0, 28.0) * (1 if _rng.randf() < 0.5 else -1)
		var z := _rng.randf_range(-30.0, 40.0)
		var arbol := Node3D.new()
		arbol.position = Vector3(x, 0, z)
		var s := _rng.randf_range(0.8, 1.6)
		var tr := MeshInstance3D.new(); var cy := CylinderMesh.new()
		cy.top_radius = 0.12 * s; cy.bottom_radius = 0.18 * s; cy.height = 2.0 * s
		tr.mesh = cy; tr.material_override = tronco_m; tr.position.y = cy.height / 2
		arbol.add_child(tr)
		for j in 3:
			var cp := MeshInstance3D.new(); var sp := SphereMesh.new()
			sp.radius = _rng.randf_range(0.8, 1.2) * s; sp.height = sp.radius * 1.7
			cp.mesh = sp; cp.material_override = copa_m if j % 2 == 0 else copa2_m
			cp.position = Vector3(_rng.randf_range(-0.4, 0.4) * s, (2.0 + 0.5 * j) * s, _rng.randf_range(-0.4, 0.4) * s)
			arbol.add_child(cp)
		add_child(arbol)
	for k in 40:
		var pd := MeshInstance3D.new(); var sp := SphereMesh.new()
		sp.radius = _rng.randf_range(0.15, 0.5); sp.height = sp.radius
		pd.mesh = sp; pd.material_override = piedra_m
		var lado := 1 if _rng.randf() < 0.5 else -1
		pd.position = Vector3(_rng.randf_range(1.6, 10.0) * lado, 0.02, _rng.randf_range(-20, 30))
		add_child(pd)
	# hierba y flores (MultiMesh de laminas cruzadas)
	var hm := MultiMesh.new()
	hm.transform_format = MultiMesh.TRANSFORM_3D
	hm.use_colors = true
	# brizna: tres hojas finas y puntiagudas cruzadas
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for k in 3:
		var a := TAU * k / 3.0
		var d := Vector3(cos(a), 0, sin(a)) * 0.025
		var inc := Vector3(-sin(a), 0, cos(a)) * 0.06
		st.add_vertex(-d); st.add_vertex(d); st.add_vertex(Vector3(0, 0.32, 0) + inc)
	hm.mesh = st.commit()
	hm.instance_count = 14000
	for i in hm.instance_count:
		var px := _rng.randf_range(-18, 18)
		if absf(px) < 1.3:
			px += 2.6 * signf(px + 0.001)
		var t3 := Transform3D(Basis(Vector3.UP, _rng.randf() * TAU).scaled(Vector3.ONE * _rng.randf_range(0.5, 1.1)),
			Vector3(px, 0, _rng.randf_range(-25, 35)))
		hm.set_instance_transform(i, t3)
		var flor := _rng.randf() < 0.06
		hm.set_instance_color(i, Color("#f3e27a") if flor and _rng.randf() < 0.5 else (Color("#e98bb0") if flor else
			Color(0.25 + _rng.randf() * 0.15, 0.48 + _rng.randf() * 0.2, 0.16)))
	var hmi := MultiMeshInstance3D.new()
	hmi.multimesh = hm
	var hmat := StandardMaterial3D.new()
	hmat.vertex_color_use_as_albedo = true
	hmat.cull_mode = BaseMaterial3D.CULL_DISABLED
	hmi.material_override = hmat
	add_child(hmi)
	# luciernagas
	var p := CPUParticles3D.new()
	p.amount = 70
	p.lifetime = 6.0
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(6, 1.2, 10)
	p.position = Vector3(0, 1.2, 0)
	p.direction = Vector3(0, 1, 0)
	p.spread = 180
	p.gravity = Vector3.ZERO
	p.initial_velocity_min = 0.05
	p.initial_velocity_max = 0.2
	var pq := QuadMesh.new(); pq.size = Vector2(0.06, 0.06)
	var pmat := StandardMaterial3D.new()
	pmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	pmat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	pmat.albedo_color = Color(1.0, 0.95, 0.55)
	pmat.emission_enabled = true
	pmat.emission = Color(1.0, 0.9, 0.4)
	pmat.emission_energy_multiplier = 3.0
	pq.material = pmat
	p.mesh = pq
	add_child(p)
	_luciernagas = p
	if not datos.electrico:
		_crear_burbujas()

	cam = Camera3D.new()
	cam.fov = 45
	add_child(cam)
	cam.current = true


var _luciernagas: CPUParticles3D


## Burbujas brillantes que suben alrededor del Skylance mientras se carga (su version de los rayos)
func _crear_burbujas() -> void:
	var b := CPUParticles3D.new()
	b.amount = 90
	b.lifetime = 1.6
	b.emitting = false
	b.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	b.emission_sphere_radius = 0.9
	b.direction = Vector3(0, 1, 0)
	b.spread = 25
	b.gravity = Vector3(0, 0.6, 0)
	b.initial_velocity_min = 0.3
	b.initial_velocity_max = 0.9
	b.scale_amount_min = 0.4
	b.scale_amount_max = 1.3
	var curva := Curve.new()                           # nacen pequenas, crecen y revientan al final
	curva.add_point(Vector2(0, 0.3)); curva.add_point(Vector2(0.8, 1.0)); curva.add_point(Vector2(1, 0))
	b.scale_amount_curve = curva
	var sm := SphereMesh.new(); sm.radius = 0.045; sm.height = 0.09; sm.radial_segments = 10; sm.rings = 5
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.albedo_color = Color(0.55, 0.9, 1.0, 0.75)
	sm.material = mat
	if _es_tierra():                                   # Pharadrax: un remolino de arena dorada
		b.amount = 420
		b.gravity = Vector3.ZERO
		b.spread = 60
		b.initial_velocity_min = 0.5
		b.initial_velocity_max = 1.4
		sm.radius = 0.035; sm.height = 0.07; sm.radial_segments = 6; sm.rings = 3
		mat.blend_mode = BaseMaterial3D.BLEND_MODE_MIX
		mat.albedo_color = Color(1.0, 0.66, 0.2, 0.95)
	if _es_fuego():                                    # Phantire: llamas y brasas que suben arremolinadas
		b.amount = 260
		b.lifetime = 1.1
		b.gravity = Vector3(0, 2.2, 0)
		b.spread = 40
		b.initial_velocity_min = 0.6
		b.initial_velocity_max = 1.8
		sm.radius = 0.05; sm.height = 0.1; sm.radial_segments = 8; sm.rings = 4
		mat.vertex_color_use_as_albedo = true
		mat.albedo_color = Color(1, 1, 1, 0.8)
		var gr := Gradient.new()
		gr.set_color(0, Color(1.0, 0.75, 0.25))
		gr.set_color(1, Color(0.9, 0.12, 0.0, 0.0))
		b.color_ramp = gr
	b.mesh = sm
	add_child(b)
	_burbujas = b


func _es_fuego() -> bool:
	return String(datos.get("tipo", "")) == "Fuego"


func _es_tierra() -> bool:
	return String(datos.get("tipo", "")) == "Tierra"


func _cargar(rel: String):
	var l = Luchador.new()
	add_child(l)
	l.gain_db = -4.0
	l.cargar(base_dir.path_join(rel))
	l.colorear(_color)
	return l


# ------------------------------------------------------------------------ UI ----
func _ui() -> void:
	var capa := CanvasLayer.new()
	add_child(capa)
	blanco = ColorRect.new()
	blanco.set_anchors_preset(Control.PRESET_FULL_RECT)
	blanco.color = Color(1, 1, 1, 0)
	blanco.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(blanco)
	fundido = ColorRect.new()
	fundido.set_anchors_preset(Control.PRESET_FULL_RECT)
	fundido.color = Color(0, 0, 0, 1)
	fundido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(fundido)
	titulo = _label(capa, 0.2, 52, Color("#9ff0ff"))
	subtitulo = _label(capa, 0.2, 52, Color(1, 1, 1, 0.95))
	subtitulo.offset_top = 80
	aviso = _label(capa, 0.86, 64, Color(1, 1, 1, 0.8))


func _label(capa: CanvasLayer, y: float, tam: int, col: Color) -> Label:
	var l := Label.new()
	l.anchor_left = 0.5; l.anchor_right = 0.5; l.anchor_top = y; l.anchor_bottom = y
	l.grow_horizontal = Control.GROW_DIRECTION_BOTH
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	l.add_theme_constant_override("outline_size", 10)
	l.modulate.a = 0.0
	capa.add_child(l)
	return l


func _mostrar(l: Label, texto: String, dur := 0.8) -> void:
	l.text = texto
	create_tween().tween_property(l, "modulate:a", 1.0, dur)


func _musica_prado() -> void:
	var p := base_dir.path_join("musica/prado.wav")
	if not FileAccess.file_exists(p):
		return
	var st := AudioStreamWAV.load_from_file(p)
	st.loop_mode = AudioStreamWAV.LOOP_FORWARD
	st.loop_end = int(st.get_length() * st.mix_rate)
	_musica = AudioStreamPlayer.new()
	_musica.stream = st
	_musica.volume_db = -6.0
	add_child(_musica)
	_musica.play()


# ------------------------------------------------------------ brillo blanco ----
func _poner_brillo(l) -> void:
	_brillo_mats.clear()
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
	for mi in l.model.find_children("*", "MeshInstance3D", true, false):
		if "fuego" in String(mi.name).to_lower():         # la crin de llamas ya brilla sola
			continue
		var m := ShaderMaterial.new()
		m.shader = _overlay_sh
		(mi as MeshInstance3D).material_overlay = m
		_brillo_mats.append(m)


func _brillo(k: float) -> void:
	for m in _brillo_mats:
		m.set_shader_parameter("k", k)


# --------------------------------------------------------------------- bucle ----
func _sfx_una_vez(clave: String, nombre: String, db := 0.0) -> void:
	if not _sonado.has(clave):
		_sonado[clave] = true
		bicho._sfx(nombre, db)


func _process(delta: float) -> void:
	_t += delta
	fundido.color.a = maxf(0.0, fundido.color.a - delta * 0.8) if _fase != "fin" else minf(1.0, fundido.color.a + delta * 0.8)
	var pos: Vector3 = bicho.position
	match _fase:
		"paseo":
			bicho.position.z += VEL_PASO * delta
			if _t > 7.5:
				_fase = "para"
				bicho.reproducir("idle", 1.0, 0.4)
				_mostrar(subtitulo, "...")
		"para":
			if _t > 9.0:
				_fase = "carga"
				_poner_brillo(bicho)
				_mostrar(titulo, "¿Qué le está pasando a %s?" % datos.nombre[0])
				if _burbujas:
					_burbujas.emitting = true
				subtitulo.modulate.a = 0.0
		"carga":
			var k := clampf((_t - 9.0) / 5.0, 0.0, 1.0)          # 5 s de carga
			_brillo(k * k)
			if datos.electrico:
				bicho.rayos._dibujar_rayos(delta, 0.3 + 0.7 * k)
				if k > 0.5 and _rng.randf() < k * 0.3:
					bicho.rayos._rayos.append(bicho.rayos._nuevo_rayo(1.0, true))
			elif _burbujas:
				_burbujas.speed_scale = 0.6 + 1.6 * k             # cada vez mas deprisa
				_burbujas.emission_sphere_radius = 0.9 * bicho.escala * (1.2 - 0.5 * k)   # se arremolinan
			bicho.cuerpo.scale = Vector3.ONE * bicho.escala * (1.0 + 0.18 * k * k + 0.03 * k * sin(_t * 30.0))
			bicho.cuerpo.position.y = 0.25 * k * k                    # se eleva un poco
			if datos.electrico:
				_sfx_una_vez("c1", "carga_idle", 0.0)
				if k > 0.4: _sfx_una_vez("c2", "carga_electrica", 2.0)
				if k > 0.75: _sfx_una_vez("c3", "cortocircuito_4", 2.0)
			elif _es_tierra():
				_sfx_una_vez("c1", "arena_rasca", 0.0)
				if k > 0.3: _sfx_una_vez("c2", "aspira", 2.0)
				if k > 0.7: _sfx_una_vez("c3", "tormenta", 2.0)
			elif _es_fuego():
				_sfx_una_vez("c1", "brasas", 2.0)
				if k > 0.3: _sfx_una_vez("c2", "aspira", 2.0)
				if k > 0.7: _sfx_una_vez("c3", "llamarada", 2.0)
			else:
				_sfx_una_vez("c1", "burbujas", 0.0)
				if k > 0.4: _sfx_una_vez("c2", "burbujas_carga", 2.0)
				if k > 0.75: _sfx_una_vez("c3", "burbujas_carga", 4.0)
			if _musica:
				_musica.volume_db = lerpf(-6.0, -30.0, k)
			if k >= 1.0:
				_fase = "destello"
				_t_destello = _t
				blanco.color.a = 1.0
				titulo.modulate.a = 0.0
				bicho._sfx("trueno" if datos.electrico else ("golpe_arena" if _es_tierra() else ("erupcion" if _es_fuego() else "ola")), 6.0)
				if _burbujas:
					_burbujas.emitting = false
				var p0: Vector3 = bicho.position
				bicho.queue_free()
				bicho = _cargar(datos.glb[fase_ini])
				bicho.position = p0
				_poner_brillo(bicho)
				_brillo(1.0)
				bicho.cuerpo.position.y = 0.25
		"destello":
			var k2 := clampf((_t - _t_destello) / 1.6, 0.0, 1.0)
			blanco.color.a = 1.0 - k2
			_brillo(1.0 - k2)
			bicho.cuerpo.position.y = 0.25 * (1.0 - k2)
			if k2 >= 1.0:
				_fase = "colt"
				_t_colt = _t
				bicho.reproducir("idle_action", 1.0, 0.2)
				_mostrar(titulo, "¡%s HA EVOLUCIONADO!" % datos.nombre[0].to_upper())
				_mostrar(subtitulo, ("%s  " + Ic.SIGUIENTE + "  %s") % [String(datos.forma[fase_ini - 1]).get_slice(" ", 1), String(datos.forma[fase_ini]).get_slice(" ", 1)], 1.4)
				_guardar_evolucion()
				if _musica:
					create_tween().tween_property(_musica, "volume_db", -8.0, 2.0)
		"colt":
			if _t - _t_colt > 5.2 and aviso.modulate.a == 0.0:
				bicho.reproducir("idle", 1.0, 0.3)
				_mostrar(aviso, Ic.PLAY)                     # pulsa cualquier tecla para continuar
	# camara: de lado, acompanandole; al evolucionar se acerca y gira un poco
	var cam_evo: Dictionary = datos.get("camara_evo", {})
	var foco: Vector3 = bicho.position + Vector3(0, float(cam_evo.get("alto", 0.45)), 0)
	var acerca := 0.0
	if _fase in ["carga", "destello", "colt"]:
		acerca = clampf((_t - 9.0) / 4.0, 0.0, 1.0)
	var off := Vector3(3.4, 1.3, -0.6).lerp(Vector3(2.4, 0.9, -1.4), acerca)
	off *= maxf(1.0, bicho.escala / 1.3) * float(cam_evo.get("lejos", 1.0))   # criaturas grandes: camara mas lejos
	foco.y *= maxf(1.0, bicho.escala / 1.3)
	cam.position = cam.position.lerp(foco + off, minf(1.0, delta * 3.0)) if _t > 0.1 else foco + off
	var temb := 0.0
	if _fase == "carga":
		temb = 0.02 * clampf((_t - 11.0) / 3.0, 0.0, 1.0)
	cam.look_at(foco + Vector3(_rng.randf_range(-temb, temb), _rng.randf_range(-temb, temb), 0.6))
	_luciernagas.position = Vector3(bicho.position.x, 1.2, bicho.position.z)
	if _burbujas:
		_burbujas.position = bicho.position + Vector3(0, 0.45 * bicho.escala, 0)
	if not _capturas.is_empty() and _t >= _capturas[0]:
		var dir := base_dir.path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("evo_%05.1f.png" % _capturas[0]))
		_capturas.pop_front()


var _t_destello := 0.0
var _t_colt := 0.0


func _guardar_evolucion() -> void:
	var d := {}
	if FileAccess.file_exists(PROGRESO):
		var x = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if x is Dictionary:
			d = x
	if luchador == "lightdrog":
		d["evolucionado"] = true
	d[datos.clave_fase] = fase_ini + 1
	var f := FileAccess.open(PROGRESO, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(d))


func _unhandled_input(event: InputEvent) -> void:
	if _fase == "colt" and aviso.modulate.a > 0.5 and (event is InputEventKey or event is InputEventMouseButton) and event.is_pressed():
		_fase = "fin"
		get_tree().create_timer(1.3).timeout.connect(func(): get_tree().change_scene_to_file("res://bestiario.tscn"))
