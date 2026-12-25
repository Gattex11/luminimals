extends Node3D
## MAPA DEL MUNDO: la puerta del modo historia, con aspecto de consola portatil: fondo morado y naranja con
## anillos de HUD, la Tierra como un HOLOGRAMA cian (continentes de Natural Earth, mapa/tierra.png) y DESTINOS
## marcados con estrellas:
##   · HISTORIA (dorado): capitulos para avanzar (cazar criaturas nuevas)
##   · COMBATE  (rojo):   sitios para pelear y ganar chispas
## Se desbloquean segun el progreso (user://progreso.json): los bloqueados NO salen en el mapa hasta que se abren.
## No se gira a mano ni hay lineas entre destinos: las flechas (o <- ->) llevan la camara sola al destino mas
## cercano hacia ese lado (si no hay ninguno, da la vuelta). Clic en un destino para elegirlo; Enter para viajar.
## Pruebas: --captura=t1,t2 (capturas/mapa_XX.png) --elegir=<id> (abre esa ficha) --ir (y viaja) --bienvenida (tarjeta de Irene)

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const PROGRESO := "user://progreso.json"
const DatosCombate := preload("res://scripts/datos_combate.gd")
const R := 5.0                           # radio del planeta
const ORO := Color("#ffc94a")
const NARANJA := Color("#ff8a1a")          # combates: el naranja del tema (fondo_hud)
const GRIS := Color(0.55, 0.6, 0.68)
const VERDE := Color("#5ad1a0")
const CIAN := Color("#7fe8ff")
const PANEL_BG := Color(0.2, 0.08, 0.42, 0.94)
const UI := preload("res://scripts/consola_ui.gd")
const FondoHud := preload("res://scripts/fondo_hud.gd")
const Icono := preload("res://scripts/icono.gd")
const FiltroPsp := preload("res://scripts/filtro_psp.gd")

## req: clave del progreso que hace falta ("" = libre, "pronto" = aun no existe)
## hecho: clave del progreso que lo marca como completado
## tipo: historia (capitulos, gema dorada) · caza (criaturas extra, gema cian) · combate (rombo rojo)
## musica: (combates) el tema del duelo, de musica/ (Engine meta "torneo_musica", que la pantalla VS deja cambiar); sin ella, el de siempre
const LUGARES := [
	{"id": "patio", "nombre": "Barcelona", "tipo": "historia", "cap": "Capítulo 1 · El primer Lightdrog",
	 "lat": 41.4, "lon": 2.2, "escena": "res://caza.tscn", "req": "", "hecho": "capturado",
	 "texto": "Donde empezó todo: el laboratorio de la Dra. Soler, en Barcelona. Su visor ha detectado una señal eléctrica entre las cajas del patio: un Lightdrog salvaje se esconde allí."},
	{"id": "arena", "nombre": "Puerto de Nueva York", "tipo": "combate", "cap": "Combate",
	 "lat": 40.7, "lon": -74.0, "escena": "res://torneo_vs.tscn", "req": "capturado", "hecho": "", "musica": "jungla.mp3",
	 "texto": "Una nave abandonada del puerto de Nueva York donde los cazadores ponen a prueba a sus criaturas. Elige en el bestiario con quién combatir y gana chispas."},
	{"id": "arrecife", "nombre": "Arrecife de Belice", "tipo": "historia", "cap": "Capítulo 2 · Aros sobre las olas",
	 "lat": 17.3, "lon": -87.5, "escena": "res://caza_agua.tscn", "req": "capturado", "hecho": "skylance",
	 "texto": "Los pescadores de Belice hablan de un pez que vuela sobre las olas y deja aros de luz a su paso. Sumérgete, encuéntralo con el visor… y aguanta su ritmo si quieres capturarlo."},
	{"id": "pozas", "nombre": "Costa de Bretaña", "tipo": "caza", "cap": "Bajo las piedras",
	 "lat": 48.4, "lon": -4.6, "escena": "res://caza_isopodo.tscn", "req": "capturado", "hecho": "isopod",
	 "texto": "Cuando baja la marea, las rocas de la costa bretona dejan pozas llenas de vida. Algo con antenas se esconde bajo una de sus piedras… pero si lo asustas, se cierra como una bola."},
	{"id": "cumbre", "nombre": "Monte Everest", "tipo": "combate", "cap": "Combate",
	 "lat": 28.0, "lon": 86.9, "escena": "", "req": "pronto", "hecho": "",
	 "texto": "La montaña más alta del mundo, donde la tormenta nunca se calma. Dicen que allí entrenan los cazadores más fuertes."},
	{"id": "coliseo", "nombre": "Coliseo de Roma", "tipo": "historia", "cap": "Capítulo 3 · El primer torneo",
	 "lat": 41.9, "lon": 12.5, "escena": "res://bestiario.tscn", "req": "skylance", "hecho": "torneo1", "torneo": "torneo1",
	 "texto": "Los cazadores más fuertes se reúnen entre las ruinas del Coliseo de Roma. Para seguir adelante tendrás que vencer a tres criaturas en su forma Max, una detrás de otra: Isopod Max, Skylance Max y Lightdrog Max. Si pierdes un combate quedas eliminado y tendrás que empezar el torneo desde el principio."},
	{"id": "guiza", "nombre": "Pirámides de Guiza", "tipo": "caza", "cap": "El casco dorado",
	 "lat": 29.98, "lon": 31.13, "escena": "res://caza_pharadrax.tscn", "req": "torneo1", "hecho": "pharadrax",
	 "texto": "Tu victoria en el Coliseo ha llegado hasta Egipto. En las arenas de Guiza asoman pequeñas pirámides doradas que ayer no estaban… y una de ellas respira. Dicen que su dueño solo sigue a los campeones que superan la prueba de los faraones."},
	{"id": "volcan", "nombre": "Volcán Erta Ale", "tipo": "caza", "cap": "Corazón de lava",
	 "lat": 13.6, "lon": 40.67, "escena": "res://caza_phantire.tscn", "req": "pharadrax", "hecho": "phantire",
	 "texto": "En Etiopía hay un volcán con un lago de lava que lleva más de un siglo encendido. El visor marca algo nadando ahí dentro. Entra con tu Pharadrax, aguanta la lluvia de rocas sobre la plataforma… y quizá su dueño salga a ver quién es tan valiente."},
	{"id": "bran", "nombre": "Castillo de Bran", "tipo": "combate", "cap": "Torneo Oscuro",
	 "lat": 45.5, "lon": 25.4, "escena": "res://torneo_vs.tscn", "req": "torneo1", "hecho": "torneo_oscuro", "torneo": "torneo_oscuro",
	 "color": Color("#a86bff"),
	 "texto": "En lo alto de Transilvania, bajo un eclipse que no termina, los cazadores que abrazaron la oscuridad celebran su propio torneo. Cinco rivales, los cinco en su forma Oscura, uno detrás de otro: Isopod, Pharadrax, Skylance, Phantire y Lightdrog. Si pierdes un combate quedas eliminado y tendrás que empezar desde el principio."},
	{"id": "dunas", "nombre": "Desierto del Sáhara", "tipo": "historia", "cap": "Capítulo 4",
	 "lat": 23.5, "lon": 12.0, "escena": "", "req": "pronto", "hecho": "",
	 "texto": "Un mar de dunas en pleno Sáhara que brilla de noche. La siguiente señal viene de algún lugar bajo la arena…"},
]

var progreso: Dictionary = {}
var cam: Camera3D
var luz: DirectionalLight3D
var pins: Array = []                     # {"lugar", "nodo", "cabeza", "aro", "dir", "col", "estado"}
var sel := -1
var hover := -1
var yaw := 0.0
var pitch := 0.35
var dist := 15.0
var _yaw_obj := 0.0
var _pitch_obj := 0.35
var _dist_obj := 15.0
var _arrastrando := false
var _movido := 0.0
var _t := 0.0
var _saliendo := false
var _capturas: Array = []
var _auto_ir := false
var _nuevos: Array = []                  # destinos que se acaban de desbloquear
var _bienvenida: CanvasLayer             # tarjeta de Irene explicando el mapa (la primera vez)
var _forzar_bienvenida := false          # --bienvenida: mostrarla siempre (pruebas)
var _revelando := -1                     # >= 0: presentando el destino nuevo _nuevos[_revelando]
var _caja_nuevo: PanelContainer          # caja de texto que presenta cada destino nuevo
var _cn_tag: Label
var _cn_nombre: Label
var _cn_texto: Label
var _cn_boton: Button

# UI
var panel: PanelContainer
var p_tag: Label
var p_nombre: Label
var p_texto: Label
var p_estado: Label
var p_boton: Button
var aviso: Label
var fundido: ColorRect


func _ready() -> void:
	if Engine.has_meta("musica_combate"):
		Engine.remove_meta("musica_combate")      # de vuelta en el mapa: el proximo duelo elige otra vez
	var elegir := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
		elif a.begins_with("--elegir="):
			elegir = a.get_slice("=", 1)
		elif a == "--ir":
			_auto_ir = true
		elif a == "--bienvenida":
			_forzar_bienvenida = true
	if FileAccess.file_exists(PROGRESO):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if d is Dictionary:
			progreso = d
	if Engine.has_meta("torneo_id"):
		Engine.remove_meta("torneo_id")
	if Engine.has_meta("torneo"):
		Engine.remove_meta("torneo")              # un torneo a medias no sigue fuera del coliseo
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	add_child(load("res://scripts/musica_menu.gd").crear("mapa.mp3", -12.0))
	_cielo()
	_planeta()
	_destinos()
	_ui()
	# destinos recien desbloqueados: se celebran una vez
	var vistos: Array = progreso.get("lugares_vistos", [])
	var n_vistos := vistos.size()
	for i in pins.size():
		var id: String = LUGARES[i].id
		if pins[i].estado in ["libre", "hecho"] and not vistos.has(id):
			if not vistos.is_empty() or id != "patio":
				_nuevos.append(i)
			vistos.append(id)
	progreso["lugares_vistos"] = vistos
	if vistos.size() != n_vistos:                     # solo se escribe la partida si hay algo nuevo
		_guardar()
	# que destino se mira al entrar: el que se pida, uno nuevo, o el siguiente capitulo por hacer
	var ini := -1
	for i in LUGARES.size():
		if LUGARES[i].id == elegir:
			ini = i
	if ini < 0 and not _nuevos.is_empty():
		ini = _nuevos[0]
	if ini < 0:
		for i in LUGARES.size():
			if LUGARES[i].tipo == "historia" and pins[i].estado == "libre":
				ini = i
				break
	if ini < 0 or not pins[ini].ve:
		ini = _pin_id("patio")                          # siempre abierto
	var d0: Vector3 = pins[ini].dir
	yaw = atan2(d0.x, d0.z) + 0.9
	pitch = asin(d0.y) * 0.6
	dist = 22.0
	_seleccionar(ini)
	if not _nuevos.is_empty():
		# los destinos nuevos no aparecen de golpe: se presentan uno a uno con una caja de texto
		for i in _nuevos:
			pins[i].nodo.visible = false
			pins[i].nodo.scale = Vector3.ZERO
		_revelando = 0
		get_tree().create_timer(1.1).timeout.connect(_revelar_siguiente)
	elif not bool(progreso.get("capturado", false)):
		# partida nueva: la primera vez, Irene te explica el mapa antes de nada
		if _forzar_bienvenida or not bool(progreso.get("bienvenida_mapa", false)):
			_mostrar_bienvenida()
		else:
			_avisar((Ic.MATRAZ + " " + Ic.SIGUIENTE + " Barcelona"))                       # la Dra. Soler te espera en el laboratorio
	if _auto_ir:
		get_tree().create_timer(2.5).timeout.connect(_viajar)


# ---------------------------------------------------------------- escena 3D ----
func _cielo() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_CANVAS
	var capa := CanvasLayer.new()
	capa.layer = -1
	add_child(capa)
	var fondo := FondoHud.new()
	fondo.centro = Vector2(0.4, 0.5)                  # los anillos rodean el globo
	capa.add_child(fondo)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#8aa0e0")
	env.ambient_light_energy = 0.9
	env.glow_enabled = true
	env.glow_intensity = 0.55
	env.glow_bloom = 0.08
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	cam = Camera3D.new()
	cam.fov = 40
	add_child(cam)
	cam.current = true
	# el sol va con la camara (de lado y un poco por arriba): siempre se ve la cara iluminada, con terminador
	luz = DirectionalLight3D.new()
	luz.light_energy = 1.35
	luz.light_color = Color("#fff3df")
	cam.add_child(luz)
	luz.rotation_degrees = Vector3(-22, -38, 0)


func _planeta() -> void:
	var tierra := MeshInstance3D.new()
	var sp := SphereMesh.new()
	sp.radius = R; sp.height = 2 * R
	sp.radial_segments = 192; sp.rings = 96
	tierra.mesh = sp
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode unshaded;
uniform sampler2D tierra : filter_linear, repeat_enable;   // mapa/tierra.png: R costa, G interior
varying vec3 dir;
float hash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float ruido(vec3 x) {
	vec3 i = floor(x); vec3 f = fract(x); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
float fbm(vec3 p) {
	float a = 0.5, s = 0.0;
	for (int i = 0; i < 6; i++) { s += a * ruido(p); p = p * 2.07 + vec3(1.7, 9.2, 3.1); a *= 0.5; }
	return s;
}
vec2 uv_de(vec3 d) {
	return vec2(atan(d.x, d.z) / 6.2831853 + 0.5, 0.5 - asin(clamp(d.y, -1.0, 1.0)) / 3.1415927);
}
// continentes reales (Natural Earth): la costa pasa por h = 0; montanas por dentro, fosas mar adentro
float altura(vec3 d) {
	vec3 t = textureLod(tierra, uv_de(d), 0.0).rgb;
	float n = fbm(d * 9.0) - 0.5;
	float h = (t.r - 0.5) * 0.1 + n * 0.012;
	if (h > 0.0) {
		float sierra = max(fbm(d * 5.0 + vec3(7.0)) - 0.48, 0.0);
		h += t.g * (0.03 + 1.6 * sierra * sierra) + 0.02 * (fbm(d * 22.0) - 0.5);
	} else {
		h -= (1.0 - t.g) * 0.3;
	}
	return h;
}
void vertex() { dir = normalize(VERTEX); }
// HOLOGRAMA: sin luz (no refleja nada), continentes de luz cian sobre un oceano oscuro, costas que brillan,
// trama de puntos en tierra, meridianos y paralelos, borde encendido y lineas de barrido que suben
void fragment() {
	vec3 d = normalize(dir);
	float h = altura(d);
	vec2 uv = uv_de(d);
	float tierra_ = smoothstep(-0.004, 0.004, h);
	float costa = 1.0 - smoothstep(0.0, 0.012, abs(h));
	// trama de puntos sobre la tierra (como un holograma de baja resolucion)
	vec2 rej = vec2(uv.x * 360.0, uv.y * 180.0);
	vec2 f = fract(rej) - 0.5;
	float punto = smoothstep(0.42, 0.18, length(f * vec2(max(sqrt(1.0 - d.y * d.y), 0.15), 1.0)));
	// meridianos y paralelos cada 15 grados
	vec2 g = abs(fract(vec2(uv.x * 24.0, uv.y * 12.0) + 0.5) - 0.5);
	float malla = max(1.0 - smoothstep(0.0, 0.03, g.x * sqrt(max(1.0 - d.y * d.y, 0.01))), 1.0 - smoothstep(0.0, 0.03, g.y));
	float borde = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.5);
	float barrido = 0.85 + 0.15 * sin(FRAGCOORD.y * 0.9 - TIME * 6.0);
	float pulso = smoothstep(0.96, 1.0, sin(uv.y * 40.0 + TIME * 1.5));
	vec3 cian = vec3(0.35, 0.92, 1.0);
	vec3 col = vec3(0.03, 0.04, 0.16);                                 // oceano: fondo oscuro del holograma
	col += cian * malla * 0.16 * (1.0 - tierra_);
	col += cian * tierra_ * (0.22 + 0.55 * punto);
	col += vec3(0.75, 1.0, 1.0) * costa * 0.9;
	col += cian * pulso * 0.12;
	col += cian * borde * 0.9;
	ALBEDO = col * barrido;
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	var base := ProjectSettings.globalize_path("res://") if OS.has_feature("editor") 		else OS.get_executable_path().get_base_dir() + "/"
	var img := Image.load_from_file(base.path_join("mapa/tierra.png"))
	if img:
		m.set_shader_parameter("tierra", ImageTexture.create_from_image(img))
	tierra.material_override = m
	add_child(tierra)
	# halo cian en el borde del holograma
	var atm := MeshInstance3D.new()
	var sa := SphereMesh.new()
	sa.radius = R * 1.09; sa.height = 2 * R * 1.09
	sa.radial_segments = 96; sa.rings = 48
	atm.mesh = sa
	var sha := Shader.new()
	sha.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_front;
void fragment() {
	// cara de dentro de una esfera mayor: brilla en el borde del planeta y se apaga hacia fuera
	float f = clamp(dot(-NORMAL, VIEW), 0.0, 1.0);
	float halo = pow(f, 7.0) * 1.0 + pow(f, 2.5) * 0.12;
	ALBEDO = vec3(0.35, 0.92, 1.0) * halo;
}
"""
	var ma := ShaderMaterial.new()
	ma.shader = sha
	atm.material_override = ma
	add_child(atm)
	var rim := MeshInstance3D.new()
	var sr := SphereMesh.new()
	sr.radius = R * 1.022; sr.height = 2 * R * 1.022
	sr.radial_segments = 128; sr.rings = 64
	rim.mesh = sr
	var shr := Shader.new()
	shr.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never;
void fragment() {
	float f = 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	ALBEDO = vec3(0.35, 0.92, 1.0) * pow(f, 3.0) * 0.6;
}
"""
	var mr := ShaderMaterial.new()
	mr.shader = shr
	rim.material_override = mr
	add_child(rim)


func _dir(lat: float, lon: float) -> Vector3:
	var a := deg_to_rad(lat)
	var o := deg_to_rad(lon)
	return Vector3(cos(a) * sin(o), sin(a), cos(a) * cos(o))


func _estado(l: Dictionary) -> String:
	if l.req == "pronto":
		return "pronto"
	if l.req != "" and not bool(progreso.get(l.req, false)):
		return "bloqueado"
	if l.hecho != "" and bool(progreso.get(l.hecho, false)):
		return "hecho"
	return "libre"


func _mat(col: Color, emite: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.emission_enabled = emite > 0.0
	m.emission = col
	m.emission_energy_multiplier = emite
	m.roughness = 0.4
	return m


func _destinos() -> void:
	for l in LUGARES:
		var est := _estado(l)
		var col: Color = l.get("color", {"historia": ORO, "caza": CIAN}.get(l.tipo, NARANJA))
		if est in ["bloqueado", "pronto"]:
			col = GRIS
		var d := _dir(l.lat, l.lon)
		var nodo := Node3D.new()
		add_child(nodo)
		nodo.position = d * R
		# +Y del destino = hacia fuera del planeta
		var x := d.cross(Vector3.UP if absf(d.y) < 0.95 else Vector3.RIGHT).normalized()
		nodo.basis = Basis(x, d, x.cross(d).normalized())
		var palo := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = 0.018; cm.bottom_radius = 0.03; cm.height = 0.55
		palo.mesh = cm
		palo.position.y = 0.275
		palo.material_override = _mat(col.darkened(0.2), 0.6)
		nodo.add_child(palo)
		var cabeza := MeshInstance3D.new()
		cabeza.mesh = _estrella(0.3 if l.tipo != "combate" else 0.24)
		cabeza.position.y = 0.66
		var me := _mat(col, 1.4 if est != "pronto" else 0.2)
		me.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED       # la estrella siempre de cara
		me.billboard_keep_scale = true
		me.cull_mode = BaseMaterial3D.CULL_DISABLED
		cabeza.material_override = me
		nodo.add_child(cabeza)
		var aro := MeshInstance3D.new()
		var tm := TorusMesh.new()
		tm.inner_radius = 0.2; tm.outer_radius = 0.25; tm.rings = 48; tm.ring_segments = 8
		aro.mesh = tm
		aro.scale = Vector3(1, 0.25, 1)
		aro.position.y = 0.01
		aro.material_override = _mat(VERDE if est == "hecho" else col, 1.6)
		nodo.add_child(aro)
		var et := Label3D.new()
		et.text = l.nombre + (("  " + Ic.OK) if est == "hecho" else "")
		if est == "pronto":
			et.text = "???"
		et.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		et.font_size = 52
		et.outline_size = 14
		et.visible = false                              # solo se ve el nombre del destino elegido
		et.fixed_size = true
		et.pixel_size = 0.0007
		et.render_priority = 10
		et.outline_render_priority = 9
		et.modulate = Color(1, 1, 1, 0.95) if est != "pronto" else Color(1, 1, 1, 0.45)
		et.outline_modulate = Color(0, 0, 0, 0.85)
		et.position.y = 0.98
		et.double_sided = false
		nodo.add_child(et)
		var ve := est in ["libre", "hecho"]           # los bloqueados y los que aun no existen no salen en el mapa
		nodo.visible = ve
		pins.append({"lugar": l, "nodo": nodo, "cabeza": cabeza, "aro": aro, "etiqueta": et, "dir": d, "col": col, "estado": est,
			"ve": ve})


## Estrella de ocho puntas (cuatro largas y cuatro cortas), plana: el marcador de cada destino
const PUNTAS := [1.0, 0.28, 0.6, 0.28]           # largo de cada punta de la estrella (se repite)

func _estrella(r: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := 16
	for k in n:
		var a0 := TAU * k / n
		var a1 := TAU * (k + 1) / n
		var r0: float = r * PUNTAS[k % 4]
		var r1: float = r * PUNTAS[(k + 1) % 4]
		st.add_vertex(Vector3.ZERO)
		st.add_vertex(Vector3(cos(a0), sin(a0), 0) * r0)
		st.add_vertex(Vector3(cos(a1), sin(a1), 0) * r1)
	st.generate_normals()
	return st.commit()


func _pin_id(id: String) -> int:
	for i in pins.size():
		if pins[i].lugar.id == id:
			return i
	return -1


# ---------------------------------------------------------------------- UI ----
func _estilo(col: Color, radio := 12, borde := Color(0, 0, 0, 0), ancho := 0) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = col
	sb.set_corner_radius_all(radio)
	sb.border_color = borde
	sb.set_border_width_all(ancho)
	sb.set_content_margin_all(14)
	return sb


func _lbl(padre: Node, tam: int, col := Color(0.93, 0.95, 0.98)) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", col)
	padre.add_child(l)
	return l


func _ui() -> void:
	var capa := CanvasLayer.new()
	add_child(capa)
	var ui := Control.new()
	ui.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(ui)
	UI.cabecera(ui, "mapa", _ir)
	# leyenda
	var leyenda := HBoxContainer.new()                    # que es cada color de pin: historia, caza, combate, hecho
	leyenda.position = Vector2(38, 112)
	leyenda.add_theme_constant_override("separation", 22)
	ui.add_child(leyenda)
	for e in [["historia", ORO, "Misión de la historia"], ["caza", CIAN, "Zona de caza"], ["duelo", NARANJA, "Combate"],
			["ok", VERDE, "Hecho"]]:
		var col_l := VBoxContainer.new()
		col_l.tooltip_text = e[2]
		col_l.mouse_filter = Control.MOUSE_FILTER_PASS
		leyenda.add_child(col_l)
		var ic := Icono.crear(e[0], e[1], 52.0)
		ic.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		col_l.add_child(ic)
		col_l.add_child(FiltroPsp.texto_ayuda(e[2], 16, e[1]))
	var ch := _lbl(ui, 24, UI.AMARILLO)
	ch.add_theme_color_override("font_outline_color", UI.TINTA)
	ch.add_theme_constant_override("outline_size", 8)
	ch.add_theme_font_size_override("font_size", 52)
	ch.text = (Ic.CHISPA + " %d") % int(progreso.get("chispas", 0))
	ch.anchor_left = 1; ch.anchor_right = 1
	ch.offset_left = -330; ch.offset_right = -36; ch.offset_top = 108
	ch.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	UI.pie(ui, [["B", "Base", _ir_base], ["T", "Tienda", _ir_tienda]], [["Enter", "Entrar", _viajar]], "")
	for izq in [true, false]:                                # flechas GRANDES: viajan al destino de ese lado
		var fl := UI.flecha(ui, izq, func(): _cambiar(-1 if izq else 1))
		fl.add_theme_font_size_override("font_size", 140)
		fl.add_theme_constant_override("outline_size", 14)
		if izq:
			fl.offset_left = 10; fl.offset_right = 190
		else:
			fl.offset_left = -190; fl.offset_right = -10
		fl.offset_top = -120; fl.offset_bottom = 120
		fl.pivot_offset = Vector2(90, 120)
		fl.mouse_entered.connect(func(): create_tween().tween_property(fl, "scale", Vector2.ONE * 1.15, 0.1))
		fl.mouse_exited.connect(func(): create_tween().tween_property(fl, "scale", Vector2.ONE, 0.1))
	var pista := FiltroPsp.texto_ayuda((Ic.IZQUIERDA + " " + Ic.DERECHA + ": viajar al destino más cercano por ese lado  ·  rueda: acercar"), 18)
	pista.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	pista.anchor_top = 1; pista.anchor_bottom = 1
	pista.offset_left = 130; pista.offset_top = -140
	ui.add_child(pista)
	var b_ayuda := FiltroPsp.boton_ayuda(self)            # ? : que es cada cosa (F1)
	b_ayuda.anchor_top = 1; b_ayuda.anchor_bottom = 1
	b_ayuda.offset_left = 36; b_ayuda.offset_right = 108; b_ayuda.offset_top = -176; b_ayuda.offset_bottom = -104
	ui.add_child(b_ayuda)
	# ficha del destino (derecha)
	panel = PanelContainer.new()
	panel.add_theme_stylebox_override("panel", _estilo(PANEL_BG, 16, Color(UI.AMARILLO, 0.7), 3))
	panel.anchor_left = 1; panel.anchor_right = 1; panel.anchor_top = 1; panel.anchor_bottom = 1
	panel.offset_left = -640; panel.offset_right = -130; panel.offset_top = -380; panel.offset_bottom = -110
	panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	ui.add_child(panel)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	panel.add_child(v)
	# todo con iconos: tipo de destino, nombre grande, estado y premio en una linea de iconos; el texto de la
	# historia queda en la ayuda al pasar el raton
	p_tag = _lbl(v, 52, ORO)
	p_nombre = _lbl(v, 52)
	p_nombre.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	p_nombre.custom_minimum_size.x = 470
	p_texto = _lbl(v, 17, Color(1, 1, 1, 0.8))
	p_texto.visible = false
	p_estado = _lbl(v, 52, Color(1, 1, 1, 0.85))
	p_boton = Button.new()
	p_boton.custom_minimum_size = Vector2(0, 80)
	p_boton.add_theme_font_size_override("font_size", 52)
	p_boton.focus_mode = Control.FOCUS_NONE
	p_boton.pressed.connect(_viajar)
	v.add_child(p_boton)
	# aviso grande (destino nuevo / primera vez)
	aviso = _lbl(ui, 52, Color("#ffe2a8"))
	aviso.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	aviso.custom_minimum_size.x = 900
	aviso.anchor_left = 0.4; aviso.anchor_right = 0.4; aviso.anchor_top = 0.8; aviso.anchor_bottom = 0.8
	aviso.grow_horizontal = Control.GROW_DIRECTION_BOTH
	aviso.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	aviso.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	aviso.add_theme_constant_override("outline_size", 10)
	aviso.modulate.a = 0.0
	fundido = ColorRect.new()
	fundido.set_anchors_preset(Control.PRESET_FULL_RECT)
	fundido.color = Color(0, 0, 0, 1)
	fundido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui.add_child(fundido)
	create_tween().tween_property(fundido, "color:a", 0.0, 1.0)


## Base (el bestiario) y tienda: solo cuando ya tienes una criatura
func _ir_base() -> void:
	if not bool(progreso.get("capturado", false)):
		_avisar((Ic.CANDADO + "  " + Ic.SIGUIENTE + "  " + Ic.MATRAZ + " Barcelona"))             # primero captura tu Lightdrog en el laboratorio
		return
	_ir("res://bestiario.tscn")


func _ir_tienda() -> void:
	if not bool(progreso.get("capturado", false)):
		_avisar((Ic.CANDADO + "  " + Ic.SIGUIENTE + "  " + Ic.MATRAZ + " Barcelona"))             # primero captura tu Lightdrog en el laboratorio
		return
	Engine.set_meta("volver_a", "res://mapa.tscn")
	_ir("res://tienda.tscn")


## Flechas laterales / <- ->: la camara viaja SOLA al destino desbloqueado mas cercano hacia ese lado
## (k = 1 derecha = este, -1 izquierda = oeste). Si no queda ninguno por ese lado, da la vuelta al planeta.
func _cambiar(k: int) -> void:
	if _saliendo or _bienvenida != null:
		return
	if _revelando >= 0:                                  # presentando destinos nuevos: la flecha la cierra y viaja
		_revelando = _nuevos.size()
		_revelar_siguiente()
	var i := _vecino(k)
	if i >= 0:
		_seleccionar(i)


func _vecino(k: int) -> int:
	var lon0: float = deg_to_rad(float(pins[sel].lugar.lon))
	var mejor := -1
	var md := INF
	var vuelta := -1                                  # sin nadie a ese lado: el mas lejano (dando la vuelta)
	var mv := INF
	for i in pins.size():
		if i == sel or not pins[i].ve:
			continue
		var dl := wrapf(deg_to_rad(float(pins[i].lugar.lon)) - lon0, -PI, PI) * k   # > 0: hacia ese lado
		if dl > 0.0:
			var dd: float = pins[sel].dir.angle_to(pins[i].dir)
			if dd < md:
				md = dd
				mejor = i
		else:
			var dv := TAU + dl                        # cuanto hay que girar dando la vuelta
			if dv < mv:
				mv = dv
				vuelta = i
	return mejor if mejor >= 0 else vuelta


## Tarjeta de bienvenida al acabar la intro: que es el mapa, como moverse y a donde ir primero.
func _mostrar_bienvenida() -> void:
	_bienvenida = CanvasLayer.new()
	_bienvenida.layer = 5
	add_child(_bienvenida)
	var velo := ColorRect.new()
	velo.set_anchors_preset(Control.PRESET_FULL_RECT)
	velo.color = Color(0, 0, 0, 0.55)
	velo.mouse_filter = Control.MOUSE_FILTER_STOP       # el planeta no se mueve mientras lees
	_bienvenida.add_child(velo)
	var caja := PanelContainer.new()
	caja.add_theme_stylebox_override("panel", _estilo(Color(0.04, 0.06, 0.1, 0.96), 18, Color(CIAN, 0.6), 2))
	caja.set_anchors_preset(Control.PRESET_CENTER)
	caja.grow_horizontal = Control.GROW_DIRECTION_BOTH
	caja.grow_vertical = Control.GROW_DIRECTION_BOTH
	caja.custom_minimum_size = Vector2(780, 0)
	velo.add_child(caja)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	caja.add_child(v)
	var tit := _lbl(v, 64, CIAN)
	tit.text = "MAPA"
	tit.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var fila := HBoxContainer.new()                     # los tres tipos de destino, en grande
	fila.alignment = BoxContainer.ALIGNMENT_CENTER
	fila.add_theme_constant_override("separation", 60)
	v.add_child(fila)
	for e in [["historia", ORO], ["caza", CIAN], ["duelo", NARANJA]]:
		fila.add_child(Icono.crear(e[0], e[1], 96.0))
	var txt := RichTextLabel.new()
	txt.bbcode_enabled = true
	txt.fit_content = true
	txt.scroll_active = false
	txt.custom_minimum_size = Vector2(740, 0)
	txt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	txt.add_theme_font_size_override("normal_font_size", 19)
	txt.add_theme_font_size_override("bold_font_size", 19)
	txt.add_to_group("ayuda")                           # el mensaje de Irene, en la ayuda (F1)
	txt.visible = FiltroPsp.en_ayuda(self)
	txt.text = ("Este es nuestro [b]mapa de operaciones[/b]. Desde aquí seguimos las señales de los Luminimals por todo el planeta y decidimos a dónde ir.\n\n"
		+ ("[color=#%s]" + Ic.ROMBO + " Dorado:[/color] misiones de la historia. Así avanzamos.\n") % ORO.to_html(false)
		+ ("[color=#%s]" + Ic.ROMBO + " Cian:[/color] cazas de otras criaturas.\n") % CIAN.to_html(false)
		+ ("[color=#%s]" + Ic.ROMBO + " Naranja:[/color] combates para ganar chispas.\n\n") % NARANJA.to_html(false)
		+ "Usa las flechas para viajar al destino más cercano por ese lado (los nuevos irán apareciendo según avancemos) y pulsa Entrar para ir. "
		+ "En la [b]Base[/b] te esperan tus criaturas y en la [b]Tienda[/b] puedes gastar las chispas en ataques especiales.")
	v.add_child(txt)
	var meta := _lbl(v, 52, Color("#ffe27a"))
	meta.text = (Ic.MATRAZ + " " + Ic.SIGUIENTE + " Barcelona")
	meta.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	meta.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	meta.custom_minimum_size.x = 740
	var btn := Button.new()
	btn.text = "¡Vamos!"
	btn.custom_minimum_size = Vector2(0, 80)
	btn.add_theme_font_size_override("font_size", 52)
	btn.focus_mode = Control.FOCUS_NONE
	btn.pressed.connect(_cerrar_bienvenida)
	v.add_child(btn)
	velo.modulate.a = 0.0
	var tw := create_tween()
	tw.tween_interval(0.7)                              # despues del fundido de entrada
	tw.tween_property(velo, "modulate:a", 1.0, 0.5)


func _cerrar_bienvenida() -> void:
	if _bienvenida == null:
		return
	var capa := _bienvenida
	_bienvenida = null
	var tw := create_tween()
	tw.tween_property(capa.get_child(0), "modulate:a", 0.0, 0.35)
	tw.tween_callback(capa.queue_free)
	progreso["bienvenida_mapa"] = true
	_guardar()
	_avisar((Ic.MATRAZ + " " + Ic.SIGUIENTE + " Barcelona"))                           # la Dra. Soler te espera en el laboratorio


## Presenta el siguiente destino recien desbloqueado: la camara va hacia el, aparece y la caja lo explica.
func _revelar_siguiente() -> void:
	if _revelando < 0:
		return
	if _revelando >= _nuevos.size():
		_revelando = -1
		panel.visible = true
		var tw := create_tween()
		tw.tween_property(_caja_nuevo, "modulate:a", 0.0, 0.3)
		tw.tween_callback(func(): _caja_nuevo.visible = false)
		return
	if _caja_nuevo == null:
		_crear_caja_nuevo()
	var i: int = _nuevos[_revelando]
	var l: Dictionary = LUGARES[i]
	pins[i].nodo.visible = true                         # _process lo hace crecer desde cero
	_seleccionar(i)
	panel.visible = false                               # la caja ya cuenta lo mismo que la ficha
	var col: Color = pins[i].col
	var que: String = {"historia": Ic.LIBRO, "caza": Ic.DIANA}.get(l.tipo, Ic.COPA if l.has("torneo") else Ic.DUELO)
	_cn_tag.text = "¡NUEVO!  %s   %d/%d" % [que, _revelando + 1, _nuevos.size()]
	_cn_tag.add_theme_color_override("font_color", col)
	_cn_nombre.text = l.nombre
	_cn_texto.text = l.texto
	_cn_boton.text = Ic.SIGUIENTE if _revelando < _nuevos.size() - 1 else Ic.OK
	_caja_nuevo.add_theme_stylebox_override("panel", _estilo(Color(0.04, 0.06, 0.1, 0.95), 16, Color(col, 0.7), 2))
	_caja_nuevo.visible = true
	_caja_nuevo.modulate.a = 0.0
	create_tween().tween_property(_caja_nuevo, "modulate:a", 1.0, 0.35)
	_revelando += 1


func _crear_caja_nuevo() -> void:
	var capa := CanvasLayer.new()
	capa.layer = 4
	add_child(capa)
	_caja_nuevo = PanelContainer.new()
	_caja_nuevo.anchor_top = 1; _caja_nuevo.anchor_bottom = 1
	_caja_nuevo.offset_left = 36; _caja_nuevo.offset_right = 736
	_caja_nuevo.offset_top = -110; _caja_nuevo.offset_bottom = -110
	_caja_nuevo.grow_vertical = Control.GROW_DIRECTION_BEGIN
	capa.add_child(_caja_nuevo)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	_caja_nuevo.add_child(v)
	_cn_tag = _lbl(v, 52, ORO)
	_cn_nombre = _lbl(v, 52)
	_cn_nombre.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_cn_nombre.custom_minimum_size.x = 660
	_cn_texto = FiltroPsp.texto_ayuda("", 18)                # la historia del lugar, en la ayuda (F1)
	_cn_texto.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	_cn_texto.custom_minimum_size.x = 660
	v.add_child(_cn_texto)
	_cn_boton = Button.new()
	_cn_boton.custom_minimum_size = Vector2(0, 80)
	_cn_boton.add_theme_font_size_override("font_size", 52)
	_cn_boton.focus_mode = Control.FOCUS_NONE
	_cn_boton.pressed.connect(_revelar_siguiente)
	v.add_child(_cn_boton)


## TORNEO: antes de cada ronda, la pantalla TU VS RIVAL (torneo_vs.tscn) para elegir luchador y especial
func _ir_al_torneo() -> void:
	if DatosCombate.max_disponibles(progreso).is_empty():
		return
	for k in ["luchador", "torneo_especial", "torneo_musica"]:          # cada torneo empieza con la eleccion por defecto
		if Engine.has_meta(k):
			Engine.remove_meta(k)
	Engine.set_meta("torneo_id", String(pins[sel].lugar.torneo))
	Engine.set_meta("torneo", 0)                         # empieza por la primera ronda
	Engine.set_meta("volver_a", "res://mapa.tscn")
	_ir_al_destino(pins[sel], "res://torneo_vs.tscn")


func _avisar(t: String) -> void:
	aviso.text = t
	var tw := create_tween()
	tw.tween_interval(0.8)
	tw.tween_property(aviso, "modulate:a", 1.0, 0.5)
	tw.tween_interval(4.0)
	tw.tween_property(aviso, "modulate:a", 0.0, 1.0)


func _seleccionar(i: int) -> void:
	sel = i
	var p: Dictionary = pins[i]
	var l: Dictionary = p.lugar
	var d: Vector3 = p.dir
	# la camara gira hasta tener el destino delante (algo a la izquierda: a la derecha esta la ficha)
	_yaw_obj = atan2(d.x, d.z) + 0.3
	while _yaw_obj - yaw > PI:
		_yaw_obj -= TAU
	while _yaw_obj - yaw < -PI:
		_yaw_obj += TAU
	_pitch_obj = clampf(asin(d.y) * 0.6 - 0.12, -1.2, 1.2)
	_dist_obj = 17.0
	for q in pins:                                    # el nombre del elegido, en verde-amarillo y mas grande
		var et: Label3D = q.etiqueta
		var elegido: bool = q == p
		et.modulate = UI.VERDE if elegido else (Color(1, 1, 1, 0.95) if q.estado != "pronto" else Color(1, 1, 1, 0.45))
		et.font_size = 60
		et.visible = elegido
		et.outline_modulate = Color(UI.TINTA, 0.95)
	var col: Color = p.col
	var n_cap := String(l.cap).get_slice("·", 0).replace("Capítulo", "").strip_edges() if l.tipo == "historia" else ""
	p_tag.text = {"historia": (Ic.LIBRO + " ") + n_cap, "caza": Ic.DIANA}.get(l.tipo, Ic.COPA if l.has("torneo") else Ic.DUELO)
	panel.tooltip_text = "%s\n\n%s" % [l.cap, l.texto]
	p_tag.add_theme_color_override("font_color", col if p.estado != "hecho" else VERDE)
	p_nombre.text = l.nombre if p.estado != "pronto" else "???"
	p_texto.text = l.texto
	var st := _estilo(Color(col, 0.22), 10, col, 2)
	var sth := _estilo(Color(col, 0.42), 10, col, 2)
	p_boton.add_theme_stylebox_override("normal", st)
	p_boton.add_theme_stylebox_override("hover", sth)
	p_boton.add_theme_stylebox_override("pressed", sth)
	p_boton.add_theme_stylebox_override("disabled", _estilo(Color(1, 1, 1, 0.05), 10, Color(1, 1, 1, 0.15), 2))
	p_boton.disabled = false
	match p.estado:
		"pronto":
			p_estado.text = (Ic.SENAL + " " + Ic.NO)
			p_boton.text = Ic.CANDADO
			p_boton.disabled = true
		"bloqueado":
			p_estado.text = (Ic.CANDADO + "  " + Ic.SIGUIENTE + "  " + Ic.LIBRO + " 2") if l.req == "skylance" else (Ic.CANDADO + "  " + Ic.SIGUIENTE + "  " + Ic.COPA) if l.req == "torneo1" else (Ic.CANDADO + "  " + Ic.SIGUIENTE + "  " + Ic.LIBRO + " 1")   # antes, ese capitulo
			p_boton.text = Ic.CANDADO
			p_boton.disabled = true
		"hecho":
			p_estado.text = Ic.OK
			p_boton.text = Ic.REPETIR
		_:
			p_estado.text = (Ic.REGALO + " " + Ic.CHISPA) if l.tipo == "combate" else (Ic.REGALO + " " + Ic.HUELLA + " ?")
			p_boton.text = Ic.DUELO if l.tipo == "combate" else Ic.SIGUIENTE
	if l.id == "patio" and p.estado == "libre":
		p_estado.text = (Ic.ESTRELLA + "  " + Ic.SIGUIENTE)
	if l.has("torneo") and p.estado in ["libre", "hecho"]:
		if DatosCombate.max_disponibles(progreso).is_empty():
			p_estado.text = (Ic.CANDADO + "  MAX " + Ic.NO)                     # hace falta al menos un Luminimal en forma Max
			p_boton.text = Ic.CANDADO
			p_boton.disabled = true
		else:
			p_estado.text = (Ic.COPA + "  " + Ic.DUELO + "×%d   " + Ic.REGALO + " " + Ic.CHISPA + " %d") % [DatosCombate.TORNEOS[l.torneo].rivales.size(), int(DatosCombate.TORNEOS[l.torneo].premio)]
			p_boton.text = (Ic.COPA + " " + Ic.DUELO)
	panel.modulate.a = 0.0
	create_tween().tween_property(panel, "modulate:a", 1.0, 0.3)


func _viajar() -> void:
	if sel < 0 or _saliendo:
		return
	var p: Dictionary = pins[sel]
	if p.estado in ["pronto", "bloqueado"]:
		return
	var l: Dictionary = p.lugar
	if l.has("torneo"):
		_ir_al_torneo()                                          # antes de cada ronda: pantalla TU VS RIVAL
		return
	if l.tipo == "combate":
		# antes de pelear, la pantalla TU VS RIVAL (torneo_vs.tscn en modo duelo: "torneo" = -1); luego vuelve al mapa
		for k in ["luchador", "torneo_especial", "torneo_musica"]:
			if Engine.has_meta(k):
				Engine.remove_meta(k)
		Engine.set_meta("torneo", -1)
		Engine.set_meta("volver_a", "res://mapa.tscn")
		if l.has("musica"):
			Engine.set_meta("torneo_musica", l.musica)           # la primera batalla, con el tema del menu (se puede cambiar)
	_ir_al_destino(p, l.escena)


## Zoom hacia el destino y fundido a su escena
func _ir_al_destino(p: Dictionary, escena: String) -> void:
	# zoom hacia el destino y fundido
	_dist_obj = 7.2
	_pitch_obj = clampf(asin(p.dir.y), -1.3, 1.3)
	_yaw_obj = atan2(p.dir.x, p.dir.z)
	while _yaw_obj - yaw > PI:
		_yaw_obj -= TAU
	while _yaw_obj - yaw < -PI:
		_yaw_obj += TAU
	_ir(escena, 1.4)


func _ir(escena: String, espera := 0.0) -> void:
	if _saliendo:
		return
	_saliendo = true
	var tw := create_tween()
	tw.tween_interval(espera)
	tw.tween_property(fundido, "color:a", 1.0, 0.7)
	tw.tween_callback(func(): get_tree().change_scene_to_file(escena))


func _guardar() -> void:
	var f := FileAccess.open(PROGRESO, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(progreso))


# ------------------------------------------------------------------- bucle ----
func _process(delta: float) -> void:
	_t += delta
	var k := clampf(delta * (2.2 if not _saliendo else 1.6), 0.0, 1.0)
	yaw = lerpf(yaw, _yaw_obj, k)
	pitch = lerpf(pitch, _pitch_obj, k)
	dist = lerpf(dist, _dist_obj, k * 0.8)
	cam.position = Vector3(cos(pitch) * sin(yaw), sin(pitch), cos(pitch) * cos(yaw)) * dist
	cam.look_at(Vector3.ZERO, Vector3.UP)
	# destinos: la gema gira y flota; el seleccionado late; los nuevos llaman la atencion
	var mouse := get_viewport().get_mouse_position()
	hover = _pin_bajo(mouse)
	for i in pins.size():
		var p: Dictionary = pins[i]
		var cab: MeshInstance3D = p.cabeza
		cab.rotation.z = 0.25 * sin(_t * 1.5 + i)              # la estrella titila
		cab.position.y = 0.66 + 0.05 * sin(_t * 2.0 + i)
		var s := 1.0
		if i == sel:
			s = 1.3 + 0.1 * sin(_t * 5.0)
		elif i == hover:
			s = 1.2
		if _nuevos.has(i):
			s += 0.25 * (0.5 + 0.5 * sin(_t * 7.0))
		p.nodo.scale = p.nodo.scale.lerp(Vector3.ONE * s, clampf(delta * 8.0, 0, 1))
		var aro: MeshInstance3D = p.aro
		var fa := fmod(_t * 0.7 + i * 0.3, 1.0)
		aro.scale = Vector3(1.0 + fa * 1.6, 0.25, 1.0 + fa * 1.6)
		aro.transparency = fa
		# etiqueta: solo la del destino elegido (a 52 se pisarian todas), y si esta en la cara visible
		var et: Label3D = p.etiqueta
		var hacia: Vector3 = (cam.global_position - p.nodo.global_position).normalized()
		et.visible = i == sel and p.dir.dot(hacia) > 0.15
	if not _capturas.is_empty() and _t >= _capturas[0]:
		var dir := ProjectSettings.globalize_path("res://").path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("mapa_%04.1f.png" % _capturas[0]))
		_capturas.pop_front()


func _pin_bajo(pos: Vector2) -> int:
	var mejor := -1
	var md := 46.0
	for i in pins.size():
		var p: Dictionary = pins[i]
		if not p.ve:
			continue
		var w: Vector3 = p.nodo.global_position + p.dir * 0.6
		if cam.is_position_behind(w):
			continue
		if p.dir.dot((cam.global_position - w).normalized()) < 0.1:
			continue                                   # al otro lado del planeta
		var dd := cam.unproject_position(w).distance_to(pos)
		if dd < md:
			md = dd
			mejor = i
	return mejor


func _unhandled_input(event: InputEvent) -> void:
	if _saliendo:
		return
	if _bienvenida != null:                             # tarjeta abierta: Enter o espacio la cierran
		if event is InputEventKey and event.pressed and not event.echo:
			if (event as InputEventKey).keycode in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE, KEY_ESCAPE]:
				_cerrar_bienvenida()
		return
	if _revelando >= 0:                                 # presentando destinos nuevos: Enter o espacio pasan al siguiente
		if event is InputEventKey and event.pressed and not event.echo:
			var kr := (event as InputEventKey).keycode
			if kr in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE]:
				_revelar_siguiente()
			elif kr == KEY_RIGHT or kr == KEY_LEFT:
				_cambiar(1 if kr == KEY_RIGHT else -1)
		return
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT:
			if mb.pressed:
				_arrastrando = true
				_movido = 0.0
			else:
				_arrastrando = false
				if _movido < 6.0:
					var i := _pin_bajo(mb.position)
					if i >= 0:
						if i == sel and mb.double_click:
							_viajar()
						else:
							_seleccionar(i)
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_UP:
			_dist_obj = clampf(_dist_obj - 0.8, 10.0, 26.0)
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_dist_obj = clampf(_dist_obj + 0.8, 10.0, 26.0)
	elif event is InputEventMouseMotion and _arrastrando:
		_movido += (event as InputEventMouseMotion).relative.length()   # el planeta no se gira a mano: las flechas
	elif event is InputEventKey and event.pressed and not event.echo:
		var kc := (event as InputEventKey).keycode
		if kc == KEY_RIGHT or kc == KEY_LEFT:
			_cambiar(1 if kc == KEY_RIGHT else -1)
		elif kc == KEY_B:
			_ir_base()
		elif kc == KEY_T:
			_ir_tienda()
		elif kc == KEY_Q:
			_ir("res://menu.tscn")
		elif kc == KEY_E:
			_ir("res://catalogo.tscn")
		elif kc == KEY_ENTER or kc == KEY_KP_ENTER:
			_viajar()
		elif kc == KEY_ESCAPE:
			_ir("res://menu.tscn")
