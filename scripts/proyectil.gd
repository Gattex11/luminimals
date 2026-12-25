extends RefCounted
## EFECTOS DE ATAQUE DEL DUELO (combate.gd):
##   crear(estilo, escala)                -> Node3D que vuela del atacante al rival (ataques a distancia)
##   impacto(padre, pos, estilo, escala)  -> estallido donde conecta un ataque (golpes fisicos y proyectiles)
## Estilos: "rayo" (orbe electrico, Lightdrog), "chorro" (chorro de agua, Skylance), "chorro_oscuro" (agua del abismo, morada: Skylance
## Oscuro), "burbujas" (chorro espumoso con pompas, Isopod): los de agua los hace agua.gd; "arena" (Pharadrax),
## "fuego" (Phantire: bola de fuego), "fuego_oscuro" (Phantire Oscuro: morada),
## "golpe" (solo impacto: chispazo blanco de un ataque cuerpo a cuerpo).

const Agua := preload("res://scripts/agua.gd")
const COLORES := {
	"rayo": Color(0.55, 0.95, 1.0),
	"chorro": Color(0.45, 0.8, 1.0),
	"chorro_oscuro": Color(0.55, 0.35, 1.0),
	"burbujas": Color(0.6, 0.9, 1.0),
	"arena": Color(0.95, 0.72, 0.36),
	"fuego": Color(1.0, 0.42, 0.1),
	"fuego_oscuro": Color(0.62, 0.22, 1.0),
	"golpe": Color(1.0, 0.92, 0.6),
}


static func es_agua(estilo: String) -> bool:
	return estilo in ["chorro", "chorro_oscuro", "burbujas"]


static func tinte_agua(estilo: String) -> Color:
	return Agua.ABISMO if estilo == "chorro_oscuro" else Agua.AZUL


static func color(estilo: String) -> Color:
	return COLORES.get(estilo, Color.WHITE)


static func _mat(col: Color, aditivo := true) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = col
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if aditivo:
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.vertex_color_use_as_albedo = true
	return m


static func _esfera(r: float, col: Color, aditivo := true) -> SphereMesh:
	var s := SphereMesh.new()
	s.radius = r
	s.height = r * 2.0
	s.radial_segments = 12
	s.rings = 6
	s.material = _mat(col, aditivo)
	return s


## Estela de particulas en coordenadas del mundo (se queda atras mientras el proyectil avanza)
static func _estela(r: float, col: Color, cantidad: int, vida: float, gravedad: float, aditivo := true) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.local_coords = false
	p.amount = cantidad
	p.lifetime = vida
	p.mesh = _esfera(r, Color.WHITE, aditivo)
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = r * 2.0
	p.direction = Vector3.UP
	p.spread = 180.0
	p.initial_velocity_min = 0.05
	p.initial_velocity_max = 0.4
	p.gravity = Vector3(0, gravedad, 0)
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.2
	var g := Gradient.new()
	g.set_color(0, Color(col, 0.9))
	g.set_color(1, Color(col, 0.0))
	p.color_ramp = g
	var c := Curve.new()
	c.add_point(Vector2(0, 1))
	c.add_point(Vector2(1, 0.2))
	p.scale_amount_curve = c
	return p


static func crear(estilo: String, escala: float) -> Node3D:
	var n := Node3D.new()
	var col := color(estilo)
	var luz := OmniLight3D.new()
	luz.light_color = col
	luz.light_energy = 2.5
	luz.omni_range = 1.6 * escala
	n.add_child(luz)
	match estilo:
		"rayo":
			var nucleo := MeshInstance3D.new()
			nucleo.mesh = _esfera(0.09 * escala, Color(1, 1, 0.85))
			n.add_child(nucleo)
			var halo := MeshInstance3D.new()
			halo.mesh = _esfera(0.2 * escala, Color(col, 0.45))
			n.add_child(halo)
			var chispas := _estela(0.022 * escala, col, 60, 0.35, 0.0)
			chispas.initial_velocity_max = 1.2 * escala
			n.add_child(chispas)
			n.set_meta("gira", halo)
		"chorro", "chorro_oscuro", "burbujas":
			var iso := estilo == "burbujas"
			var m := Agua.manguera(tinte_agua(estilo), (0.10 if iso else 0.13) * escala, 0.62 if iso else 0.36)
			n.add_child(m)
			n.set_meta("manguera", m)
			luz.light_energy = 0.8
			if iso:                                # las pompas van y vienen alrededor del chorro
				var ps := []
				for i in 11:
					var b := Agua.burbuja(randf_range(0.035, 0.10) * escala)
					n.add_child(b)
					ps.append([b, randf() * TAU, randf_range(0.14, 0.30) * escala, randf_range(-0.1, 0.9) * escala])
				n.set_meta("pompas", ps)
		"arena":                                   # remolino de arena: nube opaca con granos dorados
			var nube := _estela(0.1 * escala, Color(0.86, 0.66, 0.38), 90, 0.55, 0.3 * escala, false)
			nube.emission_sphere_radius = 0.2 * escala
			nube.initial_velocity_max = 1.0 * escala
			n.add_child(nube)
			var granos := _estela(0.022 * escala, Color(1.0, 0.85, 0.5), 80, 0.45, -1.5 * escala)
			granos.emission_sphere_radius = 0.26 * escala
			granos.initial_velocity_max = 1.6 * escala
			n.add_child(granos)
		"fuego", "fuego_oscuro":                                   # bola de lava con las llamas hacia atras y brasas que caen
			var bola := MeshInstance3D.new()
			bola.mesh = _esfera(0.13 * escala, Color(1.0, 0.85, 0.45) if estilo == "fuego" else Color(1.0, 0.75, 1.0))
			n.add_child(bola)
			var halo := MeshInstance3D.new()
			halo.mesh = _esfera(0.24 * escala, Color(col, 0.5))
			n.add_child(halo)
			var llamas := _estela(0.12 * escala, Color(1.0, 0.36, 0.06) if estilo == "fuego" else Color(0.45, 0.10, 1.0), 80, 0.42, 1.4 * escala)
			llamas.initial_velocity_max = 0.7 * escala
			n.add_child(llamas)
			var humo := _estela(0.1 * escala, Color(0.16, 0.09, 0.08), 26, 0.8, 1.2 * escala, false)
			humo.color_ramp.set_color(0, Color(0.16, 0.09, 0.08, 0.45))
			n.add_child(humo)
			var brasas := _estela(0.02 * escala, Color(1.0, 0.8, 0.35) if estilo == "fuego" else Color(1.0, 0.5, 0.95), 50, 0.6, -2.5 * escala)
			brasas.initial_velocity_max = 1.4 * escala
			n.add_child(brasas)
			luz.light_energy = 4.0
			luz.omni_range = 2.4 * escala
			n.set_meta("gira", halo)
	return n


## Cada fotograma mientras vuela (girar el halo, hacer bailar las burbujas)
static func animar(n: Node3D, delta: float) -> void:
	if n.has_meta("manguera"):                     # el chorro llega desde la boca (donde nacio) hasta la punta
		if not n.has_meta("boca"):
			n.set_meta("boca", n.global_position)
		var largo: float = n.global_position.distance_to(n.get_meta("boca"))
		Agua.manguera_largo(n.get_meta("manguera"), largo)
		var t := Time.get_ticks_msec() * 0.001
		for q in n.get_meta("pompas", []):
			q[0].position = Vector3(cos(t * 9.0 + q[1]), sin(t * 9.0 + q[1]), 0) * q[2] + Vector3(0, 0, minf(q[3], largo))
	if n.has_meta("gira"):
		var g: Node3D = n.get_meta("gira")
		if g == n:
			for c in n.get_children():
				if c is MeshInstance3D:
					c.position += Vector3(sin(Time.get_ticks_msec() * 0.01 + c.get_index()), cos(Time.get_ticks_msec() * 0.013 + c.get_index()), 0) * 0.002
		else:
			g.rotate_y(delta * 9.0)
			g.scale = Vector3.ONE * (0.85 + 0.25 * sin(Time.get_ticks_msec() * 0.03))


## Suelta el proyectil: las estelas dejan de salir y se borra cuando se apagan
static func soltar(n: Node3D) -> void:
	if n.has_meta("manguera"):                     # se corta en la boca y lo que queda de chorro termina de llegar
		var m: Node3D = n.get_meta("manguera")
		var largo: float = m.get_node("Tubo0").scale.z
		var tw := n.create_tween()
		tw.tween_interval(0.10)
		tw.tween_method(func(x: float): Agua.manguera_largo(m, x), largo, 0.01, 0.26).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		tw.tween_callback(func():
			for c in m.get_children():
				if c is CPUParticles3D:
					c.emitting = false
				else:
					c.hide())
		for q in n.get_meta("pompas", []):
			q[0].hide()
		tw.tween_interval(0.8)
		tw.tween_callback(n.queue_free)
		return
	for c in n.get_children():
		if c is CPUParticles3D:
			c.emitting = false
		elif c is MeshInstance3D or c is OmniLight3D:
			c.visible = false
	n.get_tree().create_timer(0.8).timeout.connect(n.queue_free)


static func impacto(padre: Node, pos: Vector3, estilo: String, escala: float) -> void:
	var col := color(estilo)
	if es_agua(estilo):
		Agua.salpicon(padre, pos, tinte_agua(estilo), escala, 12 if estilo == "burbujas" else 0)
		return
	var agua := estilo in ["arena"]        # salpica y cae (no son chispas de luz)
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.explosiveness = 0.95
	p.amount = 70 if agua else 50
	p.lifetime = 0.7 if agua else 0.4
	p.mesh = _esfera((0.035 if agua else 0.025) * escala, Color.WHITE, not agua)
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.1 * escala
	p.direction = Vector3.UP
	p.spread = 180.0
	p.initial_velocity_min = 1.0 * escala
	p.initial_velocity_max = (3.0 if agua else 4.0) * escala
	p.gravity = Vector3(0, -6.0 * escala if agua else 0.0, 0)
	p.damping_min = 0.0 if agua else 6.0
	p.damping_max = 0.0 if agua else 10.0
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 1))
	g.set_color(1, Color(col, 0.0))
	p.color_ramp = g
	if estilo.begins_with("fuego"):                # llamarada: bolas de fuego que suben y se apagan
		p.amount = 60
		p.lifetime = 0.65
		p.mesh = _esfera(0.09 * escala, Color.WHITE)
		p.gravity = Vector3(0, 2.5 * escala, 0)
		p.initial_velocity_max = 2.6 * escala
		p.damping_min = 2.0
		p.damping_max = 4.0
		p.scale_amount_min = 0.3
		g.set_color(0, Color(1.0, 0.75, 0.3))
		g.set_color(1, Color(0.8, 0.08, 0.0, 0.0))
		if estilo == "fuego_oscuro":
			g.set_color(0, Color(0.85, 0.5, 1.0))
			g.set_color(1, Color(0.25, 0.0, 0.7, 0.0))
	padre.add_child(p)
	p.global_position = pos
	p.emitting = true
	# destello: una esfera que se hincha y se apaga, y una luz
	var flash := MeshInstance3D.new()
	flash.mesh = _esfera(0.25 * escala, Color(col.lerp(Color.WHITE, 0.4), 0.8))
	padre.add_child(flash)
	flash.global_position = pos
	flash.scale = Vector3.ONE * 0.3
	var luz := OmniLight3D.new()
	luz.light_color = col
	luz.light_energy = 5.0
	luz.omni_range = 2.5 * escala
	padre.add_child(luz)
	luz.global_position = pos
	var tw := padre.create_tween().set_parallel()
	tw.tween_property(flash, "scale", Vector3.ONE * 1.4, 0.22).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	tw.tween_property(flash.mesh.material, "albedo_color:a", 0.0, 0.25)
	tw.tween_property(luz, "light_energy", 0.0, 0.35)
	tw.chain().tween_interval(0.6)
	tw.chain().tween_callback(func():
		flash.queue_free()
		luz.queue_free()
		p.queue_free())
