extends SceneTree
## RETRATOS (y pruebas) CON EL MOTOR DEL JUEGO: saca un PNG con fondo transparente de una criatura con sus efectos de verdad
## (la crin de fuego del Phantire no existe en Blender: la pinta un shader del juego).
## Uso: godot --path . --script res://herramientas/retrato_juego.gd -- <glb> <animacion> <segundo> <salida.png> [x,y,z de la camara] [tamano] [altura del foco]
var _f := 0
var _a: PackedStringArray
var _l
var _vp: SubViewport

func _initialize() -> void:
	_a = OS.get_cmdline_user_args()
	_vp = SubViewport.new()
	_vp.size = Vector2i(1000, 1000)
	_vp.transparent_bg = true
	_vp.own_world_3d = true
	_vp.msaa_3d = Viewport.MSAA_4X
	_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(_vp)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0, 0, 0, 0)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#b9b4c8")
	env.ambient_light_energy = 0.75
	var we := WorldEnvironment.new()
	we.environment = env
	_vp.add_child(we)
	for d in [[-42, -35, 1.25, "#fff2e0"], [-20, 130, 0.5, "#ffb890"]]:
		var s := DirectionalLight3D.new()
		s.rotation_degrees = Vector3(d[0], d[1], 0)
		s.light_energy = d[2]
		s.light_color = Color(d[3])
		s.shadow_enabled = d[2] > 1.0
		_vp.add_child(s)

func _process(_d: float) -> bool:
	_f += 1
	if _f == 2:
		_l = load("res://scripts/luchador.gd").new()
		_vp.add_child(_l)
		_l.gain_db = -80.0
		_l.cargar(ProjectSettings.globalize_path("res://" + _a[0]))
		_l.cuerpo.scale = Vector3.ONE
		var p := (_a[4] if _a.size() > 4 else "1,0.2,1").split_floats(",")
		var c := Camera3D.new()
		c.projection = Camera3D.PROJECTION_ORTHOGONAL
		c.size = float(_a[5]) if _a.size() > 5 else 1.4
		_vp.add_child(c)
		var foco := Vector3(0, float(_a[6]) if _a.size() > 6 else 0.36, 0)
		c.look_at_from_position(foco + Vector3(p[0], p[1], p[2]).normalized() * 6.0, foco)
		c.current = true
		_l.reproducir(_a[1], 1.0, 0.0)
		_l.ap.seek(float(_a[2]), true)
		_l.ap.speed_scale = 0.0
		for q in _l.find_children("*", "CPUParticles3D", true, false):     # sin brasas sueltas: el recorte, justo
			q.visible = false
		if _l.rayos:                                   # ni rayos
			_l.rayos.set_process(false)
	if _f == 14:
		_vp.get_texture().get_image().save_png(_a[3])
		return true
	return false
