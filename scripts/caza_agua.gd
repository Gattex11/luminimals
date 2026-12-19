extends Node3D
## CAPITULO 2 · ARRECIFE CRISTAL: la caza del SKYLANCE (pez volador), en primera persona por el visor.
##   1. RASTREO bajo el agua: mueves el visor con el raton; la senal sube cuanto mas apuntas al pez invisible
##      (escondido entre las algas). Con senal fuerte el escaneo se llena SOLO mientras le enfoques (si no, baja).
##   2. PERSECUCION · RECORRIDO DE AROS: sale disparado y le sigues por un recorrido. A su paso deja AROS DE LUZ:
##      cruzalos (raton o WASD para moverte) para no quedarte atras. Bajo el agua, entre arcos de roca, y al
##      final salta fuera del agua y PLANEA sobre las olas. Hacen falta MIN_AROS de N_AROS: si no, se escapa y
##      se repite el recorrido.
##   3. CAPTURA: agotado, se queda sobre las olas. Un clic sobre el y se deshace en luz (captura_luz.gd).
## La primera vez, una sola tarjeta al empezar lo explica todo (TUTORIAL); despues la caza no se para.
## Al capturarlo se guarda en el progreso ("skylance": true) y se vuelve al mapa del mundo.
## Pruebas: --autocaza (juega sola) --captura=t1,t2 (capturas/agua_XX.png) --desde=aros (empieza en el recorrido)

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const FiltroPsp := preload("res://scripts/filtro_psp.gd")
const Luchador := preload("res://scripts/luchador.gd")
const CapturaLuz := preload("res://scripts/captura_luz.gd")
const PEZ := "criaturas/propias/skylance_pup.glb"
const PROGRESO := "user://progreso.json"
const CIAN := Color("#7fe8ff")
const ORO := Color("#ffd86b")
const N_AROS := 48                    # recorrido 4 veces mas largo (los aros, igual de seguidos)
const MIN_AROS := 39                  # el 80 %: aros minimos para que se agote (luego se captura solo)
const RADIO_ARO := 1.55
const VEL := 12.5                      # m/s por el recorrido
const VENTAJA := 10.0                  # metros que te saca el pez
const MAX_OFF := 3.8                   # cuanto te puedes apartar de la linea del recorrido
const ALTURA_INI := -8.0
const VEL_EXTRA := 4.5                 # va cada vez mas rapido: al final, VEL + esto
const ARO_FIN := 0.72                  # los aros se encogen: el ultimo mide esto
const R_MEDUSA := 1.15                 # si pasas a menos de esto de una medusa, te pica
## Todo lo que hay que saber, en una sola tarjeta al empezar (la primera vez); luego la caza no se para
const TUTORIAL := "ARRECIFE CRISTAL · CÓMO SE HACE\n\n1 · RASTREO — Mueve el ratón para buscarlo entre las algas. Cuando la señal se ponga VERDE, sigue enfocándolo: el círculo se llena solo.\n\n2 · AROS — Sale disparado y le sigues tú solo. Con el ratón o WASD, pon el punto blanco DENTRO de cada aro de luz que deja. Es un recorrido largo: cruza al menos 39 de los 48 (el 80 %) o se escapará. Ojo: salta fuera del agua, hay aros que SE MUEVEN, cada vez son más pequeños y va más rápido. Esquiva las MEDUSAS: si te pican te frenan.\n\n3 · CAPTURA — Cuando quede agotado sobre las olas, se transforma en luz solo y ¡es tuyo!"

var base_dir := ""
var cam: Camera3D
var env: Environment
var sol: DirectionalLight3D
var agua_mat: ShaderMaterial
var pantalla_mat: ShaderMaterial
var rayos_luz: Array = []
var burbujas: GPUParticles3D
var motas: GPUParticles3D
var salpicon: GPUParticles3D
var cardumenes: Array = []             # {mm, centro, radio, vel, fase, n}
var bicho                              # Luchador (el Skylance salvaje)
var curva: Curve3D
var largo := 0.0
var giro := 0.0                        # hacia donde va el recorrido (angulo en Y)
var fase := "rastreo"                  # rastreo -> aparicion -> cuenta -> aros -> captura -> capturado | huida
var yaw := 0.0
var pitch := -6.0
var escondite := Vector3.ZERO
var senal := 0.0
var escaneo := 0.0
var s := 0.0                           # posicion en el recorrido (m)
var vel := VEL
var off := Vector2.ZERO                # desvio respecto a la linea (x derecha, y arriba)
var off_obj := Vector2.ZERO
var aros: Array = []                   # {s, off, nodo, mat, halo, estado}
var sig_aro := 0
var aciertos := 0
var racha := 0
var captura := 0.0
var _pez_s := 0.0
var _pez_salto := false
var _yo_bajo := true
var _k_agua := 1.0                     # 1 bajo el agua, 0 fuera (suavizado)
var _pulsado := false
var _auto := false
var _desde := ""
var _capturas: Array = []
var _t := 0.0
var _beep_t := 0.0
var _pausa := false
var _tutorial := true
var _vistas: Dictionary = {}
var _al_cerrar: Callable
var _overlay_mats: Array = []
var _overlay_sh: Shader
var _rng := RandomNumberGenerator.new()
var _forcejeo := Vector3.ZERO
var _forcejeo_t := 0.0
var _mira_fin := Vector3.ZERO
var medusas: Array = []                # {s, off, nodo, hecho}: en medio del camino, hay que esquivarlas
var _aturdido := 0.0                   # tras una picadura: un momento sin control
var _dijo_salto := false

# UI
var hud                                # Hud (dibujo del visor)
var titulo: Label
var guia: Label
var doctora: Label
var ayuda: Label
var ayuda_panel: PanelContainer
var tarjeta: PanelContainer
var tarjeta_txt: Label
var tarjeta_btn: Button
var flash: ColorRect
var fundido: ColorRect
var cuenta_lbl: Label
var sfx_beep: AudioStreamPlayer
var sfx_escaneo: AudioStreamPlayer
var sfx_captura: AudioStreamPlayer
var sfx_aro: AudioStreamPlayer
var sfx_fallo: AudioStreamPlayer
var ambiente: AudioStreamPlayer
var musica: AudioStreamPlayer
var _nuevo := false                     # es la primera vez que lo capturas (luego se va a su ficha del catalogo)


# ======================================================================= HUD ====
class Hud extends Control:
	var fase := "rastreo"
	var senal := 0.0
	var escaneo := 0.0
	var punto := Vector2(-999, -999)       # pez en pantalla
	var radio := 90.0
	var captura := 0.0
	var aciertos := 0
	var hechos := 0                        # aros ya pasados (acertados o no)
	var total := 12
	var minimo := 7
	var racha := 0
	var prof := 0.0                        # profundidad (negativa bajo el agua)
	var aro_pantalla := Vector2(-999, -999)
	var aro_detras := false
	var aro_r := 0.0
	var t := 0.0
	const COL := Color(0.5, 0.92, 1.0, 0.85)

	func _draw() -> void:
		var sz := size
		var c := sz * 0.5
		var f := ThemeDB.fallback_font
		var m := 40.0
		var l := 70.0
		for p in [Vector2(m, m), Vector2(sz.x - m, m), Vector2(m, sz.y - m), Vector2(sz.x - m, sz.y - m)]:
			var dx := l if p.x < c.x else -l
			var dy := l if p.y < c.y else -l
			draw_line(p, p + Vector2(dx, 0), COL, 4)
			draw_line(p, p + Vector2(0, dy), COL, 4)
		draw_string_outline(f, Vector2(m + 14, m + 60), {"rastreo": "RASTREO", "aparicion": "CONTACTO",
			"cuenta": "PERSECUCIÓN", "aros": "PERSECUCIÓN", "captura": "CAPTURA", "capturado": "CAPTURADO",
			"huida": "SIN SEÑAL"}.get(fase, ""), HORIZONTAL_ALIGNMENT_LEFT, -1, 52, 8, Color(0, 0, 0, 0.6))
		draw_string(f, Vector2(m + 14, m + 60), {"rastreo": "RASTREO", "aparicion": "CONTACTO",
			"cuenta": "PERSECUCIÓN", "aros": "PERSECUCIÓN", "captura": "CAPTURA", "capturado": "CAPTURADO",
			"huida": "SIN SEÑAL"}.get(fase, ""), HORIZONTAL_ALIGNMENT_LEFT, -1, 52, COL)   # el modo del visor, a 52
		# profundimetro (derecha)
		var txt := ((Ic.ABAJO + "%d m") % int(round(-prof))) if prof < 0.0 else ((Ic.ARRIBA + "%d m") % int(round(prof)))
		draw_string(f, Vector2(sz.x - m - 14 - f.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 52).x, m + 60), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 52,
			COL if prof < 0.0 else Color(1.0, 0.85, 0.5, 0.9))
		match fase:
			"rastreo":
				draw_arc(c, 34, 0, TAU, 48, Color(COL, 0.6), 2)
				for d in [Vector2(1, 0), Vector2(-1, 0), Vector2(0, 1), Vector2(0, -1)]:
					draw_line(c + d * 20, c + d * 50, COL, 2)
				var bx := m + 10.0
				var by := sz.y - m - 20.0
				for i in 10:
					var on := senal * 10.0 > i
					var h := 12.0 + i * 8.0
					var cc := Color(0.4, 1.0, 0.6) if senal > 0.85 else COL
					draw_rect(Rect2(Vector2(bx + i * 16, by - h), Vector2(11, h)), cc if on else Color(COL, 0.15))
				if escaneo > 0.0:
					draw_arc(c, 46, -PI / 2, -PI / 2 + TAU * escaneo, 64, Color(0.4, 1.0, 0.6), 6)
			"aros", "cuenta":
				# tu posicion (el centro del visor es lo que tiene que pasar por el aro)
				draw_arc(c, 16, 0, TAU, 32, Color(1, 1, 1, 0.7), 2)
				draw_circle(c, 3, Color(1, 1, 1, 0.9))
				# marcador del aro siguiente
				if aro_pantalla.x > -900:
					if aro_detras or not Rect2(Vector2(60, 60), sz - Vector2(120, 120)).has_point(aro_pantalla):
						var d: Vector2 = (aro_pantalla - c).normalized() * (-1.0 if aro_detras else 1.0)
						var p: Vector2 = c + d * min(sz.x, sz.y) * 0.38
						var a := d.angle()
						var pts := PackedVector2Array([p + Vector2(18, 0).rotated(a), p + Vector2(-10, 11).rotated(a), p + Vector2(-10, -11).rotated(a)])
						draw_colored_polygon(pts, Color(ORO_UI, 0.85))
					else:
						var lat := 0.5 + 0.5 * sin(t * 8.0)
						draw_arc(aro_pantalla, aro_r + 6 + 4 * lat, 0, TAU, 48, Color(ORO_UI, 0.5), 2)
				# contador de aros
				var tx := (Ic.ARO + " %d / %d") % [aciertos, total]
				var w := f.get_string_size(tx, HORIZONTAL_ALIGNMENT_LEFT, -1, 52).x
				var tp := Vector2(c.x - w * 0.5, m + 56)
				draw_string_outline(f, tp, tx, HORIZONTAL_ALIGNMENT_LEFT, -1, 52, 8, Color(0, 0, 0, 0.7))
				draw_string(f, tp, tx, HORIZONTAL_ALIGNMENT_LEFT, -1, 52, ORO_UI if aciertos >= minimo else Color.WHITE)
				for i in total:
					var pc := Vector2(c.x + (i - (total - 1) * 0.5) * 20, m + 80)
					var col := Color(1, 1, 1, 0.18)
					if i < hechos:
						col = Color(0.3, 0.3, 0.35, 0.6)
					if i < aciertos:
						col = ORO_UI
					draw_circle(pc, 6, col)
					if i == minimo - 1:
						draw_arc(pc, 10, 0, TAU, 20, Color(1, 1, 1, 0.6), 2)
				# el minimo para no perderlo ya lo marca el anillo blanco del punto
				if racha >= 2:
					var rt := "×%d" % racha                          # racha
					var w3 := f.get_string_size(rt, HORIZONTAL_ALIGNMENT_LEFT, -1, 52).x
					draw_string_outline(f, Vector2(c.x - w3 * 0.5, m + 150), rt, HORIZONTAL_ALIGNMENT_LEFT, -1, 52, 8, Color(0, 0, 0, 0.6))
					draw_string(f, Vector2(c.x - w3 * 0.5, m + 150), rt, HORIZONTAL_ALIGNMENT_LEFT, -1, 52, Color(0.5, 1.0, 0.7))
			"captura":
				if punto.x > -900:
					draw_arc(punto, radio, 0, TAU, 64, Color(COL, 0.3), 3)
					draw_arc(punto, radio, -PI / 2, -PI / 2 + TAU * captura, 64, Color(0.4, 1.0, 0.6), 9)

	const ORO_UI := Color("#ffd86b")


# ===================================================================== inicio ====
func _ready() -> void:
	_rng.randomize()
	base_dir = ProjectSettings.globalize_path("res://") if OS.has_feature("editor") \
		else OS.get_executable_path().get_base_dir() + "/"
	for a in OS.get_cmdline_user_args():
		if a == "--autocaza":
			_auto = true
		elif a.begins_with("--captura="):
			for x in a.get_slice("=", 1).split(","):
				_capturas.append(float(x))
		elif a.begins_with("--desde="):
			_desde = a.get_slice("=", 1)
	if FileAccess.file_exists(PROGRESO):
		var dp = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if dp is Dictionary:
			_tutorial = not bool(dp.get("tutorial_agua", false))
	# el escondite: entre las algas, delante de ti en un abanico; el recorrido sale hacia alli
	giro = deg_to_rad(_rng.randf_range(-65.0, 65.0))
	_recorrido()
	_mundo()
	_ui()
	bicho = Luchador.new()
	add_child(bicho)
	bicho.gain_db = -4.0
	bicho.cargar(base_dir.path_join(PEZ))
	bicho.visible = false
	bicho.position = escondite
	_mirar_camara()
	cam.position = Vector3(0, ALTURA_INI, 0)
	yaw = rad_to_deg(giro) + _rng.randf_range(70.0, 110.0) * (1.0 if _rng.randf() < 0.5 else -1.0)
	if _desde == "aros":
		_aparecer()
		return
	_decir("Rastrea la señal con el visor", "Mueve el ratón para mirar alrededor. Cuanto más le apuntes, más fuerte será la señal.")
	_doctora("«Los Skylance son tímidos: se esconden entre las algas del arrecife. Sigue los pitidos.»")
	_ayuda_fase("rastreo")
	_leer("rastreo", func():
		if not _auto:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED)


## Recorrido: una curva suave que sale de donde estas, cruza el arrecife entre rocas y algas, sube, salta
## fuera del agua y sigue planeando sobre las olas. Se construye «de frente» (hacia -Z) y se gira hacia el
## escondite.
func _recorrido() -> void:
	# bajo el agua, en ZIGZAG por el arrecife (5 pasadas de lado a lado con curvas abiertas: ~4 veces mas largo
	# sin salirse del fondo); al final sube, salta fuera del agua y planea sobre las olas hacia el sol
	var loc: Array = [Vector3(0, ALTURA_INI, 0), Vector3(0, -9.0, -10)]
	var carriles := 5
	var x_lado := 105.0
	for k in carriles:
		var z := -28.0 - k * 32.0
		var x0 := 0.0 if k == 0 else (x_lado if k % 2 == 1 else -x_lado)
		var x1 := (x_lado if k % 2 == 0 else -x_lado) if k < carriles - 1 else 0.0
		var n := int(absf(x1 - x0) / 40.0)
		for j in range(0 if k == 0 else 1, n + 1):
			var x := lerpf(x0, x1, float(j) / n)
			var y := -10.5 + 1.0 * sin(j * 1.7 + k)
			if k >= 1 and k <= 3:                              # en tres pasadas, SALTA fuera del agua y vuelve
				if j == n / 2:
					y = 3.2
				elif absi(j - n / 2) == 1:
					y = -4.5
			loc.append(Vector3(x, y, z + 3.0 * sin(j * 1.1 + k * 2.0)))
		if k < carriles - 1:                                   # curva abierta hasta el carril siguiente
			loc.append(Vector3(x1 + signf(x1) * 16.0, -10.0, z - 16.0))
	var zs: float = (loc[loc.size() - 1] as Vector3).z
	for p2 in [Vector3(-1.0, -7.5, zs - 24), Vector3(0.0, -4.2, zs - 44), Vector3(0.0, 2.6, zs - 66),
			Vector3(-6.0, 4.8, zs - 94), Vector3(5.0, 4.2, zs - 124), Vector3(-1.0, 3.2, zs - 154),
			Vector3(0.0, 2.4, zs - 176), Vector3(0.0, 2.2, zs - 188)]:
		loc.append(p2)
	var rot := Basis(Vector3.UP, giro)
	var pts: Array[Vector3] = []
	for p: Vector3 in loc:
		pts.append(rot * p)
	curva = Curve3D.new()
	curva.bake_interval = 0.4
	for i in pts.size():
		var a: Vector3 = pts[max(i - 1, 0)]
		var b: Vector3 = pts[min(i + 1, pts.size() - 1)]
		var tg := (b - a) / 6.0
		curva.add_point(pts[i], -tg, tg)
	largo = curva.get_baked_length()
	escondite = _punto(VENTAJA, Vector2.ZERO)
	# aros: repartidos por el recorrido, a un lado y a otro (el pez pasa por su centro)
	var r0 := _rng.randf() * TAU
	for i in N_AROS:
		var sa := 34.0 + i * (largo - 34.0 - 32.0) / (N_AROS - 1)
		var o := Vector2(sin(i * 1.9 + r0) * 2.2, cos(i * 1.37 + r0) * 1.3)
		var mov := Vector2.ZERO                                 # a partir del 9, la mitad SE MUEVEN
		if i >= 8 and _rng.randf() < 0.5:
			var k := float(i) / (N_AROS - 1)
			mov = Vector2(minf(_rng.randf_range(0.9, 1.7) * (0.6 + 0.6 * k), 3.3 - absf(o.x)), _rng.randf_range(0.3, 0.8))
		var p := _punto(sa, o)
		var suelo := _suelo(p.x, p.z)
		if p.y - RADIO_ARO - mov.y < suelo + 0.8:
			o.y += suelo + 0.8 - (p.y - RADIO_ARO - mov.y)
		aros.append({"s": sa, "off": o, "base": o, "mov": mov, "w": _rng.randf_range(1.2, 2.1), "ph": _rng.randf() * TAU,
			"esc": lerpf(1.0, ARO_FIN, float(i) / (N_AROS - 1)), "estado": ""})


func _marco(ss: float) -> Basis:
	var a := curva.sample_baked(clampf(ss - 0.8, 0.0, largo), true)
	var b := curva.sample_baked(clampf(ss + 0.8, 0.0, largo), true)
	if ss + 0.8 > largo:
		a = curva.sample_baked(largo - 1.6, true)
		b = curva.sample_baked(largo, true)
	var tg := (b - a).normalized()
	var r := tg.cross(Vector3.UP).normalized()
	var u := r.cross(tg).normalized()
	return Basis(r, u, -tg)


func _punto(ss: float, o: Vector2) -> Vector3:
	var bs := _marco(ss)
	return curva.sample_baked(clampf(ss, 0.0, largo), true) + bs.x * o.x + bs.y * o.y


## El fondo (la misma formula que el shader de la arena)
func _suelo(x: float, z: float) -> float:
	return -16.0 + 1.4 * sin(x * 0.045 + 1.3) * cos(z * 0.038) + 0.7 * sin(x * 0.11 + z * 0.09) + 0.35 * sin(x * 0.27 - z * 0.31)


func _ola(x: float, z: float) -> float:
	return 0.22 * sin(x * 0.21 + _t * 1.1) + 0.16 * sin(z * 0.27 - _t * 0.9) + 0.08 * sin((x + z) * 0.6 + _t * 1.7)


func _lejos_del_recorrido(p: Vector3, d: float) -> bool:
	var q := curva.get_closest_point(p)
	return Vector2(q.x - p.x, q.z - p.z).length() > d


# ===================================================================== mundo ====
const RUIDO_GLSL := """
float hash3(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float ruido3(vec3 x) {
	vec3 i = floor(x); vec3 f = fract(x); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash3(i), hash3(i + vec3(1, 0, 0)), f.x), mix(hash3(i + vec3(0, 1, 0)), hash3(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(hash3(i + vec3(0, 0, 1)), hash3(i + vec3(1, 0, 1)), f.x), mix(hash3(i + vec3(0, 1, 1)), hash3(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
float causticas(vec2 p, float t) {
	vec2 q = p * 0.42;
	float c = 0.0;
	for (int i = 0; i < 3; i++) {
		q += vec2(sin(q.y * 1.7 + t * 0.9 + float(i)), cos(q.x * 1.5 - t * 0.8 + float(i) * 1.3)) * 0.55;
		c += abs(sin(q.x + q.y));
	}
	return pow(clamp(1.0 - c / 3.0, 0.0, 1.0), 5.0);
}
"""


func _mundo() -> void:
	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color("#2f4f8f")
	sm.sky_horizon_color = Color("#f2a46a")
	sm.ground_bottom_color = Color("#0a2a3a")
	sm.ground_horizon_color = Color("#d98a5a")
	sm.sun_angle_max = 20.0
	sky.sky_material = sm
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.fog_enabled = true
	env.glow_enabled = true
	env.glow_intensity = 0.7
	env.glow_bloom = 0.05
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	# sol de tarde, al fondo del recorrido (al salir del agua lo tienes delante)
	sol = DirectionalLight3D.new()
	sol.light_color = Color("#ffd9a8")
	sol.light_energy = 1.3
	sol.shadow_enabled = true
	sol.directional_shadow_max_distance = 70.0
	add_child(sol)
	var adelante := Basis(Vector3.UP, giro) * Vector3(0, 0, -1)
	sol.basis = Basis.looking_at((-adelante + Vector3(0, -0.42, 0)).normalized(), Vector3.UP)
	cam = Camera3D.new()
	cam.fov = 68
	cam.far = 600.0
	add_child(cam)
	cam.current = true
	_fondo()
	_superficie()
	_rocas()
	_corales()
	_algas()
	_luz_bajo_agua()
	_particulas()
	_peces()
	_islas()
	_aros()


func _fondo() -> void:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(700, 700)
	pm.subdivide_width = 260; pm.subdivide_depth = 260
	mi.mesh = pm
	var sh := Shader.new()
	sh.code = "shader_type spatial;\n" + RUIDO_GLSL + """
varying vec3 wp;
float alt(vec2 p) { return -16.0 + 1.4 * sin(p.x * 0.045 + 1.3) * cos(p.y * 0.038) + 0.7 * sin(p.x * 0.11 + p.y * 0.09) + 0.35 * sin(p.x * 0.27 - p.y * 0.31); }
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX.y = alt(w.xz);
	float e = 0.6;
	float hx = alt(w.xz + vec2(e, 0.0)) - alt(w.xz - vec2(e, 0.0));
	float hz = alt(w.xz + vec2(0.0, e)) - alt(w.xz - vec2(0.0, e));
	NORMAL = normalize(vec3(-hx, 2.0 * e, -hz));
	wp = vec3(w.x, VERTEX.y, w.z);
}
void fragment() {
	float n = ruido3(wp * 0.35) * 0.6 + ruido3(wp * 1.7) * 0.4;
	float ondas = 0.5 + 0.5 * sin(dot(wp.xz, vec2(0.8, 0.5)) * 2.2 + n * 6.0);
	vec3 arena = mix(vec3(0.74, 0.66, 0.5), vec3(0.86, 0.8, 0.64), n);
	arena *= 0.9 + 0.12 * ondas;
	arena = mix(arena, vec3(0.35, 0.45, 0.3), smoothstep(0.62, 0.8, ruido3(wp * 0.08)) * 0.5);   // manchas de alga
	ALBEDO = arena;
	ROUGHNESS = 0.95;
	EMISSION = vec3(0.55, 0.9, 1.0) * causticas(wp.xz, TIME) * 0.5;
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	mi.material_override = m
	mi.extra_cull_margin = 40.0
	add_child(mi)


func _superficie() -> void:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(900, 900)
	pm.subdivide_width = 300; pm.subdivide_depth = 300
	mi.mesh = pm
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode cull_disabled, depth_draw_always;
uniform float tiempo = 0.0;
varying vec3 wp;
float ola(vec2 p, float t) { return 0.22 * sin(p.x * 0.21 + t * 1.1) + 0.16 * sin(p.y * 0.27 - t * 0.9) + 0.08 * sin((p.x + p.y) * 0.6 + t * 1.7); }
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX.y += ola(w.xz, tiempo);
	float e = 0.4;
	float hx = ola(w.xz + vec2(e, 0.0), tiempo) - ola(w.xz - vec2(e, 0.0), tiempo);
	float hz = ola(w.xz + vec2(0.0, e), tiempo) - ola(w.xz - vec2(0.0, e), tiempo);
	NORMAL = normalize(vec3(-hx, 2.0 * e, -hz));
	wp = w;
}
void fragment() {
	float rizo = sin(wp.x * 1.3 + TIME * 2.0) * sin(wp.z * 1.1 - TIME * 1.6);
	if (FRONT_FACING) {
		// desde arriba: mar profundo con reflejos del cielo de tarde
		float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
		ALBEDO = mix(vec3(0.005, 0.07, 0.12), vec3(0.45, 0.3, 0.32), fres * 0.45);
		ROUGHNESS = 0.12;
		SPECULAR = 0.9;
		EMISSION = vec3(0.0, 0.025, 0.04) + vec3(1.0, 0.8, 0.6) * smoothstep(0.92, 1.0, rizo) * 0.1;
		ALPHA = 0.94;
	} else {
		// desde abajo: el techo de agua brilla con la luz del sol
		NORMAL = -NORMAL;
		float b = 0.55 + 0.45 * rizo;
		ALBEDO = vec3(0.0);
		EMISSION = mix(vec3(0.12, 0.42, 0.5), vec3(0.6, 0.95, 1.0), b * b) * 1.1;
		ALPHA = 0.88;
	}
}
"""
	agua_mat = ShaderMaterial.new()
	agua_mat.shader = sh
	mi.material_override = agua_mat
	mi.extra_cull_margin = 4.0
	add_child(mi)


func _material_roca() -> ShaderMaterial:
	var sh := Shader.new()
	sh.code = "shader_type spatial;\n" + RUIDO_GLSL + """
varying vec3 wp;
varying vec3 wn;
void vertex() {
	vec3 d = normalize(VERTEX);
	float n = ruido3(d * 2.5 + MODEL_MATRIX[3].xyz) * 0.35 + ruido3(d * 6.0 + MODEL_MATRIX[3].xyz) * 0.15;
	VERTEX += NORMAL * (n - 0.25);
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}
void fragment() {
	float n = ruido3(wp * 0.9) * 0.6 + ruido3(wp * 3.1) * 0.4;
	vec3 roca = mix(vec3(0.24, 0.22, 0.3), vec3(0.42, 0.38, 0.44), n);
	float arriba = smoothstep(0.35, 0.8, wn.y + (n - 0.5) * 0.4);
	vec3 musgo = mix(vec3(0.12, 0.38, 0.32), vec3(0.3, 0.55, 0.3), n);
	ALBEDO = mix(roca, musgo, arriba * step(wp.y, 0.0));
	ROUGHNESS = 0.9;
	EMISSION = vec3(0.55, 0.9, 1.0) * causticas(wp.xz, TIME) * 0.25 * arriba * step(wp.y, 0.0);
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	return m


func _roca(pos: Vector3, esc: Vector3, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var sp := SphereMesh.new()
	sp.radial_segments = 28; sp.rings = 14
	mi.mesh = sp
	mi.material_override = mat
	mi.position = pos
	mi.scale = esc
	mi.rotation.y = _rng.randf() * TAU
	add_child(mi)
	return mi


func _rocas() -> void:
	var mat := _material_roca()
	var n := 0
	var intentos := 0
	while n < 90 and intentos < 1200:
		intentos += 1
		var p := Vector3(_rng.randf_range(-170, 170), 0, _rng.randf_range(-170, 170))
		if not _lejos_del_recorrido(p, 7.5):
			continue
		var r := _rng.randf_range(1.2, 4.5)
		p.y = _suelo(p.x, p.z)
		_roca(p, Vector3(r * _rng.randf_range(0.8, 1.5), r * _rng.randf_range(0.5, 1.1), r * _rng.randf_range(0.8, 1.4)), mat)
		n += 1
	# arcos de roca alrededor de algunos aros de debajo del agua (el pez pasa por dentro)
	var tm := TorusMesh.new()
	tm.inner_radius = 3.2; tm.outer_radius = 5.0; tm.rings = 40; tm.ring_segments = 16
	for i in aros.size():
		var a: Dictionary = aros[i]
		var c := _punto(a.s, a.off)
		if i % 2 == 1 and c.y < -6.0:
			var arco := MeshInstance3D.new()
			arco.mesh = tm
			arco.material_override = mat
			var bs := _marco(a.s)
			arco.basis = Basis(bs.x, -bs.z, bs.y) * Basis.from_scale(Vector3(1.0, 1.0, 0.75))
			arco.position = c
			add_child(arco)
			# patas hasta el fondo
			for lado in [-1.0, 1.0]:
				var pie: Vector3 = c + bs.x * 4.1 * lado
				var fondo := _suelo(pie.x, pie.z)
				var alto := maxf(pie.y - fondo, 0.5)
				_roca(Vector3(pie.x, fondo + alto * 0.35, pie.z), Vector3(1.7, alto * 0.6, 1.7), mat)
	# la roca del escondite
	var e := escondite
	_roca(Vector3(e.x, _suelo(e.x, e.z) + 0.5, e.z) + Basis(Vector3.UP, giro) * Vector3(0, 0, -2.5), Vector3(3.0, 2.6, 2.4), mat)


func _corales() -> void:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
varying vec3 col;
void vertex() { col = INSTANCE_CUSTOM.rgb; VERTEX.x += sin(TIME * 1.3 + MODEL_MATRIX[3].x) * 0.03 * (VERTEX.y + 0.5); }
void fragment() {
	ALBEDO = col;
	ROUGHNESS = 0.6;
	EMISSION = col * 0.18;
	RIM = 0.4; RIM_TINT = 0.6;
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = sh
	var paleta := [Color("#ff6fa8"), Color("#ff9a3c"), Color("#a46bff"), Color("#ffd84a"), Color("#3fe0c5"), Color("#ff4d5e"), Color("#7ec8ff")]
	var ramas: Array = []        # [Transform3D, Color]
	var bolas: Array = []
	var centros: Array[Vector3] = []
	for k in 70:
		var c := Vector3(_rng.randf_range(-120, 120), 0, _rng.randf_range(-120, 120))
		if k < 8:                                      # unos cuantos alrededor del escondite
			c = escondite + Vector3(_rng.randf_range(-7, 7), 0, _rng.randf_range(-7, 7))
		if not _lejos_del_recorrido(c, 4.5):
			continue
		c.y = _suelo(c.x, c.z)
		centros.append(c)
		var col: Color = paleta[_rng.randi() % paleta.size()]
		for j in _rng.randi_range(6, 13):
			var h := _rng.randf_range(0.7, 2.2)
			var rr := _rng.randf_range(0.07, 0.15)
			var b := Basis(Vector3.UP, _rng.randf() * TAU) * Basis(Vector3.RIGHT, _rng.randf_range(-0.6, 0.6))
			b = b * Basis.from_scale(Vector3(rr / 0.5, h / 2.0, rr / 0.5))
			var p := c + Vector3(_rng.randf_range(-0.9, 0.9), 0, _rng.randf_range(-0.9, 0.9))
			p += b * Vector3(0, 1.0, 0)
			ramas.append([Transform3D(b, p), col.lightened(_rng.randf_range(-0.1, 0.2))])
		for j in _rng.randi_range(1, 4):
			var r := _rng.randf_range(0.3, 0.8)
			var plano := _rng.randf() < 0.4                # abanico (plano) o coral cerebro (bola aplastada)
			var esc := Vector3(r * 1.4, r * 1.3, r * 0.12) if plano else Vector3(r, r * 0.65, r)
			var b2 := Basis(Vector3.UP, _rng.randf() * TAU) * Basis.from_scale(esc)
			var p2 := c + Vector3(_rng.randf_range(-1.2, 1.2), esc.y * 0.7, _rng.randf_range(-1.2, 1.2))
			bolas.append([Transform3D(b2, p2), paleta[_rng.randi() % paleta.size()]])
	for lista in [ramas, bolas]:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_custom_data = true
		if lista == ramas:
			var cap := CapsuleMesh.new()
			cap.radius = 0.5; cap.height = 2.0; cap.radial_segments = 10; cap.rings = 4
			mm.mesh = cap
		else:
			var sp := SphereMesh.new()
			sp.radius = 1.0; sp.height = 2.0; sp.radial_segments = 16; sp.rings = 8
			mm.mesh = sp
		mm.instance_count = lista.size()
		for i in lista.size():
			mm.set_instance_transform(i, lista[i][0])
			var cc: Color = lista[i][1]
			mm.set_instance_custom_data(i, cc)
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		mmi.material_override = mat
		add_child(mmi)


func _algas() -> void:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode cull_disabled;
varying float alto;
void vertex() {
	alto = VERTEX.y + 0.5;
	vec3 base = MODEL_MATRIX[3].xyz;
	float f = alto * alto;
	VERTEX.x += sin(TIME * 0.9 + base.x * 0.3 + alto * 3.0) * f * 0.5 / max(length(MODEL_MATRIX[0].xyz), 0.01);
	VERTEX.z += cos(TIME * 0.7 + base.z * 0.3 + alto * 2.0) * f * 0.35 / max(length(MODEL_MATRIX[2].xyz), 0.01);
}
void fragment() {
	ALBEDO = mix(vec3(0.12, 0.28, 0.1), vec3(0.45, 0.6, 0.18), alto);
	ROUGHNESS = 0.7;
	BACKLIGHT = vec3(0.2, 0.4, 0.1);
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = sh
	var bm := BoxMesh.new()
	bm.size = Vector3(1.0, 1.0, 1.0)
	bm.subdivide_height = 12
	var lista: Array[Transform3D] = []
	var hacia_cam := (Vector3(0, ALTURA_INI, 0) - escondite)
	hacia_cam.y = 0
	hacia_cam = hacia_cam.normalized()
	var intentos := 0
	while lista.size() < 520 and intentos < 6000:
		intentos += 1
		var p: Vector3
		if lista.size() < 110:
			# bosque de algas alrededor del escondite, abierto hacia donde estas tu
			var a := _rng.randf() * TAU
			var r := _rng.randf_range(2.2, 9.0)
			p = escondite + Vector3(cos(a) * r, 0, sin(a) * r)
			var dd := p - escondite
			dd.y = 0
			if dd.normalized().dot(hacia_cam) > 0.55:
				continue
		else:
			p = Vector3(_rng.randf_range(-140, 140), 0, _rng.randf_range(-140, 140))
			if not _lejos_del_recorrido(p, 4.0):
				continue
		p.y = _suelo(p.x, p.z)
		var h := _rng.randf_range(3.5, 9.5)
		var w := _rng.randf_range(0.25, 0.45)
		var b := Basis(Vector3.UP, _rng.randf() * TAU) * Basis.from_scale(Vector3(w, h, 0.03))
		lista.append(Transform3D(b, p + Vector3(0, h * 0.5, 0)))
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = bm
	mm.instance_count = lista.size()
	for i in lista.size():
		mm.set_instance_transform(i, lista[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.material_override = mat
	add_child(mmi)


## Haces de luz que bajan desde la superficie (solo se ven bajo el agua)
func _luz_bajo_agua() -> void:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled;
uniform float k = 1.0;
void fragment() {
	float borde = pow(abs(dot(NORMAL, VIEW)), 2.0);
	float abajo = smoothstep(0.0, 0.6, UV.y) * (1.0 - smoothstep(0.85, 1.0, UV.y));
	float parpadeo = 0.7 + 0.3 * sin(TIME * 0.8 + UV.x * 12.0);
	ALBEDO = vec3(0.55, 0.9, 1.0) * borde * abajo * 0.055 * parpadeo * k;
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = sh
	var cm := CylinderMesh.new()
	cm.top_radius = 1.2; cm.bottom_radius = 3.0; cm.height = 26.0; cm.cap_top = false; cm.cap_bottom = false
	var dl := -sol.global_transform.basis.z          # hacia donde va la luz
	for i in 22:
		var sa := _rng.randf_range(0.0, 170.0)
		var c := _punto(sa, Vector2(_rng.randf_range(-14, 14), 0))
		var mi := MeshInstance3D.new()
		mi.mesh = cm
		mi.material_override = mat
		var y_axis := -dl.normalized()
		var x_axis := y_axis.cross(Vector3.FORWARD).normalized()
		mi.basis = Basis(x_axis, y_axis, x_axis.cross(y_axis))
		mi.position = Vector3(c.x, -13.0, c.z) + y_axis * 13.0
		add_child(mi)
		rayos_luz.append(mi)


func _particulas() -> void:
	# burbujas que suben alrededor de la camara
	burbujas = GPUParticles3D.new()
	burbujas.amount = 90
	burbujas.lifetime = 5.0
	burbujas.local_coords = false
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(9, 4, 9)
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 12.0
	pm.initial_velocity_min = 0.6; pm.initial_velocity_max = 1.4
	pm.gravity = Vector3(0, 0.5, 0)
	pm.turbulence_enabled = true
	pm.turbulence_noise_strength = 0.6
	pm.scale_min = 0.4; pm.scale_max = 1.3
	burbujas.process_material = pm
	var sp := SphereMesh.new()
	sp.radius = 0.04; sp.height = 0.08; sp.radial_segments = 8; sp.rings = 4
	var bmat := StandardMaterial3D.new()
	bmat.albedo_color = Color(0.8, 0.95, 1.0, 0.45)
	bmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	bmat.emission_enabled = true
	bmat.emission = Color(0.6, 0.9, 1.0)
	bmat.emission_energy_multiplier = 0.6
	bmat.rim_enabled = true
	bmat.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_ALPHA   # las que pasan pegadas al visor, invisibles
	bmat.distance_fade_min_distance = 0.6
	bmat.distance_fade_max_distance = 2.5
	sp.material = bmat
	burbujas.draw_pass_1 = sp
	burbujas.visibility_aabb = AABB(Vector3(-15, -15, -15), Vector3(30, 30, 30))
	add_child(burbujas)
	# motas (plancton) flotando
	motas = GPUParticles3D.new()
	motas.amount = 260
	motas.lifetime = 8.0
	motas.local_coords = false
	var pm2 := ParticleProcessMaterial.new()
	pm2.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm2.emission_box_extents = Vector3(14, 8, 14)
	pm2.gravity = Vector3(0, -0.02, 0)
	pm2.initial_velocity_min = 0.0; pm2.initial_velocity_max = 0.15
	pm2.spread = 180.0
	pm2.turbulence_enabled = true
	pm2.turbulence_noise_strength = 0.3
	motas.process_material = pm2
	var q := QuadMesh.new()
	q.size = Vector2(0.035, 0.035)
	var qm := StandardMaterial3D.new()
	qm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	qm.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	qm.albedo_color = Color(0.75, 0.95, 1.0, 0.5)
	qm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	qm.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_ALPHA
	qm.distance_fade_min_distance = 0.3
	qm.distance_fade_max_distance = 1.5
	q.material = qm
	motas.draw_pass_1 = q
	motas.visibility_aabb = AABB(Vector3(-20, -20, -20), Vector3(40, 40, 40))
	add_child(motas)
	# salpicon (al cruzar la superficie)
	salpicon = GPUParticles3D.new()
	salpicon.amount = 140
	salpicon.lifetime = 1.4
	salpicon.one_shot = true
	salpicon.explosiveness = 0.95
	salpicon.emitting = false
	var pm3 := ParticleProcessMaterial.new()
	pm3.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	pm3.emission_sphere_radius = 0.8
	pm3.direction = Vector3(0, 1, 0)
	pm3.spread = 50.0
	pm3.initial_velocity_min = 3.0; pm3.initial_velocity_max = 8.0
	pm3.gravity = Vector3(0, -9.8, 0)
	pm3.scale_min = 0.5; pm3.scale_max = 1.6
	salpicon.process_material = pm3
	var sp3 := SphereMesh.new()
	sp3.radius = 0.06; sp3.height = 0.12; sp3.radial_segments = 6; sp3.rings = 3
	var smat := StandardMaterial3D.new()
	smat.albedo_color = Color(0.9, 0.97, 1.0, 0.8)
	smat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	smat.emission_enabled = true
	smat.emission = Color(0.7, 0.9, 1.0)
	smat.emission_energy_multiplier = 0.8
	sp3.material = smat
	salpicon.draw_pass_1 = sp3
	salpicon.visibility_aabb = AABB(Vector3(-10, -10, -10), Vector3(20, 20, 20))
	add_child(salpicon)


## Cardumenes de pececillos que dan vueltas (se mueven desde _process)
func _peces() -> void:
	var sp := SphereMesh.new()
	sp.radius = 0.5; sp.height = 1.0; sp.radial_segments = 8; sp.rings = 4
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.metallic = 0.6
	mat.roughness = 0.3
	sp.material = mat
	var cols := [Color("#ffd84a"), Color("#9fe6ff"), Color("#ff9a7a"), Color("#c6b5ff")]
	for k in 6:
		var sa := 20.0 + k * 28.0
		var c := _punto(sa, Vector2(_rng.randf_range(-10, 10), _rng.randf_range(-1, 2)))
		c += _marco(sa).x * (9.0 if k % 2 == 0 else -9.0)
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.mesh = sp
		var n := 26
		mm.instance_count = n
		var col: Color = cols[k % cols.size()]
		for i in n:
			mm.set_instance_color(i, col.lightened(_rng.randf_range(-0.15, 0.15)))
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		add_child(mmi)
		var sem: Array = []
		for i in n:
			sem.append(Vector3(_rng.randf_range(-1.6, 1.6), _rng.randf_range(-0.8, 0.8), _rng.randf_range(0, TAU)))
		cardumenes.append({"mm": mm, "centro": c, "radio": _rng.randf_range(3.0, 5.0), "vel": _rng.randf_range(0.25, 0.45) * (1 if k % 2 == 0 else -1), "sem": sem, "n": n})


## Islotes a lo lejos (se ven al salir del agua)
func _islas() -> void:
	var sh := Shader.new()
	sh.code = "shader_type spatial;\n" + RUIDO_GLSL + """
varying vec3 wp;
varying vec3 wn;
void vertex() {
	vec3 d = normalize(VERTEX);
	VERTEX += NORMAL * (ruido3(d * 3.0 + MODEL_MATRIX[3].xyz * 0.01) * 0.3 - 0.15);
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}
void fragment() {
	float n = ruido3(wp * 0.15);
	vec3 roca = mix(vec3(0.35, 0.3, 0.3), vec3(0.55, 0.47, 0.4), n);
	vec3 verde = mix(vec3(0.16, 0.35, 0.14), vec3(0.3, 0.5, 0.2), n);
	float arriba = smoothstep(0.45, 0.75, wn.y) * smoothstep(1.5, 4.0, wp.y);
	vec3 c = mix(roca, verde, arriba);
	c = mix(vec3(0.85, 0.75, 0.55), c, smoothstep(0.3, 1.6, wp.y));     // playa
	ALBEDO = c;
	ROUGHNESS = 0.95;
}
"""
	var mi_mat := ShaderMaterial.new()
	mi_mat.shader = sh
	var rot := Basis(Vector3.UP, giro)
	for d in [[Vector3(-70, 0, -260), Vector3(40, 18, 30)], [Vector3(90, 0, -330), Vector3(55, 26, 40)],
			[Vector3(-160, 0, -380), Vector3(70, 22, 50)], [Vector3(30, 0, -420), Vector3(30, 40, 30)],
			[Vector3(180, 0, -200), Vector3(35, 14, 30)], [Vector3(-40, 0, -340), Vector3(10, 22, 10)]]:
		var mi := MeshInstance3D.new()
		var sp := SphereMesh.new()
		sp.radial_segments = 48; sp.rings = 24
		mi.mesh = sp
		mi.material_override = mi_mat
		mi.position = rot * d[0] + Vector3(0, -2.0, 0)
		mi.scale = d[1]
		add_child(mi)


func _aros() -> void:
	var tm := TorusMesh.new()
	tm.inner_radius = RADIO_ARO - 0.12; tm.outer_radius = RADIO_ARO + 0.12; tm.rings = 64; tm.ring_segments = 12
	var disco := QuadMesh.new()
	disco.size = Vector2(RADIO_ARO * 2.6, RADIO_ARO * 2.6)
	var shd := Shader.new()
	shd.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled;
uniform vec4 color : source_color = vec4(1.0, 0.85, 0.4, 1.0);
uniform float k = 0.3;
void fragment() {
	float r = length(UV - 0.5) * 2.0 * 1.3;
	float anillo = exp(-pow((r - 1.0) * 6.0, 2.0)) + 0.18 * smoothstep(1.0, 0.0, r);
	ALBEDO = color.rgb * anillo * k;
}
"""
	for a in aros:
		var nodo := Node3D.new()
		add_child(nodo)
		var bs := _marco(a.s)
		nodo.basis = Basis(bs.x, -bs.z, bs.y)          # el eje del toro (Y) a lo largo del recorrido
		nodo.position = _punto(a.s, a.off)
		nodo.scale = Vector3.ONE * float(a.esc)
		var mi := MeshInstance3D.new()
		mi.mesh = tm
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(0.4, 0.5, 0.6, 0.5)
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.emission_enabled = true
		m.emission = CIAN
		m.emission_energy_multiplier = 0.35
		mi.material_override = m
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		nodo.add_child(mi)
		var halo := MeshInstance3D.new()
		halo.mesh = disco
		halo.rotation_degrees.x = 90                   # el quad mira por su Z: lo pongo mirando a lo largo del recorrido
		var hm := ShaderMaterial.new()
		hm.shader = shd
		hm.set_shader_parameter("color", CIAN)
		hm.set_shader_parameter("k", 0.25)
		halo.material_override = hm
		nodo.add_child(halo)
		a["nodo"] = nodo
		a["mat"] = m
		a["halo"] = hm
	_medusas()


## MEDUSAS: en medio del camino entre dos aros (justo por donde irias), bajo el agua. Hay que apartarse
func _medusas() -> void:
	var cuerpo := SphereMesh.new()
	cuerpo.radius = 0.55; cuerpo.height = 0.7; cuerpo.is_hemisphere = true
	var hilo := CylinderMesh.new()
	hilo.top_radius = 0.03; hilo.bottom_radius = 0.01; hilo.height = 0.9
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(1.0, 0.45, 0.85, 0.55)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.emission_enabled = true
	m.emission = Color("#ff5fd2")
	m.emission_energy_multiplier = 1.6
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	for i in range(6, aros.size() - 1):
		if _rng.randf() > 0.55:
			continue
		var a: Dictionary = aros[i]
		var b: Dictionary = aros[i + 1]
		var sm: float = (float(a.s) + float(b.s)) * 0.5
		var o: Vector2 = ((a.base as Vector2) + (b.base as Vector2)) * 0.5 + Vector2(_rng.randf_range(-0.4, 0.4), _rng.randf_range(-0.3, 0.3))
		var p := _punto(sm, o)
		if p.y > -1.6 or p.y - 0.6 < _suelo(p.x, p.z) + 0.5:
			continue                                          # (solo bajo el agua y sin meterse en el fondo)
		var nodo := Node3D.new()
		add_child(nodo)
		nodo.position = p
		var c := MeshInstance3D.new()
		c.mesh = cuerpo
		c.material_override = m
		c.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		nodo.add_child(c)
		for t in 5:
			var h := MeshInstance3D.new()
			h.mesh = hilo
			h.material_override = m
			var ang := TAU * t / 5.0
			h.position = Vector3(cos(ang) * 0.3, -0.45, sin(ang) * 0.3)
			h.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			nodo.add_child(h)
		medusas.append({"s": sm, "off": o, "nodo": nodo, "p": p, "hecho": false})


# ======================================================================== UI ====
func _ui() -> void:
	var capa := CanvasLayer.new()
	add_child(capa)
	# efecto bajo el agua: ondulacion, tinte y vineta del visor
	var pant := ColorRect.new()
	pant.set_anchors_preset(Control.PRESET_FULL_RECT)
	pant.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var sh := Shader.new()
	sh.code = """
shader_type canvas_item;
uniform sampler2D pantalla : hint_screen_texture, filter_linear_mipmap;
uniform float k = 1.0;
uniform float tiempo = 0.0;
uniform float gotas = 0.0;
float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void fragment() {
	vec2 uv = SCREEN_UV;
	uv += k * 0.0022 * vec2(sin(uv.y * 38.0 + tiempo * 2.0), cos(uv.x * 31.0 + tiempo * 1.6));
	// gotas en el cristal del visor al salir del agua
	vec2 g = floor(uv * vec2(24.0, 14.0));
	vec2 f = fract(uv * vec2(24.0, 14.0)) - 0.5;
	float r = h(g);
	float gota = smoothstep(0.32, 0.1, length(f + vec2(0.0, -fract(tiempo * 0.3 + r) * 0.4))) * step(0.7, r) * gotas;
	uv += f * gota * 0.03;
	vec3 c = textureLod(pantalla, uv, gota * 2.0).rgb;
	c = mix(c, c * vec3(0.72, 0.95, 1.05) + vec3(0.0, 0.015, 0.025), k * 0.5);
	vec2 d = SCREEN_UV - 0.5;
	float vig = smoothstep(0.35, 0.9, length(d * vec2(1.6, 1.0)));
	c *= 1.0 - vig * (0.35 + 0.25 * k);
	float lineas = 0.5 + 0.5 * sin(SCREEN_UV.y * 700.0 + tiempo * 8.0);
	c += vec3(0.02, 0.05, 0.06) * lineas * 0.4;
	COLOR = vec4(c, 1.0);
}
"""
	pantalla_mat = ShaderMaterial.new()
	pantalla_mat.shader = sh
	pant.material = pantalla_mat
	capa.add_child(pant)
	hud = Hud.new()
	hud.set_anchors_preset(Control.PRESET_FULL_RECT)
	hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hud.total = N_AROS
	hud.minimo = MIN_AROS
	capa.add_child(hud)
	titulo = _label(capa, 0.2, 64, CIAN)
	guia = _label(capa, 0.2, 20, Color(1, 1, 1, 0.85))
	guia.add_to_group("ayuda")                    # la explicacion de cada fase, en la ayuda (F1)
	guia.visible = FiltroPsp.en_ayuda(self)
	guia.offset_top = 56
	doctora = _label(capa, 0.86, 20, Color("#ffe2a8"))
	doctora.add_to_group("ayuda")                 # la radio de la Dra. Soler, en la ayuda (F1)
	doctora.visible = FiltroPsp.en_ayuda(self)
	cuenta_lbl = _label(capa, 0.42, 110, Color.WHITE)
	cuenta_lbl.modulate.a = 0.0
	ayuda_panel = PanelContainer.new()
	ayuda_panel.anchor_left = 1; ayuda_panel.anchor_right = 1; ayuda_panel.anchor_top = 0.5; ayuda_panel.anchor_bottom = 0.5
	ayuda_panel.offset_left = -470; ayuda_panel.offset_right = -60; ayuda_panel.offset_top = -40
	ayuda_panel.grow_vertical = Control.GROW_DIRECTION_BOTH
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.02, 0.06, 0.1, 0.72)
	sb.border_color = Color(CIAN, 0.5)
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(10)
	sb.set_content_margin_all(16)
	ayuda_panel.add_theme_stylebox_override("panel", sb)
	ayuda = Label.new()
	ayuda.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	ayuda.custom_minimum_size.x = 370
	ayuda.add_theme_font_size_override("font_size", 17)
	ayuda.add_theme_constant_override("line_spacing", 6)
	ayuda_panel.add_child(ayuda)
	capa.add_child(ayuda_panel)
	# tarjeta de tutorial (la primera vez)
	tarjeta = PanelContainer.new()
	tarjeta.set_anchors_preset(Control.PRESET_CENTER)
	tarjeta.grow_horizontal = Control.GROW_DIRECTION_BOTH
	tarjeta.grow_vertical = Control.GROW_DIRECTION_BOTH
	var tsb := StyleBoxFlat.new()
	tsb.bg_color = Color(0.02, 0.05, 0.09, 0.96)
	tsb.border_color = CIAN
	tsb.set_border_width_all(3)
	tsb.set_corner_radius_all(14)
	tsb.set_content_margin_all(30)
	tsb.shadow_color = Color(0, 0, 0, 0.6)
	tsb.shadow_size = 30
	tarjeta.add_theme_stylebox_override("panel", tsb)
	var tv := VBoxContainer.new()
	tv.add_theme_constant_override("separation", 18)
	tarjeta.add_child(tv)
	tarjeta_txt = Label.new()
	tarjeta_txt.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tarjeta_txt.custom_minimum_size.x = 640
	tarjeta_txt.add_theme_font_size_override("font_size", 21)
	tarjeta_txt.add_theme_constant_override("line_spacing", 8)
	tv.add_child(tarjeta_txt)
	tarjeta_btn = Button.new()
	tarjeta_btn.custom_minimum_size = Vector2(0, 80)
	tarjeta_btn.add_theme_font_size_override("font_size", 52)
	var bsb := StyleBoxFlat.new()
	bsb.bg_color = Color(CIAN, 0.2)
	bsb.border_color = CIAN
	bsb.set_border_width_all(2)
	bsb.set_corner_radius_all(10)
	tarjeta_btn.add_theme_stylebox_override("normal", bsb)
	var bsh := bsb.duplicate() as StyleBoxFlat
	bsh.bg_color = Color(CIAN, 0.38)
	tarjeta_btn.add_theme_stylebox_override("hover", bsh)
	var bsd := bsb.duplicate() as StyleBoxFlat
	bsd.bg_color = Color(1, 1, 1, 0.05)
	bsd.border_color = Color(1, 1, 1, 0.2)
	tarjeta_btn.add_theme_stylebox_override("disabled", bsd)
	tarjeta_btn.pressed.connect(_cerrar_tarjeta)
	tv.add_child(tarjeta_btn)
	tarjeta.visible = false
	capa.add_child(tarjeta)
	flash = ColorRect.new()
	flash.set_anchors_preset(Control.PRESET_FULL_RECT)
	flash.color = Color(1, 1, 1, 0)
	flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(flash)
	fundido = ColorRect.new()
	fundido.set_anchors_preset(Control.PRESET_FULL_RECT)
	fundido.color = Color(0, 0, 0, 1)
	fundido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(fundido)
	create_tween().tween_property(fundido, "color:a", 0.0, 1.2)
	sfx_beep = _player("sfx/beep.wav", -8.0)
	sfx_escaneo = _player("sfx/escaneo.wav", -6.0)
	sfx_captura = _player("sfx/captura.wav", -3.0)
	sfx_aro = _player("sfx/aro.wav", -7.0)
	sfx_fallo = _player("sfx/fallo.wav", -6.0)
	ambiente = _player("sfx/submarino.wav", -10.0)
	if ambiente.stream:
		(ambiente.stream as AudioStreamWAV).loop_mode = AudioStreamWAV.LOOP_FORWARD
		(ambiente.stream as AudioStreamWAV).loop_end = (ambiente.stream as AudioStreamWAV).data.size() / 2
		ambiente.play()
	var mp := base_dir.path_join("musica/beat_loop.mp3")
	if FileAccess.file_exists(mp):
		musica = AudioStreamPlayer.new()
		var st := AudioStreamMP3.load_from_file(mp)
		st.loop = true
		musica.stream = st
		musica.volume_db = -80.0
		add_child(musica)


func _player(rel: String, db: float) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	var path := base_dir.path_join(rel)
	if FileAccess.file_exists(path):
		p.stream = AudioStreamWAV.load_from_file(path)
	p.volume_db = db
	add_child(p)
	return p


func _label(capa: CanvasLayer, y: float, tam: int, col: Color) -> Label:
	var l := Label.new()
	l.anchor_left = 0.5; l.anchor_right = 0.5; l.anchor_top = y; l.anchor_bottom = y
	l.grow_horizontal = Control.GROW_DIRECTION_BOTH
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	l.add_theme_constant_override("outline_size", 10)
	capa.add_child(l)
	return l


func _leer(f: String, despues: Callable) -> void:
	if not _tutorial or f != "rastreo" or _vistas.has(f):    # todo se explica de una vez, al empezar
		despues.call()
		return
	_vistas[f] = true
	_pausa = true
	_al_cerrar = despues
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	tarjeta_txt.text = TUTORIAL
	tarjeta.visible = true
	tarjeta.modulate.a = 0.0
	create_tween().tween_property(tarjeta, "modulate:a", 1.0, 0.35)
	ayuda_panel.visible = false
	tarjeta_btn.disabled = false               # se puede saltar al momento (clic, Enter o Espacio)
	tarjeta_btn.text = Ic.OK
	FiltroPsp.ayuda_auto(self, true)            # el tutorial se lee sin el filtro PSP
	tarjeta_btn.grab_focus()
	if _auto:
		get_tree().create_timer(0.6).timeout.connect(_cerrar_tarjeta)


func _cerrar_tarjeta() -> void:
	if not tarjeta.visible:
		return
	FiltroPsp.ayuda_auto(self, false)
	tarjeta_btn.release_focus()                # que Espacio vuelva a ser del juego
	var tw := create_tween()
	tw.tween_property(tarjeta, "modulate:a", 0.0, 0.25)
	tw.tween_callback(func(): tarjeta.visible = false)
	ayuda_panel.visible = false
	_pausa = false
	_pulsado = false
	if _al_cerrar.is_valid():
		_al_cerrar.call()


func _ayuda_fase(f: String) -> void:
	var t := ""
	match f:
		"rastreo":
			t = "CÓMO SE HACE · RASTREO\n\n[RATÓN]  Mueve el ratón para mirar alrededor.\n\n[SEÑAL]  Más barras y pitidos más rápidos = le estás apuntando.\n\n[ENFOCA]  Cuando las barras se pongan VERDES, el círculo se llena solo. Mantén el visor apuntándole: si lo pierdes, el círculo baja."
		"aros":
			t = "CÓMO SE HACE · RECORRIDO DE AROS\n\n[AVANZAS SOLO]  El visor sigue al Skylance. Tú solo te mueves a los lados y arriba/abajo.\n\n[RATÓN o WASD]  Pon el punto blanco del centro DENTRO de cada aro de luz que deja a su paso.\n\n[MÍNIMO %d]  Cruza al menos %d de los %d aros o se te escapará. Cada aro te da un empujón." % [MIN_AROS, MIN_AROS, N_AROS]
		"captura":
			t = "CÓMO SE HACE · CAPTURA\n\n[SOLO]  No tienes que hacer nada: en cuanto queda agotado, se transforma en luz y ¡es tuyo!"
	ayuda.text = t
	ayuda_panel.visible = false                  # sin carteles por fase: no cortan el ritmo de la caza
	if t != "":
		ayuda_panel.modulate.a = 0.0
		create_tween().tween_property(ayuda_panel, "modulate:a", 1.0, 0.5)


func _decir(t1: String, t2 := "") -> void:
	titulo.text = t1
	guia.text = t2
	titulo.modulate.a = 0.0
	guia.modulate.a = 0.0
	var tw := create_tween().set_parallel()
	tw.tween_property(titulo, "modulate:a", 1.0, 0.4)
	tw.tween_property(guia, "modulate:a", 1.0, 0.6)


func _callar(espera := 2.5) -> void:
	var tw := create_tween()
	tw.tween_interval(espera)
	tw.tween_property(titulo, "modulate:a", 0.0, 0.6)
	tw.parallel().tween_property(guia, "modulate:a", 0.0, 0.6)


func _doctora(t: String) -> void:
	doctora.text = "Dra. Soler (radio): " + t
	doctora.modulate.a = 0.0
	var tw := create_tween()
	tw.tween_property(doctora, "modulate:a", 1.0, 0.5)
	tw.tween_interval(7.0)
	tw.tween_property(doctora, "modulate:a", 0.0, 1.0)


func _mirar_camara() -> void:
	var d: Vector3 = Vector3(0, ALTURA_INI, 0) - bicho.position
	bicho.rotation.y = atan2(d.x, d.z)


func _centro_pez() -> Vector3:
	return bicho.global_position + Vector3(0, 0.35 * bicho.escala, 0)


# ===================================================================== bucle ====
func _process(delta: float) -> void:
	_t += delta
	pantalla_mat.set_shader_parameter("tiempo", _t)
	agua_mat.set_shader_parameter("tiempo", _t)
	hud.t = _t
	match "" if _pausa else fase:
		"rastreo":
			_rastreo(delta)
		"aros":
			_persecucion(delta)
		"captura":
			_capturar(delta)
	if fase == "rastreo":
		cam.rotation_degrees = Vector3(pitch, yaw, 0)
	elif fase == "aparicion":
		var mira := cam.global_transform.looking_at(_centro_pez(), Vector3.UP)
		cam.global_transform = cam.global_transform.interpolate_with(mira, clampf(delta * 3.0, 0, 1))
	elif fase == "cuenta":
		cam.global_transform = cam.global_transform.interpolate_with(_cam_recorrido(), clampf(delta * 3.0, 0, 1))
	_agua(delta)
	_mover_peces(delta)
	# HUD
	hud.fase = fase
	hud.senal = senal
	hud.escaneo = escaneo
	hud.captura = captura
	hud.aciertos = aciertos
	hud.racha = racha
	hud.hechos = sig_aro
	hud.prof = cam.global_position.y
	var cp := _centro_pez()
	hud.punto = cam.unproject_position(cp) if bicho.visible and not cam.is_position_behind(cp) else Vector2(-999, -999)
	hud.radio = clampf(320.0 / maxf(cam.global_position.distance_to(cp), 0.5), 50.0, 170.0)
	if fase == "aros" and sig_aro < aros.size():
		var ap: Vector3 = aros[sig_aro].nodo.global_position
		hud.aro_detras = cam.is_position_behind(ap)
		hud.aro_pantalla = cam.unproject_position(ap)
		var lado := cam.unproject_position(ap + cam.global_transform.basis.x * RADIO_ARO * float(aros[sig_aro].esc))
		hud.aro_r = absf(lado.x - hud.aro_pantalla.x)
	else:
		hud.aro_pantalla = Vector2(-999, -999)
	hud.queue_redraw()
	if not _capturas.is_empty() and _t >= _capturas[0]:
		var dir := base_dir.path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("agua_%04.1f.png" % _capturas[0]))
		_capturas.pop_front()


## Dentro o fuera del agua: niebla, luz ambiente, haces de luz, burbujas, efecto de pantalla
func _agua(delta: float) -> void:
	var p := cam.global_position
	var bajo := p.y < _ola(p.x, p.z)
	if bajo != _yo_bajo:
		_yo_bajo = bajo
		_chapuzon(p, not bajo)
	_k_agua = move_toward(_k_agua, 1.0 if bajo else 0.0, delta * 4.0)
	var k := _k_agua
	env.fog_light_color = Color("#0d5266").lerp(Color("#c98f7a"), 1.0 - k)
	env.fog_density = lerpf(0.0016, 0.034, k)
	env.fog_sky_affect = lerpf(0.0, 1.0, k)
	env.ambient_light_color = Color("#2d8aa0").lerp(Color("#c9a68a"), 1.0 - k)
	env.ambient_light_energy = lerpf(0.9, 1.1, k)
	sol.light_energy = lerpf(1.4, 0.9, k)
	pantalla_mat.set_shader_parameter("k", k)
	for r in rayos_luz:
		r.visible = k > 0.01
		(r.material_override as ShaderMaterial).set_shader_parameter("k", k)
	burbujas.emitting = bajo
	motas.emitting = bajo
	burbujas.global_position = p
	motas.global_position = p
	if ambiente.stream:
		ambiente.volume_db = lerpf(-40.0, -10.0, k)


func _chapuzon(p: Vector3, saliendo: bool) -> void:
	salpicon.global_position = Vector3(p.x, 0.0, p.z) + cam.global_transform.basis.z * -2.0
	salpicon.restart()
	salpicon.emitting = true
	flash.color = Color(0.85, 0.95, 1.0, 0.55 if saliendo else 0.35)
	create_tween().tween_property(flash, "color:a", 0.0, 0.5)
	if saliendo:
		pantalla_mat.set_shader_parameter("gotas", 1.0)
		create_tween().tween_method(func(v): pantalla_mat.set_shader_parameter("gotas", v), 1.0, 0.0, 2.5)
	if bicho and bicho.visible:
		bicho._sfx("salpicon", 2.0)


func _mover_peces(delta: float) -> void:
	for c in cardumenes:
		var mm: MultiMesh = c.mm
		var base: float = _t * c.vel
		for i in c.n:
			var sm: Vector3 = c.sem[i]
			var a: float = base + sm.z * 0.08
			var r: float = c.radio + sm.x
			var p: Vector3 = c.centro + Vector3(cos(a) * r, sm.y + 0.3 * sin(_t * 1.5 + sm.z), sin(a) * r)
			var tg := Vector3(-sin(a), 0, cos(a)) * signf(c.vel)
			var b := Basis.looking_at(tg, Vector3.UP) * Basis.from_scale(Vector3(0.07, 0.11, 0.26))
			mm.set_instance_transform(i, Transform3D(b, p))


# ------------------------------------------------------------------- RASTREO ----
func _rastreo(delta: float) -> void:
	if _auto:
		var d := escondite + Vector3(0, 0.3, 0) - cam.global_position
		var yo := rad_to_deg(atan2(-d.x, -d.z))
		var po := rad_to_deg(atan2(d.y, Vector2(d.x, d.z).length()))
		yaw = rad_to_deg(lerp_angle(deg_to_rad(yaw), deg_to_rad(yo), delta * 0.8))
		pitch = lerpf(pitch, po, delta * 0.8)
		_pulsado = senal > 0.86
	var fwd := -cam.global_transform.basis.z
	var hacia := (escondite + Vector3(0, 0.3, 0) - cam.global_position).normalized()
	var ang := rad_to_deg(fwd.angle_to(hacia))
	senal = pow(clampf(1.0 - ang / 70.0, 0.0, 1.0), 1.4)
	_beep_t -= delta
	if _beep_t <= 0.0:
		_beep_t = lerpf(1.1, 0.1, senal)
		sfx_beep.pitch_scale = 0.8 + senal * 0.9
		sfx_beep.play()
	if senal > 0.85:                                # se escanea SOLO mientras le enfocas
		if not sfx_escaneo.playing:
			sfx_escaneo.play()
		escaneo += delta / 1.5
		if escaneo >= 1.0:
			sfx_escaneo.stop()
			_aparecer()
	else:
		escaneo = maxf(0.0, escaneo - delta * 0.8)
		if sfx_escaneo.playing and escaneo <= 0.0:
			sfx_escaneo.stop()


# ----------------------------------------------------------------- APARICION ----
func _aparecer() -> void:
	fase = "aparicion"
	escaneo = 0.0
	senal = 0.0
	_pulsado = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	flash.color.a = 0.9
	create_tween().tween_property(flash, "color:a", 0.0, 0.7)
	bicho.visible = true
	bicho.position = escondite
	_mirar_camara()
	_poner_brillo()
	_brillo(0.6)
	create_tween().tween_method(_brillo, 0.6, 0.0, 1.2)
	bicho.cuerpo.scale = Vector3.ONE * 0.01
	create_tween().tween_property(bicho.cuerpo, "scale", Vector3.ONE * bicho.escala, 0.6).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	bicho._sfx("burbujas_carga", 0.0)
	bicho.reproducir("idle_action" if bicho.ap.has_animation("idle_action") else "idle")
	_decir("¡Un Skylance salvaje!", "")
	_ayuda_fase("")
	_doctora("«¡Ahí está! Va a salir disparado: ¡síguele y cruza los aros de luz que deja!»")
	if musica:
		musica.play()
		create_tween().tween_property(musica, "volume_db", -5.0, 1.5)
	get_tree().create_timer(2.6 if _desde != "aros" else 0.8).timeout.connect(func():
		_ayuda_fase("aros")
		_leer("aros", _cuenta_atras))


func _cuenta_atras() -> void:
	fase = "cuenta"
	_preparar_recorrido()
	bicho.reproducir("walk", 1.2)
	bicho._sfx("chorro", 0.0)
	_decir("¡Síguelo!", "Mete el punto del centro en los aros  ·  Ratón o WASD")
	var tw := create_tween()
	for n in ["3", "2", "1", "¡YA!"]:
		tw.tween_callback(func():
			cuenta_lbl.text = n
			cuenta_lbl.modulate.a = 1.0
			cuenta_lbl.scale = Vector2.ONE
			sfx_beep.pitch_scale = 2.0 if n == "¡YA!" else 1.3
			sfx_beep.play())
		tw.tween_property(cuenta_lbl, "modulate:a", 0.0, 0.7)
	tw.tween_callback(func():
		fase = "aros"
		_callar(1.5)
		var fu := create_tween()
		fu.tween_interval(5.0)
		fu.tween_property(ayuda_panel, "modulate:a", 0.0, 1.0)
		if not _auto:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED)


## Vuelve a poner el recorrido (al empezar y al reintentar): tu al principio, el pez delante, aros apagados
func _preparar_recorrido() -> void:
	s = 0.0
	vel = VEL
	off = Vector2.ZERO
	off_obj = Vector2.ZERO
	sig_aro = 0
	aciertos = 0
	racha = 0
	captura = 0.0
	_pez_s = VENTAJA
	_pez_salto = false
	_aturdido = 0.0
	for m in medusas:
		m.hecho = false
		m.nodo.visible = true
	for a in aros:
		a.estado = ""
		a.off = a.base
		a.nodo.position = _punto(a.s, a.off)
		a.nodo.visible = true
		a.nodo.scale = Vector3.ONE * float(a.esc)
		_pintar_aro(a, CIAN, 0.35, 0.25, 0.5)
	bicho.visible = true
	bicho.cuerpo.scale = Vector3.ONE * bicho.escala
	_colocar_pez(0.0)


func _pintar_aro(a: Dictionary, col: Color, e: float, halo: float, alfa: float) -> void:
	var m: StandardMaterial3D = a.mat
	m.emission = col
	m.emission_energy_multiplier = e
	m.albedo_color = Color(col.r * 0.5, col.g * 0.5, col.b * 0.5, alfa)
	a.halo.set_shader_parameter("color", col)
	a.halo.set_shader_parameter("k", halo)


# --------------------------------------------------------------- PERSECUCION ----
func _persecucion(delta: float) -> void:
	# mando: raton (en _unhandled_input) + teclas
	var tecla := Vector2(
		float(Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT)) - float(Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT)),
		float(Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP)) - float(Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN)))
	# aros que se mueven (hasta que los cruzas)
	for a in aros:
		if a.mov != Vector2.ZERO and a.estado in ["", "luz"]:
			var mv: Vector2 = a.mov
			a.off = (a.base as Vector2) + Vector2(mv.x * sin(_t * float(a.w) + float(a.ph)), mv.y * cos(_t * float(a.w) * 0.8 + float(a.ph)))
			a.nodo.position = _punto(a.s, a.off)
	for m in medusas:                                     # las medusas laten y suben y bajan un poco
		if not m.hecho:
			(m.nodo as Node3D).position = (m.p as Vector3) + Vector3(0, 0.15 * sin(_t * 2.0 + float(m.s)), 0)
			(m.nodo as Node3D).scale = Vector3(1.0 + 0.08 * sin(_t * 4.0 + float(m.s)), 1.0 - 0.08 * sin(_t * 4.0 + float(m.s)), 1.0 + 0.08 * sin(_t * 4.0 + float(m.s)))
	if _aturdido > 0.0:
		_aturdido -= delta                                 # picado: un momento sin control
	else:
		off_obj += tecla * 5.5 * delta
	if _auto and sig_aro < aros.size() and _aturdido <= 0.0:
		var meta: Vector2 = aros[sig_aro].off
		for m in medusas:                                  # pruebas: se aparta de la medusa que viene
			if not m.hecho and float(m.s) > s and float(m.s) - s < 9.0 and (meta - m.off).length() < R_MEDUSA + 0.6:
				var lejos := (off - (m.off as Vector2))
				meta = (m.off as Vector2) + (lejos.normalized() if lejos.length() > 0.05 else Vector2.RIGHT) * (R_MEDUSA + 0.7)
				break
		off_obj = off_obj.lerp(meta, clampf(delta * 3.0, 0, 1))
	if off_obj.length() > MAX_OFF:
		off_obj = off_obj.normalized() * MAX_OFF
	var antes := off
	off = off.lerp(off_obj, 1.0 - exp(-7.0 * delta))
	vel = move_toward(vel, VEL + VEL_EXTRA * s / maxf(largo, 1.0), delta * 2.0)   # cada vez mas rapido
	s = minf(s + vel * delta, largo)
	_colocar_camara(delta, (off.x - antes.x) / maxf(delta, 0.001))
	# aros: los enciende el pez al pasar; tu los cruzas (o no)
	for a in aros:
		if a.estado == "" and _pez_s >= a.s:
			a.estado = "luz"
			_pintar_aro(a, ORO, 2.4, 1.0, 0.9)
	while sig_aro < aros.size() and s >= aros[sig_aro].s:
		_cruzar(aros[sig_aro])
		sig_aro += 1
	for m in medusas:
		if not m.hecho and s >= float(m.s):
			m.hecho = true
			if (off - (m.off as Vector2)).length() < R_MEDUSA:
				_picadura(m)
	# el pez: siempre por delante, pasando por el centro de los aros
	_pez_s = minf(s + VENTAJA + 1.5 * sin(_t * 0.7), largo - 1.0)
	_colocar_pez(delta)
	if s >= largo - 24.0:
		if aciertos >= MIN_AROS:
			_agotado()
		else:
			_huida()


func _colocar_camara(_delta: float, lateral: float) -> void:
	cam.global_transform = _cam_recorrido(lateral)


func _cam_recorrido(lateral := 0.0) -> Transform3D:
	var p := _punto(s, off)
	p.y = maxf(p.y, _suelo(p.x, p.z) + 1.0)
	var mira := _punto(minf(s + 9.0, largo), off * 0.6)
	var tr := Transform3D(Basis(), p).looking_at(mira, _marco(s).y)
	return tr.rotated_local(Vector3.FORWARD, clampf(-lateral * 0.03, -0.18, 0.18))


func _off_pez(ss: float) -> Vector2:
	if aros.is_empty():
		return Vector2.ZERO
	var prev_s := 0.0
	var prev_o := Vector2.ZERO
	for a in aros:
		if ss < a.s:
			var k := smoothstep(prev_s, a.s, ss)
			return prev_o.lerp(a.off, k)
		prev_s = a.s
		prev_o = a.off
	return prev_o.lerp(Vector2(0, 0.6), smoothstep(prev_s, largo, ss))


func _colocar_pez(delta: float) -> void:
	var p := _punto(_pez_s, _off_pez(_pez_s))
	var bs := _marco(_pez_s)
	var tg := -bs.z
	# el centro del pez (no sus pies) por el centro de los aros
	p -= Vector3(0, 0.35 * bicho.escala, 0)
	var antes: Vector3 = bicho.global_position
	bicho.global_position = p
	var b := Basis.looking_at(-tg, bs.y)
	var lateral := (p - antes).dot(bs.x) / maxf(delta, 0.001) if delta > 0.0 else 0.0
	b = b.rotated(tg, clampf(lateral * 0.06, -0.5, 0.5))
	bicho.global_transform.basis = b
	# salto fuera del agua
	var fuera := p.y > _ola(p.x, p.z)
	if fuera != _pez_salto:
		_pez_salto = fuera
		salpicon.global_position = Vector3(p.x, 0.0, p.z)
		salpicon.restart()
		salpicon.emitting = true
		bicho._sfx("salpicon", 0.0)
		if fuera and fase == "aros" and not _dijo_salto:
			_dijo_salto = true
			_doctora("«¡Ha saltado fuera del agua! ¡Los Skylance planean sobre las olas!»")


## Te ha picado una medusa: te frena, te desvia y un momento no controlas
func _picadura(m: Dictionary) -> void:
	vel = VEL * 0.5
	_aturdido = 0.6
	racha = 0
	var empuje := off - (m.off as Vector2)
	off_obj = off + (empuje.normalized() if empuje.length() > 0.05 else Vector2.UP) * 1.2
	sfx_fallo.play()
	flash.color = Color(1.0, 0.3, 0.8, 0.45)
	create_tween().tween_property(flash, "color:a", 0.0, 0.6)
	var tw := create_tween()
	tw.tween_property(m.nodo, "scale", Vector3.ONE * 1.8, 0.15)
	tw.tween_property(m.nodo, "scale", Vector3.ONE * 0.01, 0.3)
	tw.tween_callback(func(): m.nodo.visible = false)
	_decir("¡Medusa!", "Esquívalas: te frenan")
	_callar(1.2)


func _cruzar(a: Dictionary) -> void:
	var d: float = (off - a.off).length()
	if d < RADIO_ARO * 0.92 * float(a.esc):
		a.estado = "ok"
		aciertos += 1
		racha += 1
		vel = VEL + 4.0
		sfx_aro.pitch_scale = 1.0 + 0.06 * min(racha - 1, 8)
		sfx_aro.play()
		_pintar_aro(a, Color(0.7, 1.0, 0.8), 5.0, 2.0, 1.0)
		var tw := create_tween().set_parallel()
		tw.tween_property(a.nodo, "scale", Vector3.ONE * 2.2 * float(a.esc), 0.5).set_ease(Tween.EASE_OUT)
		tw.tween_method(func(v): _pintar_aro(a, Color(0.7, 1.0, 0.8), 5.0 * v, 2.0 * v, v), 1.0, 0.0, 0.5)
		tw.chain().tween_callback(func(): a.nodo.visible = false)
		flash.color = Color(1.0, 0.95, 0.7, 0.18)
		create_tween().tween_property(flash, "color:a", 0.0, 0.25)
		if aciertos == MIN_AROS:
			_decir("¡Ya no se te escapa!", "Sigue cruzando aros: la captura será más fácil")
			_callar(2.0)
	else:
		a.estado = "fallo"
		racha = 0
		sfx_fallo.play()
		_pintar_aro(a, Color(1.0, 0.35, 0.3), 1.2, 0.4, 0.6)
		var tw := create_tween()
		tw.tween_interval(0.4)
		tw.tween_method(func(v): _pintar_aro(a, Color(1.0, 0.35, 0.3), 1.2 * v, 0.4 * v, 0.6 * v), 1.0, 0.0, 0.6)
		tw.tween_callback(func(): a.nodo.visible = false)
		var quedan := aros.size() - (sig_aro + 1)
		if aciertos + quedan < MIN_AROS:
			_decir("¡Se está alejando!", "Ya no llegas a %d aros…" % MIN_AROS)
		else:
			_decir("¡Fallaste el aro!", "Te faltan %d" % max(MIN_AROS - aciertos, 0))
		_callar(1.2)


# ------------------------------------------------------------------- CAPTURA ----
func _agotado() -> void:
	fase = "captura"
	captura = 0.0
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_pez_s = largo - 1.0
	_colocar_pez(0.0)
	# se da la vuelta, cansado, y se queda planeando sobre las olas
	var p: Vector3 = bicho.global_position
	var hacia: Vector3 = cam.global_position - p
	hacia.y = 0
	var tw := create_tween()
	var b0: Basis = bicho.global_transform.basis
	var b1 := Basis.looking_at(-hacia.normalized(), Vector3.UP)
	tw.tween_method(func(v): bicho.global_transform.basis = b0.slerp(b1, v), 0.0, 1.0, 0.8)
	bicho.reproducir("idle", 1.0, 0.4)
	_mira_fin = p + Vector3(0, 0.35 * bicho.escala, 0)
	_forcejeo_t = 0.8
	_decir("¡Está agotado!", "")
	_pulsado = false
	_doctora("«¡Lo has cansado! ¡Ahora, captúralo!»")
	_ayuda_fase("captura")
	get_tree().create_timer(1.6).timeout.connect(func():       # se CAPTURA SOLO: sin clic, se transforma en luz
		if fase == "captura":
			_capturado())


func _capturar(delta: float) -> void:
	# la camara frena y se queda mirandolo
	vel = move_toward(vel, 0.0, delta * 14.0)
	s = minf(s + vel * delta, largo - 6.5)
	off = off.lerp(Vector2.ZERO, delta * 2.0)
	var p := _punto(s, off)
	p.y = maxf(p.y, 1.6)
	cam.global_position = cam.global_position.lerp(p, clampf(delta * 4.0, 0, 1))
	var mira := cam.global_transform.looking_at(_centro_pez(), Vector3.UP)
	cam.global_transform = cam.global_transform.interpolate_with(mira, clampf(delta * 3.0, 0, 1))
	# forcejea: se aparta a los lados de golpe
	_forcejeo_t -= delta
	if _forcejeo_t <= 0.0:
		_forcejeo_t = _rng.randf_range(0.7, 1.3)
		_forcejeo = Vector3(_rng.randf_range(-1.4, 1.4), _rng.randf_range(-0.2, 0.7), 0)
		var lado := cam.global_transform.basis.x
		var obj := _mira_fin + lado * _forcejeo.x + Vector3(0, _forcejeo.y, 0) - Vector3(0, 0.35 * bicho.escala, 0)
		create_tween().tween_property(bicho, "global_position", obj, 0.28).set_trans(Tween.TRANS_SINE)
		if _rng.randf() < 0.4:
			bicho.reproducir("dodge", 1.2, 0.05)
			bicho._sfx("aleteo", -2.0)
	# (se captura solo al quedar agotado)


func _capturado() -> void:
	fase = "capturado"
	_pulsado = false
	sfx_captura.play()
	captura = 1.0
	_poner_brillo()
	CapturaLuz.transformar(self, bicho, _centro_pez(), CIAN, _brillo, func():      # se transforma en luz y estalla
		bicho.visible = false
		flash.color = Color(1, 1, 1, 0.8)
		create_tween().tween_property(flash, "color:a", 0.0, 0.9)
		CapturaLuz.cartel(flash.get_parent(), "Skylance", "%d de %d aros  ·  +%d chispas" % [aciertos, N_AROS, _premio()])
		_decir("", "")
		_ayuda_fase("")
		_doctora("«¡Un Skylance! Increíble… Tu equipo crece. Vuelve al mapa: hay más señales ahí fuera.»"))
	_guardar()
	var fin := create_tween()
	fin.tween_interval(6.5)                          # la transformacion en luz (~1,8 s) y el cartel
	fin.tween_property(fundido, "color:a", 1.0, 1.0)
	if musica:                                       # la musica sigue hasta el fundido
		fin.parallel().tween_property(musica, "volume_db", -80.0, 1.0)
	fin.tween_callback(func():
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		if _nuevo:                                   # NUEVO Luminimal: a su ficha del catalogo, con la musica de captura
			Engine.set_meta("cat_nuevo", "skylance")
			get_tree().change_scene_to_file("res://catalogo.tscn")
		else:
			get_tree().change_scene_to_file("res://mapa.tscn"))


func _premio() -> int:
	return 30 + 5 * aciertos


func _huida() -> void:
	fase = "huida"
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	bicho._sfx("chorro", 0.0)
	var tw := create_tween()
	tw.tween_method(_alejar_pez, 0.0, 1.2, 1.0)
	tw.tween_property(bicho.cuerpo, "scale", Vector3.ONE * 0.01, 0.3)
	tw.tween_callback(func(): bicho.visible = false)
	_decir("Se ha escapado…", "Solo cruzaste %d de %d aros (hacen falta %d)" % [aciertos, N_AROS, MIN_AROS])
	_doctora("«¡Casi! Pasa por los aros que deja: así aguantas su ritmo. ¡Otra vez!»")
	if musica:
		create_tween().tween_property(musica, "volume_db", -30.0, 1.5)
	var re := create_tween()
	re.tween_interval(3.5)
	re.tween_property(fundido, "color:a", 1.0, 0.6)
	re.tween_callback(func():
		_preparar_recorrido()
		cam.global_transform = _cam_recorrido()
		_yo_bajo = true
		if musica:
			musica.volume_db = -5.0
		_cuenta_atras())
	re.tween_property(fundido, "color:a", 0.0, 0.6)


func _alejar_pez(v: float) -> void:
	_pez_s = minf(_pez_s + v, largo - 1.0)
	_colocar_pez(0.016)


func _poner_brillo() -> void:
	if not _overlay_mats.is_empty():
		return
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
	for mi in bicho.model.find_children("*", "MeshInstance3D", true, false):
		var m := ShaderMaterial.new()
		m.shader = _overlay_sh
		(mi as MeshInstance3D).material_overlay = m
		_overlay_mats.append(m)


func _brillo(k: float) -> void:
	for m in _overlay_mats:
		m.set_shader_parameter("k", k)


func _guardar() -> void:
	var d := {}
	if FileAccess.file_exists(PROGRESO):
		var p = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if p is Dictionary:
			d = p
	var ya := bool(d.get("skylance", false))
	_nuevo = not ya
	d["skylance"] = true
	d["tutorial_agua"] = true
	d["chispas"] = int(d.get("chispas", 0)) + (_premio() if not ya else 10 + 2 * aciertos)
	d["aros_record"] = max(int(d.get("aros_record", 0)), aciertos)
	var f := FileAccess.open(PROGRESO, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(d))


# ==================================================================== entrada ====
func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and (event as InputEventKey).pressed and (event as InputEventKey).keycode == KEY_ESCAPE:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		get_tree().change_scene_to_file("res://mapa.tscn")
		return
	if _pausa:
		return
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var mm := event as InputEventMouseMotion
		if fase == "rastreo":
			yaw -= mm.relative.x * 0.12
			pitch = clampf(pitch - mm.relative.y * 0.12, -55.0, 40.0)
		elif fase == "aros" and _aturdido <= 0.0:
			off_obj += Vector2(mm.relative.x, -mm.relative.y) * 0.012
	elif event is InputEventMouseButton and (event as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT:
		_pulsado = (event as InputEventMouseButton).pressed
