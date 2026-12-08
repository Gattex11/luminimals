extends Node3D
## MAPA DEL MUNDO: la puerta del modo historia. La Tierra en 3D (continentes reales de Natural Earth en
## mapa/tierra.png; relieve, clima, nubes y atmosfera hechos con shaders) con DESTINOS clavados encima:
##   · HISTORIA (dorado): capitulos para avanzar (cazar criaturas nuevas)
##   · COMBATE  (rojo):   sitios para pelear y ganar chispas
## Se desbloquean segun el progreso (user://progreso.json). Arrastra para girar, rueda para acercar, clic en un
## destino para ver su ficha y «Viajar».
## Pruebas: --captura=t1,t2 (capturas/mapa_XX.png) --elegir=<id> (abre esa ficha) --ir (y viaja) --bienvenida (tarjeta de Irene)

const PROGRESO := "user://progreso.json"
const DatosCombate := preload("res://scripts/datos_combate.gd")
const R := 5.0                           # radio del planeta
const ORO := Color("#ffc94a")
const ROJO := Color("#ff5a4f")
const GRIS := Color(0.55, 0.6, 0.68)
const VERDE := Color("#5ad1a0")
const CIAN := Color("#7fe8ff")
const PANEL_BG := Color(0.04, 0.06, 0.1, 0.9)

## req: clave del progreso que hace falta ("" = libre, "pronto" = aun no existe)
## hecho: clave del progreso que lo marca como completado
## tipo: historia (capitulos, gema dorada) · caza (criaturas extra, gema cian) · combate (rombo rojo)
## musica: (combates) el tema del duelo, de musica/ (Engine meta "musica_combate"); sin ella, el de siempre
const LUGARES := [
	{"id": "patio", "nombre": "Patio del laboratorio", "tipo": "historia", "cap": "Capítulo 1 · El primer Lightdrog",
	 "lat": 41.4, "lon": 2.2, "escena": "res://caza.tscn", "req": "", "hecho": "capturado",
	 "texto": "Donde empezó todo. El visor de la Dra. Soler ha detectado una señal eléctrica entre las cajas del patio: un Lightdrog salvaje se esconde allí."},
	{"id": "arena", "nombre": "Arena del Puerto", "tipo": "combate", "cap": "Combate",
	 "lat": 40.7, "lon": -74.0, "escena": "res://bestiario.tscn", "req": "capturado", "hecho": "", "musica": "jungla.mp3",
	 "texto": "Una nave abandonada del puerto donde los cazadores ponen a prueba a sus criaturas. Elige en el bestiario con quién combatir y gana chispas."},
	{"id": "arrecife", "nombre": "Arrecife Cristal", "tipo": "historia", "cap": "Capítulo 2 · Aros sobre las olas",
	 "lat": 17.3, "lon": -87.5, "escena": "res://caza_agua.tscn", "req": "capturado", "hecho": "skylance",
	 "texto": "Los pescadores hablan de un pez que vuela sobre las olas y deja aros de luz a su paso. Sumérgete, encuéntralo con el visor… y aguanta su ritmo si quieres capturarlo."},
	{"id": "pozas", "nombre": "Pozas de Marea", "tipo": "caza", "cap": "Bajo las piedras",
	 "lat": 48.4, "lon": -4.6, "escena": "res://caza_isopodo.tscn", "req": "capturado", "hecho": "isopod",
	 "texto": "Cuando baja la marea, las rocas de la costa dejan pozas llenas de vida. Algo con antenas se esconde bajo una de sus piedras… pero si lo asustas, se cierra como una bola."},
	{"id": "cumbre", "nombre": "Cumbre Tormenta", "tipo": "combate", "cap": "Combate",
	 "lat": 28.0, "lon": 86.9, "escena": "", "req": "pronto", "hecho": "",
	 "texto": "Una montaña donde la tormenta nunca se calma. Dicen que allí entrenan los cazadores más fuertes."},
	{"id": "coliseo", "nombre": "Coliseo Relámpago", "tipo": "historia", "cap": "Capítulo 3 · El primer torneo",
	 "lat": 41.9, "lon": 12.5, "escena": "res://bestiario.tscn", "req": "skylance", "hecho": "torneo1", "torneo": true,
	 "texto": "Los cazadores más fuertes se reúnen entre las ruinas del coliseo. Para seguir adelante tendrás que vencer a tres criaturas en su forma Max, una detrás de otra: Isopod Max, Skylance Max y Lightdrog Max. Si pierdes un combate quedas eliminado y tendrás que empezar el torneo desde el principio."},
	{"id": "dunas", "nombre": "Dunas de Ámbar", "tipo": "historia", "cap": "Capítulo 4",
	 "lat": 23.5, "lon": 12.0, "escena": "", "req": "pronto", "hecho": "",
	 "texto": "Un desierto que brilla de noche. La siguiente señal viene de algún lugar bajo la arena…"},
]
const RUTA := ["patio", "arrecife", "coliseo", "dunas"]      # el camino de la historia (se dibuja sobre el planeta)

var progreso: Dictionary = {}
var cam: Camera3D
var luz: DirectionalLight3D
var nubes: MeshInstance3D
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
var _inscripcion: CanvasLayer            # ventana para inscribir tu equipo de 3 Max al torneo
var _ins_opciones: Array = []            # OptionButton por ronda
var _ins_error: Label
var _ins_boton: Button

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
	if Engine.has_meta("torneo"):
		Engine.remove_meta("torneo")              # un torneo a medias no sigue fuera del coliseo
	if Engine.has_meta("torneo_equipo"):
		Engine.remove_meta("torneo_equipo")
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	add_child(load("res://scripts/musica_menu.gd").crear("mapa.mp3", -12.0))
	_cielo()
	_planeta()
	_destinos()
	_ruta()
	_ui()
	# destinos recien desbloqueados: se celebran una vez
	var vistos: Array = progreso.get("lugares_vistos", [])
	for i in pins.size():
		var id: String = LUGARES[i].id
		if pins[i].estado in ["libre", "hecho"] and not vistos.has(id):
			if not vistos.is_empty() or id != "patio":
				_nuevos.append(i)
			vistos.append(id)
	progreso["lugares_vistos"] = vistos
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
	if ini < 0:
		ini = 0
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
			_avisar("La Dra. Soler te espera en el patio del laboratorio")
	if _auto_ir:
		get_tree().create_timer(2.5).timeout.connect(_viajar)


# ---------------------------------------------------------------- escena 3D ----
func _cielo() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sm := ShaderMaterial.new()
	var sh := Shader.new()
	sh.code = """
shader_type sky;
float h(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
void sky() {
	vec3 d = EYEDIR;
	vec3 col = mix(vec3(0.004, 0.008, 0.02), vec3(0.02, 0.03, 0.07), 0.5 + 0.5 * d.y);
	// nebulosa suave
	float n = sin(d.x * 3.1 + d.y * 1.7) * sin(d.z * 2.3 - d.y * 2.9);
	col += vec3(0.05, 0.02, 0.08) * smoothstep(0.2, 1.0, n);
	col += vec3(0.0, 0.03, 0.05) * smoothstep(0.4, 1.0, -n);
	// estrellas
	for (int k = 0; k < 2; k++) {
		float esc = k == 0 ? 180.0 : 420.0;
		vec3 c = floor(d * esc);
		float r = h(c + float(k) * 17.0);
		if (r > 0.985) {
			vec3 f = fract(d * esc) - 0.5;
			float s = smoothstep(0.35, 0.0, length(f)) * (r - 0.985) * 66.0;
			s *= 0.75 + 0.25 * sin(TIME * (1.0 + r * 5.0) + r * 40.0);
			col += vec3(0.85, 0.9, 1.0) * s * (k == 0 ? 1.4 : 0.7);
		}
	}
	COLOR = col;
}
"""
	sm.shader = sh
	sky.sky_material = sm
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#3a4a6a")
	env.ambient_light_energy = 0.7
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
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
vec3 color_de(vec3 d, float h) {
	vec3 col;
	float lat = abs(d.y);
	if (h < 0.0) {
		col = mix(vec3(0.01, 0.05, 0.16), vec3(0.03, 0.2, 0.42), smoothstep(-0.3, -0.03, h));
		col = mix(col, vec3(0.08, 0.55, 0.62), smoothstep(-0.03, 0.0, h) * (1.0 - smoothstep(0.55, 0.75, lat)));
	} else {
		float n = fbm(d * 6.0);
		// clima por latitud: selva en el ecuador, desiertos hacia los 20-30 grados, bosque, tundra
		vec3 selva = vec3(0.12, 0.38, 0.14);
		vec3 prado = vec3(0.3, 0.52, 0.22);
		vec3 desierto = vec3(0.85, 0.72, 0.48);
		vec3 tundra = vec3(0.45, 0.48, 0.38);
		float g = textureLod(tierra, uv_de(d), 0.0).g;
		float lat_r = lat + 0.08 * (fbm(d * 3.0 + vec3(2.0)) - 0.5);          // fronteras de clima irregulares
		float seco = smoothstep(0.14, 0.32, lat_r) * (1.0 - smoothstep(0.48, 0.66, lat_r));
		seco *= smoothstep(0.45, 0.75, n * 0.8 + g * 0.6);                    // mas seco tierra adentro
		col = mix(selva, prado, smoothstep(0.08, 0.45, lat_r));
		col = mix(col, desierto, seco);
		col = mix(col, tundra, smoothstep(0.78, 0.88, lat));
		col = mix(col, vec3(0.83, 0.76, 0.54), 1.0 - smoothstep(0.0, 0.006, h));     // playa
		col = mix(col, vec3(0.42, 0.37, 0.32), smoothstep(0.12, 0.2, h));            // roca
		col = mix(col, vec3(0.93, 0.95, 1.0), smoothstep(0.22, 0.28, h));            // cumbres nevadas
	}
	float hielo = smoothstep(0.9, 0.94, lat + 0.03 * (ruido(d * 12.0) - 0.5));
	if (h > 0.0)
		hielo = max(hielo, smoothstep(0.86, 0.9, lat + 0.03 * (ruido(d * 12.0) - 0.5)));   // Groenlandia, Antartida
	return mix(col, vec3(0.9, 0.95, 1.0), hielo);
}
void vertex() { dir = normalize(VERTEX); }
void fragment() {
	vec3 d = normalize(dir);
	float h = altura(d);
	vec3 col = color_de(d, h);
	ALBEDO = col;
	if (h < 0.0) {
		ROUGHNESS = 0.22; SPECULAR = 0.7;
		float costa = smoothstep(-0.012, 0.0, h);
		EMISSION = vec3(0.0, 0.04, 0.06) + vec3(0.25, 0.5, 0.5) * costa * 0.15;
	} else {
		ROUGHNESS = 0.92; SPECULAR = 0.15;
		// relieve: normal por diferencias de la altura
		vec3 t1 = normalize(cross(d, vec3(0.0, 1.0, 0.001)));
		vec3 t2 = cross(d, t1);
		float e = 0.004;
		float h1 = altura(normalize(d + t1 * e));
		float h2 = altura(normalize(d + t2 * e));
		vec3 n = normalize(d - (t1 * (h1 - h) + t2 * (h2 - h)) / e * 0.06);
		NORMAL = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(n, 0.0)).xyz);
	}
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
	# nubes: una capa algo mas grande que gira despacio
	nubes = MeshInstance3D.new()
	var sn := SphereMesh.new()
	sn.radius = R * 1.018; sn.height = 2 * R * 1.018
	sn.radial_segments = 128; sn.rings = 64
	nubes.mesh = sn
	var shn := Shader.new()
	shn.code = """
shader_type spatial;
render_mode depth_draw_never, cull_back;
varying vec3 dir;
float hash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float ruido(vec3 x) {
	vec3 i = floor(x); vec3 f = fract(x); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
float fbm(vec3 p) { float a = 0.5, s = 0.0; for (int i = 0; i < 5; i++) { s += a * ruido(p); p = p * 2.1 + 3.3; a *= 0.5; } return s; }
void vertex() { dir = normalize(VERTEX); }
void fragment() {
	vec3 d = normalize(dir);
	vec3 q = d * 3.0 + vec3(fbm(d * 2.0 + TIME * 0.01)) * 1.2;
	float n = fbm(q);
	float banda = 0.6 + 0.4 * cos(d.y * 7.0);
	float a = smoothstep(0.55, 0.75, n * banda + 0.05);
	ALBEDO = vec3(1.0);
	ROUGHNESS = 1.0; SPECULAR = 0.0;
	ALPHA = a * 0.85;
}
"""
	var mn := ShaderMaterial.new()
	mn.shader = shn
	nubes.material_override = mn
	add_child(nubes)
	# atmosfera: halo azul en el borde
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
	ALBEDO = vec3(0.3, 0.6, 1.0) * halo;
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
	ALBEDO = vec3(0.35, 0.65, 1.0) * pow(f, 3.0) * 0.9;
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
		var col: Color = {"historia": ORO, "caza": CIAN}.get(l.tipo, ROJO)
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
		if l.tipo != "combate":
			var gm := SphereMesh.new()                       # gema (octaedro)
			gm.radius = 0.13; gm.height = 0.34; gm.radial_segments = 4; gm.rings = 2
			cabeza.mesh = gm
		else:
			var bm := BoxMesh.new()                          # rombo
			bm.size = Vector3(0.17, 0.17, 0.17)
			cabeza.mesh = bm
			cabeza.rotation_degrees = Vector3(45, 0, 45)
		cabeza.position.y = 0.66
		cabeza.material_override = _mat(col, 1.1 if est != "pronto" else 0.2)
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
		et.text = l.nombre + ("  ✓" if est == "hecho" else "")
		if est == "pronto":
			et.text = "???"
		et.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		et.font_size = 30
		et.outline_size = 10
		et.fixed_size = true
		et.pixel_size = 0.0007
		et.render_priority = 10
		et.outline_render_priority = 9
		et.modulate = Color(1, 1, 1, 0.95) if est != "pronto" else Color(1, 1, 1, 0.45)
		et.outline_modulate = Color(0, 0, 0, 0.85)
		et.position.y = 0.98
		et.double_sided = false
		nodo.add_child(et)
		pins.append({"lugar": l, "nodo": nodo, "cabeza": cabeza, "aro": aro, "etiqueta": et, "dir": d, "col": col, "estado": est})


## Camino de la historia: puntitos de luz sobre el planeta (encendidos hasta donde has llegado)
func _ruta() -> void:
	for k in RUTA.size() - 1:
		var a := _pin_id(RUTA[k])
		var b := _pin_id(RUTA[k + 1])
		if a < 0 or b < 0:
			continue
		var on: bool = pins[b].estado in ["libre", "hecho"]
		var da: Vector3 = pins[a].dir
		var db: Vector3 = pins[b].dir
		var ang := da.angle_to(db)
		var n := int(ang / 0.035)
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		var sp := SphereMesh.new()
		sp.radius = 0.035; sp.height = 0.07; sp.radial_segments = 8; sp.rings = 4
		mm.mesh = sp
		mm.instance_count = n
		for i in n:
			var t := (i + 0.5) / n
			var p := da.slerp(db, t).normalized() * (R * 1.006 + sin(t * PI) * 0.35)
			mm.set_instance_transform(i, Transform3D(Basis(), p))
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		mi.material_override = _mat(ORO if on else GRIS, 1.8 if on else 0.15)
		mi.transparency = 0.0 if on else 0.5
		add_child(mi)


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


func _boton_top(ui: Control, texto: String, x0: float, ancho: float, cb: Callable, col := Color(1, 1, 1)) -> Button:
	var b := Button.new()
	b.text = texto
	b.anchor_left = 1; b.anchor_right = 1
	b.offset_left = x0; b.offset_right = x0 + ancho; b.offset_top = 28; b.offset_bottom = 66
	b.add_theme_color_override("font_color", col)
	b.focus_mode = Control.FOCUS_NONE
	b.pressed.connect(cb)
	ui.add_child(b)
	return b


func _ui() -> void:
	var capa := CanvasLayer.new()
	add_child(capa)
	var ui := Control.new()
	ui.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(ui)
	var tit := _lbl(ui, 40, CIAN)
	tit.text = "MAPA DEL MUNDO"
	tit.position = Vector2(36, 22)
	tit.add_theme_color_override("font_outline_color", Color(0, 0.05, 0.1, 0.9))
	tit.add_theme_constant_override("outline_size", 10)
	var sub := _lbl(ui, 17, Color(1, 1, 1, 0.6))
	sub.text = "Elige un destino para avanzar en la historia o para combatir"
	sub.position = Vector2(38, 74)
	# leyenda
	var rt := RichTextLabel.new()
	rt.bbcode_enabled = true
	rt.fit_content = true
	rt.scroll_active = false
	rt.custom_minimum_size = Vector2(520, 24)
	rt.position = Vector2(38, 104)
	rt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	rt.add_theme_font_size_override("normal_font_size", 15)
	rt.text = "[color=#%s]◆ Historia[/color]      [color=#%s]◆ Caza[/color]      [color=#%s]◆ Combate[/color]      [color=#%s]✓ Completado[/color]" % [
		ORO.to_html(false), CIAN.to_html(false), ROJO.to_html(false), VERDE.to_html(false)]
	ui.add_child(rt)
	var ch := _lbl(ui, 22, Color("#ffe27a"))
	ch.text = "✦ %d chispas" % int(progreso.get("chispas", 0))
	ch.anchor_left = 1; ch.anchor_right = 1
	ch.offset_left = -260; ch.offset_right = -36; ch.offset_top = 34
	ch.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	var tiene := bool(progreso.get("capturado", false))
	var base := _boton_top(ui, "⌂  Base", -680, 130, func(): _ir("res://bestiario.tscn"))
	base.tooltip_text = "Tu base: el bestiario con tus criaturas"
	base.disabled = not tiene
	var tienda := _boton_top(ui, "✦  Tienda", -540, 130, func():
		Engine.set_meta("volver_a", "res://mapa.tscn")
		_ir("res://tienda.tscn"), Color("#ffe27a"))
	tienda.disabled = not tiene
	_boton_top(ui, "☰  Menú", -400, 120, func(): _ir("res://menu.tscn"))
	var pista := _lbl(ui, 15, Color(1, 1, 1, 0.45))
	pista.text = "Arrastra para girar el planeta  ·  Rueda para acercar  ·  Clic en un destino  ·  ← → cambiar de destino"
	pista.anchor_top = 1; pista.anchor_bottom = 1
	pista.offset_left = 36; pista.offset_top = -40
	# ficha del destino (derecha)
	panel = PanelContainer.new()
	panel.add_theme_stylebox_override("panel", _estilo(PANEL_BG, 16, Color(CIAN, 0.35), 2))
	panel.anchor_left = 1; panel.anchor_right = 1; panel.anchor_top = 1; panel.anchor_bottom = 1
	panel.offset_left = -520; panel.offset_right = -36; panel.offset_top = -330; panel.offset_bottom = -64
	panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	ui.add_child(panel)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	panel.add_child(v)
	p_tag = _lbl(v, 15, ORO)
	p_nombre = _lbl(v, 32)
	p_texto = _lbl(v, 17, Color(1, 1, 1, 0.8))
	p_texto.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	p_texto.custom_minimum_size.x = 450
	p_estado = _lbl(v, 16, Color(1, 1, 1, 0.6))
	p_boton = Button.new()
	p_boton.custom_minimum_size = Vector2(0, 54)
	p_boton.add_theme_font_size_override("font_size", 22)
	p_boton.focus_mode = Control.FOCUS_NONE
	p_boton.pressed.connect(_viajar)
	v.add_child(p_boton)
	# aviso grande (destino nuevo / primera vez)
	aviso = _lbl(ui, 26, Color("#ffe2a8"))
	aviso.anchor_left = 0.4; aviso.anchor_right = 0.4; aviso.anchor_top = 0.89; aviso.anchor_bottom = 0.89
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
	var tag := _lbl(v, 16, ORO)
	tag.text = "MENSAJE DE IRENE"
	var tit := _lbl(v, 40, CIAN)
	tit.text = "Mapa de operaciones"
	var txt := RichTextLabel.new()
	txt.bbcode_enabled = true
	txt.fit_content = true
	txt.scroll_active = false
	txt.custom_minimum_size = Vector2(740, 0)
	txt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	txt.add_theme_font_size_override("normal_font_size", 19)
	txt.add_theme_font_size_override("bold_font_size", 19)
	txt.text = ("Este es nuestro [b]mapa de operaciones[/b]. Desde aquí seguimos las señales de los Luminimals por todo el planeta y decidimos a dónde ir.\n\n"
		+ "[color=#%s]◆ Dorado:[/color] misiones de la historia. Así avanzamos.\n" % ORO.to_html(false)
		+ "[color=#%s]◆ Cian:[/color] cazas de otras criaturas.\n" % CIAN.to_html(false)
		+ "[color=#%s]◆ Rojo:[/color] combates para ganar chispas.\n\n" % ROJO.to_html(false)
		+ "Arrastra para girar el planeta, usa la rueda para acercarte y pulsa un destino para ver su ficha y viajar. "
		+ "En la [b]Base[/b] te esperan tus criaturas y en la [b]Tienda[/b] puedes gastar las chispas en ataques especiales.")
	v.add_child(txt)
	var meta := _lbl(v, 28, Color("#ffe27a"))
	meta.text = "¡Ve al patio del laboratorio y caza tu primer Luminimal!"
	meta.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	meta.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	meta.custom_minimum_size.x = 740
	var btn := Button.new()
	btn.text = "¡Vamos!"
	btn.custom_minimum_size = Vector2(0, 56)
	btn.add_theme_font_size_override("font_size", 24)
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
	_avisar("La Dra. Soler te espera en el patio del laboratorio")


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
	var que: String = {"historia": "Nueva misión de la historia", "caza": "Nueva zona de caza"}.get(l.tipo, "Nuevo lugar de combate")
	_cn_tag.text = "¡NUEVO DESTINO!  ·  %s  ·  %d/%d" % [que, _revelando + 1, _nuevos.size()]
	_cn_tag.add_theme_color_override("font_color", col)
	_cn_nombre.text = l.nombre
	_cn_texto.text = l.texto
	_cn_boton.text = "Siguiente  ➤" if _revelando < _nuevos.size() - 1 else "¡Entendido!"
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
	_caja_nuevo.offset_left = 36; _caja_nuevo.offset_right = 636
	_caja_nuevo.offset_top = -64; _caja_nuevo.offset_bottom = -64
	_caja_nuevo.grow_vertical = Control.GROW_DIRECTION_BEGIN
	capa.add_child(_caja_nuevo)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	_caja_nuevo.add_child(v)
	_cn_tag = _lbl(v, 15, ORO)
	_cn_nombre = _lbl(v, 32)
	_cn_texto = _lbl(v, 17, Color(1, 1, 1, 0.85))
	_cn_texto.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_cn_texto.custom_minimum_size.x = 560
	_cn_boton = Button.new()
	_cn_boton.custom_minimum_size = Vector2(0, 50)
	_cn_boton.add_theme_font_size_override("font_size", 21)
	_cn_boton.focus_mode = Control.FOCUS_NONE
	_cn_boton.pressed.connect(_revelar_siguiente)
	v.add_child(_cn_boton)


## INSCRIPCION AL TORNEO: eliges que Luminimal Max tuyo pelea cada ronda (sin repetir).
func _abrir_inscripcion() -> void:
	var maxes: Array = DatosCombate.max_disponibles(progreso)
	var rivales: Array = DatosCombate.TORNEO.rivales
	if maxes.size() < rivales.size() or _inscripcion != null:
		return
	_inscripcion = CanvasLayer.new()
	_inscripcion.layer = 6
	add_child(_inscripcion)
	var velo := ColorRect.new()
	velo.set_anchors_preset(Control.PRESET_FULL_RECT)
	velo.color = Color(0, 0, 0, 0.6)
	velo.mouse_filter = Control.MOUSE_FILTER_STOP
	_inscripcion.add_child(velo)
	var centro := CenterContainer.new()
	centro.set_anchors_preset(Control.PRESET_FULL_RECT)
	velo.add_child(centro)
	var caja := PanelContainer.new()
	caja.add_theme_stylebox_override("panel", _estilo(Color(0.04, 0.06, 0.1, 0.97), 18, Color(ORO, 0.7), 2))
	caja.custom_minimum_size = Vector2(720, 0)
	centro.add_child(caja)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	caja.add_child(v)
	var tag := _lbl(v, 16, ORO)
	tag.text = "INSCRIPCIÓN  ·  " + String(DatosCombate.TORNEO.nombre).to_upper()
	var tit := _lbl(v, 34, Color(1, 1, 1))
	tit.text = "Elige tu equipo de 3 Luminimals Max"
	var expl := _lbl(v, 17, Color(1, 1, 1, 0.75))
	expl.text = "Cada ronda la pelea un Luminimal distinto. Si pierdes una ronda quedas eliminado y el torneo vuelve a empezar desde la primera."
	expl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	expl.custom_minimum_size.x = 680
	_ins_opciones.clear()
	for r in rivales.size():
		var fila := HBoxContainer.new()
		fila.add_theme_constant_override("separation", 16)
		v.add_child(fila)
		var info := _lbl(fila, 19)
		info.text = "Ronda %d  ·  rival: %s" % [r + 1, DatosCombate.LUCHADORES[rivales[r].luchador].nombre[-1]]
		info.custom_minimum_size.x = 380
		var op := OptionButton.new()
		op.custom_minimum_size = Vector2(280, 44)
		op.add_theme_font_size_override("font_size", 19)
		op.focus_mode = Control.FOCUS_NONE
		for id in maxes:
			op.add_item(DatosCombate.LUCHADORES[id].nombre[-1])
		op.select(r % maxes.size())                     # al principio, cada uno en una ronda
		op.item_selected.connect(func(_k): _validar_inscripcion())
		fila.add_child(op)
		_ins_opciones.append(op)
	_ins_error = _lbl(v, 16, ROJO)
	var botones := HBoxContainer.new()
	botones.add_theme_constant_override("separation", 14)
	v.add_child(botones)
	var cancelar := Button.new()
	cancelar.text = "Cancelar"
	cancelar.custom_minimum_size = Vector2(200, 52)
	cancelar.add_theme_font_size_override("font_size", 20)
	cancelar.focus_mode = Control.FOCUS_NONE
	cancelar.pressed.connect(_cerrar_inscripcion)
	botones.add_child(cancelar)
	_ins_boton = Button.new()
	_ins_boton.text = "⚔  ¡Inscribirse!"
	_ins_boton.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_ins_boton.custom_minimum_size = Vector2(0, 52)
	_ins_boton.add_theme_font_size_override("font_size", 22)
	_ins_boton.focus_mode = Control.FOCUS_NONE
	_ins_boton.add_theme_stylebox_override("normal", _estilo(Color(ORO, 0.22), 10, ORO, 2))
	_ins_boton.add_theme_stylebox_override("hover", _estilo(Color(ORO, 0.42), 10, ORO, 2))
	_ins_boton.add_theme_stylebox_override("disabled", _estilo(Color(1, 1, 1, 0.05), 10, Color(1, 1, 1, 0.15), 2))
	_ins_boton.pressed.connect(_inscribirse.bind(maxes))
	botones.add_child(_ins_boton)
	_validar_inscripcion()


## El mismo Luminimal no puede pelear dos rondas
func _validar_inscripcion() -> void:
	var usados := {}
	var repetido := false
	for op in _ins_opciones:
		var k: int = op.selected
		repetido = repetido or usados.has(k)
		usados[k] = true
	_ins_error.text = "Un mismo Luminimal no puede luchar en dos rondas" if repetido else ""
	_ins_boton.disabled = repetido


func _inscribirse(maxes: Array) -> void:
	if _ins_boton.disabled:
		return
	var equipo := []
	for op in _ins_opciones:
		equipo.append(maxes[op.selected])
	Engine.set_meta("torneo_equipo", equipo)
	Engine.set_meta("torneo", 0)                         # el combate empieza por la primera ronda
	Engine.set_meta("luchador", equipo[0])
	Engine.set_meta("volver_a", "res://mapa.tscn")
	_cerrar_inscripcion()
	_ir_al_destino(pins[sel], "res://combate.tscn")


func _cerrar_inscripcion() -> void:
	if _inscripcion != null:
		_inscripcion.queue_free()
		_inscripcion = null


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
	var col: Color = p.col
	p_tag.text = {"historia": "HISTORIA  ·  ", "caza": "CAZA  ·  "}.get(l.tipo, "COMBATE") + (l.cap if l.tipo != "combate" else "")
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
			p_estado.text = "Próximamente"
			p_boton.text = "Aún no hay señal aquí"
			p_boton.disabled = true
		"bloqueado":
			p_estado.text = "Bloqueado: primero supera el Capítulo 2 en el Arrecife Cristal" if l.req == "skylance" 				else "Bloqueado: primero captura tu Lightdrog en el patio del laboratorio"
			p_boton.text = "Bloqueado"
			p_boton.disabled = true
		"hecho":
			p_estado.text = "✓ Completado  ·  puedes volver cuando quieras"
			p_boton.text = "↻  Volver a jugarlo"
		_:
			p_estado.text = "Recompensa: chispas" if l.tipo == "combate" else "¡Nueva criatura a la vista!"
			p_boton.text = "⚔  Combatir" if l.tipo == "combate" else "➤  Viajar"
	if l.id == "patio" and p.estado == "libre":
		p_estado.text = "Empieza aquí tu aventura"
	if l.get("torneo", false) and p.estado in ["libre", "hecho"]:
		var n := DatosCombate.max_disponibles(progreso).size()
		var falta := DatosCombate.TORNEO.rivales.size()
		if n < falta:
			p_estado.text = "Para inscribirte necesitas %d Luminimals en forma Max (tienes %d)" % [falta, n]
			p_boton.text = "Inscripción cerrada"
			p_boton.disabled = true
		else:
			p_estado.text = "3 rondas, un Max tuyo en cada una  ·  premio: %d chispas" % int(DatosCombate.TORNEO.premio)
			p_boton.text = "⚔  Inscribirse al torneo"
	panel.modulate.a = 0.0
	create_tween().tween_property(panel, "modulate:a", 1.0, 0.3)


func _viajar() -> void:
	if sel < 0 or _saliendo:
		return
	var p: Dictionary = pins[sel]
	if p.estado in ["pronto", "bloqueado"]:
		return
	var l: Dictionary = p.lugar
	if l.get("torneo", false):
		_abrir_inscripcion()                                     # el torneo se pelea con un equipo de 3 Max
		return
	if l.tipo == "combate":
		Engine.set_meta("elegir_luchador", "res://mapa.tscn")   # antes de pelear, a elegir criatura; luego vuelve al mapa
		if l.has("musica"):
			Engine.set_meta("musica_combate", l.musica)          # la primera batalla, con el tema del menu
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
	nubes.rotation.y += delta * 0.012
	# destinos: la gema gira y flota; el seleccionado late; los nuevos llaman la atencion
	var mouse := get_viewport().get_mouse_position()
	hover = _pin_bajo(mouse)
	for i in pins.size():
		var p: Dictionary = pins[i]
		var cab: MeshInstance3D = p.cabeza
		cab.rotation.y += delta * 1.2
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
		# etiquetas: solo las de la cara visible
		var et: Label3D = p.etiqueta
		var hacia: Vector3 = (cam.global_position - p.nodo.global_position).normalized()
		et.visible = p.dir.dot(hacia) > 0.15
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
	if _inscripcion != null:                            # inscripcion abierta: Escape la cierra
		if event is InputEventKey and event.pressed and (event as InputEventKey).keycode == KEY_ESCAPE:
			_cerrar_inscripcion()
		return
	if _revelando >= 0:                                 # presentando destinos nuevos: Enter o espacio pasan al siguiente
		if event is InputEventKey and event.pressed and not event.echo:
			if (event as InputEventKey).keycode in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE]:
				_revelar_siguiente()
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
		var mm := event as InputEventMouseMotion
		_movido += mm.relative.length()
		_yaw_obj -= mm.relative.x * 0.006
		_pitch_obj = clampf(_pitch_obj + mm.relative.y * 0.006, -1.3, 1.3)
	elif event is InputEventKey and event.pressed and not event.echo:
		var kc := (event as InputEventKey).keycode
		if kc == KEY_RIGHT or kc == KEY_LEFT:
			_seleccionar(posmod(sel + (1 if kc == KEY_RIGHT else -1), pins.size()))
		elif kc == KEY_ENTER or kc == KEY_KP_ENTER:
			_viajar()
		elif kc == KEY_ESCAPE:
			_ir("res://menu.tscn")
