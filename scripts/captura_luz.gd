extends RefCounted
## ¡LUMINIMAL CAPTURADO! Lo comparten las tres cazas: la criatura se deshace en un estallido de chispas de luz
## que suben, y un cartel grande aparece en pantalla y se desvanece.
##   CapturaLuz.estallido(escena, centro_mundo, escala, color)
##   CapturaLuz.cartel(capa_ui, "Lightdrog", "+25 chispas")

const MORADO := Color("#7a3cf0")
const NARANJA := Color("#ff8a1a")
const T_ESTALLIDO := 1.75          # cuando revienta en luz (el sonido sfx/captura_luz.wav esta sincronizado)


## LA TRANSFORMACION EN LUZ (~1,8 s, con su sonido):
##   0,0-1,4  se eleva un poco y se va llenando de luz (brillo_cb 0->1) mientras le salen chispas hacia arriba
##            y crece un haz de luz vertical
##   1,4-1,75 se estira en una columna de luz (se afina y se alarga)
##   1,75     estalla en chispas (estallido) -> al_acabar (esconder, fogonazo, cartel...)
static func transformar(escena: Node3D, bicho: Node3D, centro: Vector3, col: Color, brillo_cb: Callable,
		al_acabar: Callable) -> void:
	_sonido(escena, "sfx/captura_luz.wav", 0.0)
	var cuerpo: Node3D = bicho.cuerpo
	var esc: float = bicho.escala
	# el haz va sobre la malla real (su pivote no siempre coincide con el centro visible)
	var caja := _caja_mundo(cuerpo)
	if caja.size != Vector3.ZERO:
		var c := caja.get_center()
		centro = Vector3(c.x, centro.y, c.z)
	# chispas que suben mientras se transforma
	var p := CPUParticles3D.new()
	p.amount = 70
	p.lifetime = 1.0
	var m := SphereMesh.new()
	m.radius = 0.015 * esc
	m.height = 0.03 * esc
	m.radial_segments = 6
	m.rings = 3
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.vertex_color_use_as_albedo = true
	m.material = mat
	p.mesh = m
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.28 * esc
	p.direction = Vector3.UP
	p.spread = 20.0
	p.initial_velocity_min = 0.6 * esc
	p.initial_velocity_max = 1.6 * esc
	p.gravity = Vector3(0, 0.8 * esc, 0)
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 1))
	g.set_color(1, Color(col, 0.0))
	p.color_ramp = g
	escena.add_child(p)
	p.global_position = centro
	# haz de luz vertical que crece sobre el
	var haz := MeshInstance3D.new()
	var cil := CylinderMesh.new()
	cil.top_radius = 0.18 * esc
	cil.bottom_radius = 0.32 * esc
	cil.height = 1.0
	cil.radial_segments = 24
	cil.cap_top = false
	cil.cap_bottom = false
	haz.mesh = cil
	var hm := StandardMaterial3D.new()
	hm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	hm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	hm.cull_mode = BaseMaterial3D.CULL_DISABLED
	hm.albedo_color = Color(col.lerp(Color.WHITE, 0.3), 0.0)
	hm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	haz.material_override = hm
	escena.add_child(haz)
	haz.global_position = centro
	haz.scale = Vector3(1, 0.01, 1)
	var luz := OmniLight3D.new()
	luz.light_color = col
	luz.light_energy = 0.0
	luz.omni_range = 2.5 * esc
	escena.add_child(luz)
	luz.global_position = centro

	var y0: float = cuerpo.position.y
	var s0: Vector3 = cuerpo.scale
	var tw := escena.create_tween()
	tw.set_parallel()
	tw.tween_method(brillo_cb, 0.0, 1.0, 1.4).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
	tw.tween_property(cuerpo, "position:y", y0 + 0.25 * esc, 1.4).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	tw.tween_property(cuerpo, "rotation:y", cuerpo.rotation.y + 0.6, 1.4).set_trans(Tween.TRANS_SINE)
	tw.tween_property(haz, "scale", Vector3(1, 4.0 * esc, 1), 1.4).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_IN)
	tw.tween_property(haz, "position:y", centro.y + 2.0 * esc, 1.4).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_IN)
	tw.tween_property(hm, "albedo_color:a", 0.55, 1.4)
	tw.tween_property(luz, "light_energy", 4.0, 1.4)
	# se estira en una columna de luz
	tw.chain().tween_property(cuerpo, "scale", Vector3(s0.x * 0.08, s0.y * 1.7, s0.z * 0.08), T_ESTALLIDO - 1.4) \
		.set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_IN)
	tw.tween_property(haz, "scale", Vector3(0.3, 6.0 * esc, 0.3), T_ESTALLIDO - 1.4)
	# estalla
	tw.chain().tween_callback(func():
		p.emitting = false
		estallido(escena, centro + Vector3(0, 0.25 * esc, 0), esc, col)
		cuerpo.position.y = y0
		cuerpo.scale = s0
		al_acabar.call())
	tw.chain().tween_property(hm, "albedo_color:a", 0.0, 0.5)
	tw.tween_property(luz, "light_energy", 0.0, 0.5)
	tw.chain().tween_interval(0.6)
	tw.chain().tween_callback(func():
		haz.queue_free()
		luz.queue_free()
		p.queue_free())


static func _sonido(escena: Node, rel: String, db: float) -> void:
	var base := ProjectSettings.globalize_path("res://") if OS.has_feature("editor") \
		else OS.get_executable_path().get_base_dir() + "/"
	var path := base.path_join(rel)
	if not FileAccess.file_exists(path):
		return
	var a := AudioStreamPlayer.new()
	a.stream = AudioStreamWAV.load_from_file(path)
	a.volume_db = db
	escena.add_child(a)
	a.play()
	a.finished.connect(a.queue_free)


## Estallido de luz en 'pos' (mundo): chispas que salen y suben mientras se apagan, y un fogonazo de luz
static func _caja_mundo(raiz: Node3D) -> AABB:
	var caja := AABB()
	var hay := false
	for n in raiz.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if not mi.visible or mi.mesh == null:
			continue
		var a: AABB = mi.global_transform * mi.get_aabb()
		caja = a if not hay else caja.merge(a)
		hay = true
	return caja


static func estallido(padre: Node, pos: Vector3, escala: float, col: Color) -> void:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.emitting = false
	p.amount = 160
	p.lifetime = 1.8
	p.explosiveness = 0.85
	var m := SphereMesh.new()
	m.radius = 0.022 * escala
	m.height = 0.044 * escala
	m.radial_segments = 6
	m.rings = 3
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.vertex_color_use_as_albedo = true
	m.material = mat
	p.mesh = m
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.3 * escala
	p.direction = Vector3.UP
	p.spread = 75.0
	p.initial_velocity_min = 0.6 * escala
	p.initial_velocity_max = 2.2 * escala
	p.gravity = Vector3(0, 1.4 * escala, 0)            # la luz sube
	p.damping_min = 0.8
	p.damping_max = 1.6
	var tam := Curve.new()
	tam.add_point(Vector2(0, 1.0))
	tam.add_point(Vector2(1, 0.0))
	p.scale_amount_curve = tam
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.6
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 1))
	g.set_color(1, Color(col, 0.0))
	g.add_point(0.35, col)
	p.color_ramp = g
	padre.add_child(p)
	p.global_position = pos
	p.emitting = true
	var luz := OmniLight3D.new()
	luz.light_color = col.lerp(Color.WHITE, 0.4)
	luz.light_energy = 6.0
	luz.omni_range = 3.0 * escala
	padre.add_child(luz)
	luz.global_position = pos
	var tw := padre.create_tween()
	tw.tween_property(luz, "light_energy", 0.0, 1.2)
	tw.tween_interval(1.0)
	tw.tween_callback(func():
		luz.queue_free()
		p.queue_free())


## Cartel en pantalla: «¡LUMINIMAL CAPTURADO!», el nombre y una linea debajo. Entra de golpe y se desvanece.
static func cartel(capa: Node, nombre: String, sub: String) -> void:
	var caja := VBoxContainer.new()
	caja.set_anchors_preset(Control.PRESET_FULL_RECT)
	caja.alignment = BoxContainer.ALIGNMENT_CENTER
	caja.mouse_filter = Control.MOUSE_FILTER_IGNORE
	caja.add_theme_constant_override("separation", 2)
	caja.add_child(_linea("¡LUMINIMAL CAPTURADO!", 70, 900, Color.WHITE, MORADO, 18))
	caja.add_child(_linea(nombre.to_upper(), 44, 900, Color("#ffd04a"), Color(0.35, 0.12, 0.0), 14))
	if sub != "":
		caja.add_child(_linea(sub, 24, 700, Color(1, 1, 1, 0.95), Color(0.1, 0.05, 0.2, 0.8), 8))
	capa.add_child(caja)
	caja.pivot_offset = caja.get_viewport_rect().size * 0.5
	caja.scale = Vector2(0.55, 0.55)
	caja.modulate.a = 0.0
	var tw := caja.create_tween()
	tw.set_parallel()
	tw.tween_property(caja, "scale", Vector2.ONE, 0.45).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_property(caja, "modulate:a", 1.0, 0.2)
	tw.chain().tween_interval(2.8)
	tw.chain().tween_property(caja, "modulate:a", 0.0, 0.7)
	tw.chain().tween_callback(caja.queue_free)


static func _linea(texto: String, tam: int, peso: int, col: Color, borde: Color, grosor: int) -> Label:
	var l := Label.new()
	l.text = texto
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if ResourceLoader.exists("res://fuentes/Exo2-Italic.ttf"):
		var fv := FontVariation.new()
		fv.base_font = load("res://fuentes/Exo2-Italic.ttf")
		fv.variation_opentype = {TextServerManager.get_primary_interface().name_to_tag("wght"): peso}
		l.add_theme_font_override("font", fv)
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_outline_color", borde)
	l.add_theme_constant_override("outline_size", grosor)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.35))
	l.add_theme_constant_override("shadow_offset_y", 4)
	return l
