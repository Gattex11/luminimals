extends Node3D
## CAZA · POZAS DE MAREA: la caza del ISOPOD, en primera persona por el visor, en la costa con la marea baja.
##   1. BAJO LAS PIEDRAS: mueves el visor con el raton; la senal sube cuanto mas apuntas a la piedra donde se
##      esconde. CLIC sobre una piedra para levantarla (fria / templada / caliente te dice si andas cerca).
##      La MAREA sube: si se llena antes de encontrarlo, el agua lo cambia de piedra y se vuelven a bajar todas.
##   2. CALMA (carril musical): al verte se enrosca en una BOLA acorazada y rueda a la poza. Pasa una onda suave
##      (la intensidad de una musica tranquila): mantén el raton dentro del carril 3 tramos y se abre.
##   3. CAPTURA: en cuanto se abre se deshace en luz solo (captura_luz.gd), sin clic.
## La primera vez, una sola tarjeta al empezar lo explica todo (TUTORIAL); despues la caza no se para.
## Al capturarlo se guarda en el progreso ("isopod": true) y se vuelve al mapa del mundo.
## Pruebas: --autocaza (juega sola) --captura=t1,t2 (capturas/poza_XX.png)

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const FiltroPsp := preload("res://scripts/filtro_psp.gd")
const Luchador := preload("res://scripts/luchador.gd")
const CapturaLuz := preload("res://scripts/captura_luz.gd")
## Todo lo que hay que saber, en una sola tarjeta al empezar (la primera vez); luego la caza no se para
const TUTORIAL := "POZAS DE MAREA · CÓMO SE HACE\n\n1 · BAJO LAS PIEDRAS — Mueve el ratón y sigue la señal. Haz clic sobre una piedra para levantarla. Si la marea llega arriba, el agua lo cambia de piedra.\n\n2 · CALMA — Al verte se cierra en bola: mantén el ratón dentro del carril de la música (la onda que pasa) hasta llenar la barra 3 veces. El camino es fino: si te sales 3 veces, se va.\n\n3 · CAPTURA — En cuanto se abra, se transforma en luz solo y ¡es tuyo!"
const ISOPOD := "criaturas/propias/isopod_pup.glb"
const PROGRESO := "user://progreso.json"
const CIAN := Color("#7fe8ff")
const LILA := Color("#c9a6ff")
const OJO := Vector3(0, 1.55, 0.6)             # donde estas (de pie en la orilla)
const POZA := Vector3(0.3, 0.0, -4.2)           # centro de la poza
const R_POZA := 2.6
const N_PIEDRAS := 8
const T_MAREA := 70.0                          # segundos hasta que sube la marea
## CALMA = CARRIL MUSICAL: mientras esta en bola pasa una onda suave (la intensidad de una musica tranquila) y
## hay que mantener el raton DENTRO del carril, en la linea central. Cada tramo lleno lo calma un poco; a los 3
## tramos se abre y se captura solo. Cada tramo el carril es mas estrecho y la onda va algo mas deprisa.
const TRAMOS := 3
const T_TRAMO := 10.0                          # s dentro del carril para llenar un tramo; si te sales, se vacia
const CARRIL_ANCHO := [120.0, 120.0, 120.0]    # alto del carril en px por tramo (fino y SIEMPRE igual: solo sube la velocidad)
const FALLOS_MAX := 3                          # veces que te puedes salir del carril: a la tercera se va
const CUENTA_ATRAS := 3.0                      # 3, 2, 1 antes de que cuente el carril (el raton se coloca dentro)
const GRACIA_FALLO := 2.0                      # s tras un fallo en los que salirse no cuenta (no caen 3 de golpe)
const CARRIL_VEL := [0.75, 0.85, 0.95]         # velocidad de la onda por tramo (el 3 va como iba antes el 2)
var tramo := 0                                 # tramos completados
const VEL_ISO := 0.2                           # m/s hacia la grieta
const SUSTO_CALMA := 200.0                     # px/s de raton que le asustan mientras esta en bola
const SUSTO_CAPTURA := 900.0                   # px/s: un tiron que lo vuelve a cerrar
const AGUA_Y := -0.1

var base_dir := ""
var cam: Camera3D
var env: Environment
var agua_mat: ShaderMaterial
var bicho                                      # Luchador (el Isopod salvaje)
var piedras: Array = []                        # {nodo, pos, levantada, cangrejo}
var escondite := 0                             # indice de la piedra donde esta
var apuntada := -1
var fase := "rastreo"                          # rastreo -> aparicion -> calma -> captura -> capturado | escapa
var yaw := 0.0
var pitch := -24.0
var senal := 0.0
var marea := 0.0
var calma := 0.0
var captura := 0.0
var sustos := 0
var fallos := 0                               # salidas del carril en esta calma
var _cuenta := 0.0                             # >0: cuenta atras antes de empezar la calma
var _estaba_dentro := true                     # para contar UNA vez cada salida del carril
var grieta := Vector3.ZERO
var _rueda := 0.0                              # giro de la bola al rodar (rad)
var _rueda_h := 0.2                            # altura del centro de la bola
var _velraton := 0.0                           # px/s (suavizado)
var _mov := 0.0                                # px movidos este fotograma
var _temblor := 0.0
var _pulsado := false
var _clic := false                             # flanco: se acaba de pulsar
var _auto := false
var _capturas: Array = []
var _t := 0.0
var _beep_t := 0.0
var _ola_t := 2.0
var _pausa := false
var _tutorial := true
var _vistas: Dictionary = {}
var _al_cerrar: Callable
var _overlay_mats: Array = []
var _rng := RandomNumberGenerator.new()

# --- UI
var hud                                        # Hud (dibujo del visor)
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
var sfx_beep: AudioStreamPlayer
var sfx_escaneo: AudioStreamPlayer
var sfx_captura: AudioStreamPlayer
var sfx_fallo: AudioStreamPlayer
var sfx_bien: AudioStreamPlayer               # zumbido tranquilo mientras vas DENTRO del carril (sube de tono al llenarse)
var sfx_ola: AudioStreamPlayer
var musica: AudioStreamPlayer
var _nuevo := false                     # es la primera vez que lo capturas (luego se va a su ficha del catalogo)


# ======================================================================= HUD ====
class Hud extends Control:
	var fase := "rastreo"
	var senal := 0.0
	var marea := 0.0
	var calma := 0.0
	var captura := 0.0
	var escape := 0.0                          # 0..1 lo cerca que esta de la grieta
	var susto := 0.0                           # 0..1 lo rapido que mueves el raton (respecto al limite)
	var punto := Vector2(-999, -999)           # isopod en pantalla
	var radio := 90.0
	var carril_t := 0.0                        # avance de la onda del carril (calma)
	var carril_ancho := 170.0
	var tramo := 0
	var fallos := 0
	var dentro := false
	var cursor_x := -1.0                       # x del raton: el carril se mide justo ahi
	var cursor := Vector2(-999, -999)          # raton en pantalla (se dibuja un cursor propio en la calma)
	var cuenta := 0.0                          # cuenta atras 3, 2, 1 (0 = ya cuenta)
	var gracia := 0.0                          # >0: recien fallado, el carril parpadea y no cuenta salirse
	var forma_f := [1.0, 1.83, 3.1]            # forma del carril (frecuencias, fases y pesos)
	var forma_p := [0.0, 1.3, 0.4]
	var forma_a := [0.55, 0.3, 0.15]
	var forma_esc := 0.0042
	var piedra := Vector2(-999, -999)          # piedra apuntada
	var piedra_r := 0.0
	var t := 0.0
	const COL := Color(0.5, 0.92, 1.0, 0.85)
	const LILA_UI := Color("#c9a6ff")
	const ROJO_UI := Color("#ff6b5a")

	func _barra(f: Font, p: Vector2, ancho: float, nombre: String, v: float, col: Color) -> void:
		var w := f.get_string_size(nombre, HORIZONTAL_ALIGNMENT_LEFT, -1, 52).x       # simbolo a 52 a la izquierda
		draw_string(f, p + Vector2(-w - 12, 22), nombre, HORIZONTAL_ALIGNMENT_LEFT, -1, 52, col)
		draw_rect(Rect2(p, Vector2(ancho, 26)), Color(COL, 0.15))
		draw_rect(Rect2(p, Vector2(ancho * clampf(v, 0.0, 1.0), 26)), col)
		draw_rect(Rect2(p, Vector2(ancho, 14)), Color(COL, 0.5), false, 1.0)

	## Centro del carril (y en pantalla) en la columna x: una onda suave de varias sinusoides que avanza
	func onda(x: float) -> float:
		var u := carril_t + x * forma_esc
		var a := size.y * 0.2
		return size.y * 0.47 + a * (forma_a[0] * sin(u * forma_f[0] + forma_p[0]) \
				+ forma_a[1] * sin(u * forma_f[1] + forma_p[1]) + forma_a[2] * sin(u * forma_f[2] + forma_p[2]))

	## Una forma nueva al azar para el carril (cada vez que fallas): otras curvas, otro ritmo
	func nueva_forma(rng: RandomNumberGenerator) -> void:
		forma_f = [rng.randf_range(0.8, 1.2), rng.randf_range(1.6, 2.2), rng.randf_range(2.8, 3.6)]
		forma_p = [rng.randf() * TAU, rng.randf() * TAU, rng.randf() * TAU]
		var a0 := rng.randf_range(0.45, 0.65)
		var a1 := rng.randf_range(0.2, 0.35)
		forma_a = [a0, a1, maxf(0.05, 1.0 - a0 - a1)]
		forma_esc = rng.randf_range(0.0034, 0.0052)

	func _carril() -> void:
		var arriba := PackedVector2Array()
		var abajo := PackedVector2Array()
		var x := 0.0
		while x <= size.x + 20.0:
			var y := onda(x)
			arriba.append(Vector2(x, y - carril_ancho * 0.5))
			abajo.append(Vector2(x, y + carril_ancho * 0.5))
			x += 20.0
		var col := Color(0.4, 1.0, 0.6) if dentro else LILA_UI
		if gracia > 0.0:                          # recien fallado: el carril nuevo parpadea (aun no cuenta salirse)
			col = Color(col, 0.35 + 0.65 * absf(sin(t * 12.0)))
		var poli := arriba.duplicate()
		var rev := abajo.duplicate()
		rev.reverse()
		poli.append_array(rev)
		draw_colored_polygon(poli, Color(col, 0.16))
		draw_polyline(arriba, Color(col, 0.85), 4.0)
		draw_polyline(abajo, Color(col, 0.85), 4.0)
		var cx := cursor_x if cursor_x >= 0.0 else size.x * 0.5   # la linea: donde esta el raton (se mide ahi)
		var cy := onda(cx)
		draw_line(Vector2(cx, cy - carril_ancho * 0.5 - 30), Vector2(cx, cy + carril_ancho * 0.5 + 30), Color(1, 1, 1, 0.75), 3.0)
		# tramos: tres puntos grandes (llenos = hechos)
		for i in 3:
			var pc := Vector2(size.x * 0.5 - 70 + i * 70, 150)
			if i < tramo:
				draw_circle(pc, 22, Color(0.4, 1.0, 0.6))
			else:
				draw_arc(pc, 22, 0, TAU, 32, Color(LILA_UI, 0.9), 4)
		# fallos: tres cruces pequenas debajo (rojas = gastadas); a la tercera se va
		for i in 3:
			var pf := Vector2(size.x * 0.5 - 40 + i * 40, 200)
			var cf := ROJO_UI if i < fallos else Color(1, 1, 1, 0.3)
			draw_line(pf + Vector2(-9, -9), pf + Vector2(9, 9), cf, 4.0)
			draw_line(pf + Vector2(-9, 9), pf + Vector2(9, -9), cf, 4.0)
		# cuenta atras 3, 2, 1 en grande
		if cuenta > 0.0:
			var n := ceili(cuenta)
			var fr := cuenta - floorf(cuenta)          # 1 -> 0 dentro de cada numero: crece y se desvanece
			var tam := int(150 + 60 * (1.0 - fr))
			var fuente := get_theme_default_font()
			var txt := str(n)
			var ancho_t := fuente.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, tam).x
			draw_string(fuente, Vector2(size.x * 0.5 - ancho_t * 0.5, size.y * 0.32), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, tam, Color(1, 1, 1, 0.35 + 0.65 * fr))
			draw_string(fuente, Vector2(size.x * 0.5 - 190, size.y * 0.32 + 60), "Pon el cursor en el carril", HORIZONTAL_ALIGNMENT_LEFT, -1, 30, Color(LILA_UI, 0.9))
		_cursor_calma()

	## Cursor propio de la calma: un "caparazon" de luz con 3 placas que giran;
	## verde y tranquilo dentro del carril, rojo y nervioso fuera, blanco en la cuenta atras
	func _cursor_calma() -> void:
		if cursor.x < -500.0:
			return
		var c := Color(0.4, 1.0, 0.6) if dentro else ROJO_UI
		if cuenta > 0.0:
			c = Color(1, 1, 1)
		var vel := 1.6 if dentro else 6.0
		var r := 22.0 + (2.0 * sin(t * 4.0) if dentro else 4.0 * sin(t * 18.0))
		draw_circle(cursor, r + 14.0, Color(c, 0.12))             # halo
		for i in 3:                                               # tres placas en arco, girando
			var a0 := t * vel + i * TAU / 3.0
			draw_arc(cursor, r, a0, a0 + TAU / 3.0 - 0.5, 12, Color(c, 0.95), 5.0, true)
		draw_circle(cursor, 5.0, c)                              # el punto que cuenta
		draw_arc(cursor, 9.0, 0, TAU, 20, Color(c, 0.6), 2.0, true)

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
			"calma": "CALMA", "captura": "CAPTURA", "capturado": "CAPTURADO", "escapa": "SIN SEÑAL"}.get(fase, ""), HORIZONTAL_ALIGNMENT_LEFT, -1, 52, 8, Color(0, 0, 0, 0.6))
		draw_string(f, Vector2(m + 14, m + 60), {"rastreo": "RASTREO", "aparicion": "CONTACTO",
			"calma": "CALMA", "captura": "CAPTURA", "capturado": "CAPTURADO", "escapa": "SIN SEÑAL"}.get(fase, ""), HORIZONTAL_ALIGNMENT_LEFT, -1, 52, COL)   # el modo del visor, a 52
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
				# la marea sube (arriba a la derecha)
				var col_m := ROJO_UI if marea > 0.8 else CIAN_UI
				_barra(f, Vector2(sz.x - m - 260, m + 62), 250, Ic.OLAS, marea, col_m)          # la marea
				if piedra.x > -900:
					var lat := 0.5 + 0.5 * sin(t * 7.0)
					draw_arc(piedra, piedra_r + 6 + 3 * lat, 0, TAU, 48, Color(LILA_UI, 0.8), 3)
					var tx := "¡CLIC!"                               # levantar la piedra
					var w := f.get_string_size(tx, HORIZONTAL_ALIGNMENT_LEFT, -1, 52).x
					draw_string_outline(f, piedra + Vector2(-w * 0.5, piedra_r + 60), tx, HORIZONTAL_ALIGNMENT_LEFT, -1, 52, 8, Color(0, 0, 0, 0.7))
					draw_string(f, piedra + Vector2(-w * 0.5, piedra_r + 60), tx, HORIZONTAL_ALIGNMENT_LEFT, -1, 52, LILA_UI)
			"calma", "captura":
				if punto.x > -900:
					if fase == "calma":
						_carril()
						# la bola: un aro que respira mas lento cuanto mas tranquilo estas
						var lat := 0.5 + 0.5 * sin(t * lerpf(9.0, 2.0, calma))
						draw_arc(punto, radio + 6 * lat, 0, TAU, 64, Color(LILA_UI, 0.35 + 0.3 * lat), 3)
					else:
						draw_arc(punto, radio, 0, TAU, 64, Color(COL, 0.3), 3)
						draw_arc(punto, radio, -PI / 2, -PI / 2 + TAU * captura, 64, Color(0.4, 1.0, 0.6), 9)
				var bw := 420.0
				var bp := Vector2(c.x - bw * 0.5, sz.y - m - 60)
				if fase == "calma":
					_barra(f, bp, bw, Ic.DIANA, calma, LILA_UI)          # calma: el tramo de carril que llevas
				else:
					_barra(f, bp, bw, "!", escape, ROJO_UI if escape > 0.7 else Color(1.0, 0.8, 0.4))
				# medidor de pulso: lo deprisa que mueves el raton (en la captura; en la calma manda el carril)
				if fase == "calma":
					return
				var pp := Vector2(c.x - bw * 0.5, sz.y - m - 14)
				draw_rect(Rect2(pp, Vector2(bw, 6)), Color(COL, 0.12))
				draw_rect(Rect2(pp, Vector2(bw * clampf(susto, 0.0, 1.0), 6)), ROJO_UI if susto > 0.75 else Color(COL, 0.7))

	const CIAN_UI := Color("#7fe8ff")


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
	if FileAccess.file_exists(PROGRESO):
		var dp = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if dp is Dictionary:
			_tutorial = not bool(dp.get("tutorial_poza", false))
	_mundo()
	_ui()
	bicho = Luchador.new()
	add_child(bicho)
	bicho.gain_db = -4.0
	bicho.cargar(base_dir.path_join(ISOPOD))
	bicho.visible = false
	_esconder()
	cam.position = OJO
	_decir("Busca bajo las piedras", "Apunta con el visor y sigue la señal. Clic para levantar una piedra.")
	_doctora("«Los Isopod se esconden bajo las piedras de las pozas. Date prisa: la marea está subiendo.»")
	_ayuda_fase("rastreo")
	_leer("rastreo", func():
		if not _auto:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED)


## Elige piedra (nunca una ya levantada ni la de antes) y vuelve a bajarlas todas
func _esconder() -> void:
	var antes := escondite
	var libres: Array = []
	for i in piedras.size():
		_bajar(i)
		if i != antes or piedras.size() == 1:
			libres.append(i)
	escondite = libres[_rng.randi() % libres.size()]
	marea = 0.0


# ===================================================================== mundo ====
const RUIDO_GLSL := """
float hash3(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float ruido3(vec3 x) {
	vec3 i = floor(x); vec3 f = fract(x); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash3(i), hash3(i + vec3(1, 0, 0)), f.x), mix(hash3(i + vec3(0, 1, 0)), hash3(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(hash3(i + vec3(0, 0, 1)), hash3(i + vec3(1, 0, 1)), f.x), mix(hash3(i + vec3(0, 1, 1)), hash3(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
"""

## La misma altura que dibuja el shader del suelo: roca de la costa con la poza hundida
const ALT_GLSL := """
float alt(vec2 p) {
	float d = length(p - vec2(%f, %f));
	float hoyo = smoothstep(%f, %f, d);
	float roca = 0.05 * sin(p.x * 1.7 + 0.4) * cos(p.y * 1.3) + 0.03 * sin(p.x * 4.1 - p.y * 3.3);
	float lejos = smoothstep(9.0, 16.0, length(p - vec2(0.0, -4.0)));
	return mix(-0.55, roca, hoyo) - lejos * 0.9;
}
"""


func _alt_glsl() -> String:
	return ALT_GLSL % [POZA.x, POZA.z, R_POZA - 0.9, R_POZA + 0.2]


func _suelo(x: float, z: float) -> float:
	var d := Vector2(x - POZA.x, z - POZA.z).length()
	var hoyo := smoothstep(R_POZA - 0.9, R_POZA + 0.2, d)
	var roca := 0.05 * sin(x * 1.7 + 0.4) * cos(z * 1.3) + 0.03 * sin(x * 4.1 - z * 3.3)
	var lejos := smoothstep(9.0, 16.0, Vector2(x, z + 4.0).length())
	return lerpf(-0.55, roca, hoyo) - lejos * 0.9


func _mundo() -> void:
	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color("#4f86c6")
	sm.sky_horizon_color = Color("#cfe3ee")
	sm.ground_bottom_color = Color("#1b3a48")
	sm.ground_horizon_color = Color("#9fc2cf")
	sky.sky_material = sm
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#8fa9bd")
	env.ambient_light_energy = 0.55
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.1
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.08
	env.adjustment_saturation = 1.15
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sol := DirectionalLight3D.new()
	sol.light_color = Color("#fff1dc")
	sol.light_energy = 1.25
	sol.shadow_enabled = true
	sol.directional_shadow_max_distance = 30.0
	sol.rotation_degrees = Vector3(-48, -35, 0)          # sol de manana, de lado: las piedras hacen sombra
	add_child(sol)
	cam = Camera3D.new()
	cam.fov = 62
	cam.far = 400.0
	add_child(cam)
	cam.current = true
	_costa()
	_agua()
	_mar()
	_piedras()
	_rocas_fondo()
	_algas()


func _costa() -> void:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(60, 60)
	pm.subdivide_width = 220; pm.subdivide_depth = 220
	mi.mesh = pm
	mi.position = Vector3(0, 0, -4)
	var sh := Shader.new()
	sh.code = "shader_type spatial;\n" + RUIDO_GLSL + _alt_glsl() + """
varying vec3 wp;
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX.y = alt(w.xz);
	float e = 0.08;
	float hx = alt(w.xz + vec2(e, 0.0)) - alt(w.xz - vec2(e, 0.0));
	float hz = alt(w.xz + vec2(0.0, e)) - alt(w.xz - vec2(0.0, e));
	NORMAL = normalize(vec3(-hx, 2.0 * e, -hz));
	wp = vec3(w.x, VERTEX.y, w.z);
}
void fragment() {
	float n = ruido3(wp * 1.6) * 0.6 + ruido3(wp * 7.0) * 0.4;
	vec3 roca = mix(vec3(0.2, 0.19, 0.2), vec3(0.36, 0.33, 0.3), n);
	// mojado y con verdina cerca del agua; lapas (puntitos pardos) en la roca seca
	float mojado = 1.0 - smoothstep(-0.12, 0.06, wp.y);
	vec3 verdina = mix(vec3(0.12, 0.25, 0.16), vec3(0.24, 0.36, 0.2), n);
	vec3 c = mix(roca, verdina, smoothstep(0.45, 0.7, ruido3(wp * 0.9)) * 0.6 + mojado * 0.3);
	c = mix(c, vec3(0.42, 0.37, 0.3), step(0.9, ruido3(wp * 26.0)) * (1.0 - mojado) * 0.6);
	c *= 1.0 - mojado * 0.35;
	ALBEDO = c;
	ROUGHNESS = mix(0.92, 0.35, mojado);
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	mi.material_override = m
	mi.extra_cull_margin = 4.0
	add_child(mi)


func _agua() -> void:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(R_POZA * 2.4, R_POZA * 2.4)
	pm.subdivide_width = 60; pm.subdivide_depth = 60
	mi.mesh = pm
	mi.position = Vector3(POZA.x, AGUA_Y, POZA.z)
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode depth_draw_always, cull_disabled;
uniform float tiempo = 0.0;
uniform sampler2D fondo : hint_screen_texture, filter_linear;
uniform sampler2D prof : hint_depth_texture;
varying vec3 wp;
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX.y += 0.006 * sin(w.x * 6.0 + tiempo * 1.7) * cos(w.z * 5.0 - tiempo * 1.3);
	wp = w;
}
void fragment() {
	vec2 rizo = vec2(sin(wp.x * 9.0 + TIME * 1.6), cos(wp.z * 8.0 - TIME * 1.3)) * 0.004;
	NORMAL = normalize(NORMAL + vec3(rizo.x * 40.0, 0.0, rizo.y * 40.0) * 0.08);
	// agua transparente: se ve el fondo de la poza, cada vez mas verdoso con la profundidad
	float zf = texture(prof, SCREEN_UV).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, zf, 1.0);
	float dist = -v.z / v.w + VERTEX.z;
	float k = clamp(dist * 1.6, 0.0, 1.0);
	vec3 bajo = texture(fondo, SCREEN_UV + rizo).rgb;
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	vec3 c = mix(bajo, bajo * vec3(0.55, 0.85, 0.8) + vec3(0.0, 0.05, 0.05), k * 0.8);
	float d = length(wp.xz - vec2(%f, %f));
	ALPHA = smoothstep(%f, %f, d);
	ALBEDO = mix(c, vec3(0.7, 0.85, 0.95), fres * 0.35);
	ROUGHNESS = 0.05;
	SPECULAR = 0.8;
}
""" % [POZA.x, POZA.z, R_POZA + 0.15, R_POZA - 0.1]
	agua_mat = ShaderMaterial.new()
	agua_mat.shader = sh
	mi.material_override = agua_mat
	add_child(mi)


## El mar al fondo, mas alla de las rocas (con olas que rompen de vez en cuando)
func _mar() -> void:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(600, 300)
	pm.subdivide_width = 120; pm.subdivide_depth = 60
	mi.mesh = pm
	mi.position = Vector3(0, -0.75, -160)
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
uniform float tiempo = 0.0;
varying vec3 wp;
float ola(vec2 p, float t) { return 0.12 * sin(p.x * 0.3 + t * 1.1) + 0.09 * sin(p.y * 0.4 - t * 1.4) + 0.05 * sin((p.x + p.y) * 0.9 + t * 2.0); }
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX.y += ola(w.xz, tiempo);
	float e = 0.4;
	NORMAL = normalize(vec3(-(ola(w.xz + vec2(e, 0.0), tiempo) - ola(w.xz - vec2(e, 0.0), tiempo)), 2.0 * e,
		-(ola(w.xz + vec2(0.0, e), tiempo) - ola(w.xz - vec2(0.0, e), tiempo))));
	wp = w;
}
void fragment() {
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	float espuma = smoothstep(0.85, 1.0, sin(wp.z * 0.5 + tiempo * 1.2 + sin(wp.x * 0.2) * 2.0)) * smoothstep(-40.0, -14.0, wp.z);
	ALBEDO = mix(mix(vec3(0.03, 0.2, 0.26), vec3(0.55, 0.72, 0.8), fres * 0.6), vec3(0.95), espuma * 0.8);
	ROUGHNESS = 0.08;
	SPECULAR = 0.7;
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	mi.material_override = m
	mi.set_meta("mar", true)
	add_child(mi)


func _material_roca(seca := true) -> ShaderMaterial:
	var sh := Shader.new()
	sh.code = "shader_type spatial;\n" + RUIDO_GLSL + """
uniform float semilla = 0.0;
varying vec3 wp;
varying vec3 wn;
void vertex() {
	vec3 d = normalize(VERTEX);
	float n = ruido3(d * 2.2 + semilla) * 0.3 + ruido3(d * 5.5 + semilla) * 0.12;
	VERTEX += NORMAL * (n - 0.2);
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}
void fragment() {
	float n = ruido3(wp * 3.0) * 0.6 + ruido3(wp * 11.0) * 0.4;
	vec3 roca = mix(vec3(0.2, 0.19, 0.21), vec3(0.4, 0.37, 0.36), n);
	float arriba = smoothstep(0.3, 0.85, wn.y + (n - 0.5) * 0.4);
	vec3 alga = mix(vec3(0.14, 0.3, 0.17), vec3(0.32, 0.42, 0.18), n);
	float bajo = 1.0 - smoothstep(-0.25, 0.08, wp.y);
	ALBEDO = mix(mix(roca, alga, arriba * 0.45), roca * 0.55, bajo * 0.6);
	ROUGHNESS = mix(0.9, 0.4, bajo);
}
"""
	var m := ShaderMaterial.new()
	m.shader = sh
	return m


## Piedras planas que se pueden levantar: en la orilla de la poza, en un abanico delante de ti
func _piedras() -> void:
	var mat := _material_roca()
	var n := 0
	var intentos := 0
	while n < N_PIEDRAS and intentos < 600:
		intentos += 1
		var ang := deg_to_rad(_rng.randf_range(-62.0, 62.0))
		var dist := _rng.randf_range(2.6, 7.4)
		var p := OJO + Vector3(sin(ang), 0, -cos(ang)) * dist
		p.y = 0.0
		var dp := Vector2(p.x - POZA.x, p.z - POZA.z).length()
		if dp < R_POZA - 0.35:
			continue                                   # dentro del agua honda, no
		var junto := false
		for q in piedras:
			if Vector2(q.pos.x - p.x, q.pos.z - p.z).length() < 1.7:
				junto = true
		if junto:
			continue
		var esc := Vector3(_rng.randf_range(1.0, 1.25), _rng.randf_range(0.3, 0.38), _rng.randf_range(0.8, 1.0))
		var y := _suelo(p.x, p.z)
		var pivote := Node3D.new()                      # gira por un borde al levantarla
		pivote.position = Vector3(p.x, y + 0.02, p.z)
		pivote.rotation.y = _rng.randf() * TAU
		add_child(pivote)
		var mi := MeshInstance3D.new()
		var sp := SphereMesh.new()
		sp.radial_segments = 28; sp.rings = 14
		mi.mesh = sp
		var mm := mat.duplicate() as ShaderMaterial
		mm.set_shader_parameter("semilla", float(n) * 7.3)
		mi.material_override = mm
		mi.scale = esc
		mi.position = Vector3(esc.x * 0.5, esc.y * 0.25, 0)
		var base := Node3D.new()
		base.position = Vector3(-esc.x * 0.5, 0, 0)
		pivote.add_child(base)
		base.add_child(mi)
		# hueco humedo debajo (se ve al levantarla)
		var hueco := MeshInstance3D.new()
		var cy := CylinderMesh.new()
		cy.top_radius = 0.5; cy.bottom_radius = 0.5; cy.height = 0.01
		hueco.mesh = cy
		hueco.scale = Vector3(esc.x * 0.95, 1, esc.z * 0.95)
		hueco.visible = false                            # solo se ve al levantar la piedra
		hueco.position = Vector3(0, 0.005, 0)
		var hm := StandardMaterial3D.new()
		hm.albedo_color = Color(0.13, 0.11, 0.1)
		hm.roughness = 0.3
		hueco.material_override = hm
		pivote.add_child(hueco)
		piedras.append({"nodo": pivote, "base": base, "hueco": hueco, "pos": pivote.position, "r": maxf(esc.x, esc.z) * 0.5,
			"levantada": false})
		n += 1


func _rocas_fondo() -> void:
	var mat := _material_roca()
	for i in 26:
		var ang := deg_to_rad(_rng.randf_range(-95.0, 95.0))
		var dist := _rng.randf_range(8.0, 17.0)
		var p := Vector3(sin(ang) * dist, 0, -cos(ang) * dist - 2.0)
		var mi := MeshInstance3D.new()
		var sp := SphereMesh.new()
		sp.radial_segments = 24; sp.rings = 12
		mi.mesh = sp
		var mm := mat.duplicate() as ShaderMaterial
		mm.set_shader_parameter("semilla", 50.0 + i * 3.1)
		mi.material_override = mm
		var s := _rng.randf_range(1.2, 3.4)
		mi.scale = Vector3(s, s * _rng.randf_range(0.45, 0.8), s * _rng.randf_range(0.7, 1.1))
		mi.position = Vector3(p.x, _suelo(p.x, p.z) - s * 0.15, p.z)
		mi.rotation.y = _rng.randf() * TAU
		add_child(mi)


## Algas de la poza: cintas verdes que se mecen en el fondo
func _algas() -> void:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode cull_disabled;
uniform float fase = 0.0;
void vertex() {
	float k = UV.y;
	VERTEX.x += sin(TIME * 1.3 + fase + VERTEX.y * 4.0) * 0.05 * (1.0 - k);
	VERTEX.z += cos(TIME * 1.1 + fase) * 0.03 * (1.0 - k);
}
void fragment() {
	ALBEDO = mix(vec3(0.2, 0.42, 0.18), vec3(0.08, 0.2, 0.1), UV.y);
	ROUGHNESS = 0.6;
}
"""
	for i in 40:
		var a := _rng.randf() * TAU
		var r := sqrt(_rng.randf()) * (R_POZA - 0.5)
		var p := POZA + Vector3(cos(a) * r, 0, sin(a) * r)
		var mi := MeshInstance3D.new()
		var qm := QuadMesh.new()
		var h := _rng.randf_range(0.18, 0.42)
		qm.size = Vector2(0.05, h)
		mi.mesh = qm
		var m := ShaderMaterial.new()
		m.shader = sh
		m.set_shader_parameter("fase", _rng.randf() * TAU)
		mi.material_override = m
		mi.position = Vector3(p.x, _suelo(p.x, p.z) + h * 0.5, p.z)
		mi.rotation.y = _rng.randf() * TAU
		add_child(mi)


# ======================================================================== UI ====
func _ui() -> void:
	var capa := CanvasLayer.new()
	add_child(capa)
	hud = Hud.new()
	hud.set_anchors_preset(Control.PRESET_FULL_RECT)
	hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	capa.add_child(hud)
	titulo = _label(capa, 0.2, 64, LILA)
	guia = _label(capa, 0.2, 20, Color(1, 1, 1, 0.85))
	guia.add_to_group("ayuda")                    # la explicacion de cada fase, en la ayuda (F1)
	guia.visible = FiltroPsp.en_ayuda(self)
	guia.offset_top = 56
	doctora = _label(capa, 0.86, 20, Color("#ffe2a8"))
	doctora.add_to_group("ayuda")                 # la radio de la Dra. Soler, en la ayuda (F1)
	doctora.visible = FiltroPsp.en_ayuda(self)
	ayuda_panel = PanelContainer.new()
	ayuda_panel.anchor_left = 1; ayuda_panel.anchor_right = 1; ayuda_panel.anchor_top = 0.5; ayuda_panel.anchor_bottom = 0.5
	ayuda_panel.offset_left = -470; ayuda_panel.offset_right = -60; ayuda_panel.offset_top = -40
	ayuda_panel.grow_vertical = Control.GROW_DIRECTION_BOTH
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.02, 0.06, 0.1, 0.72)
	sb.border_color = Color(LILA, 0.5)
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
	tsb.border_color = LILA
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
	bsb.bg_color = Color(LILA, 0.2)
	bsb.border_color = LILA
	bsb.set_border_width_all(2)
	bsb.set_corner_radius_all(10)
	tarjeta_btn.add_theme_stylebox_override("normal", bsb)
	var bsh := bsb.duplicate() as StyleBoxFlat
	bsh.bg_color = Color(LILA, 0.38)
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
	sfx_fallo = _player("sfx/fallo.wav", -6.0)
	sfx_bien = _player("sfx/calma_bien.wav", -14.0)
	if sfx_bien.stream is AudioStreamWAV:                  # en bucle mientras sigas dentro
		var w := sfx_bien.stream as AudioStreamWAV
		w.loop_mode = AudioStreamWAV.LOOP_FORWARD
		w.loop_begin = 0
		w.loop_end = w.data.size() / 2               # 16 bits mono: 2 bytes por muestra
	sfx_ola = _player("criaturas/propias/isopod_pup.sonidos/ola.wav", -20.0)
	var mp := base_dir.path_join("musica/prado.wav")
	if FileAccess.file_exists(mp):
		musica = AudioStreamPlayer.new()
		var st := AudioStreamWAV.load_from_file(mp)
		st.loop_mode = AudioStreamWAV.LOOP_FORWARD
		st.loop_end = st.data.size() / (2 * (2 if st.stereo else 1))
		musica.stream = st
		musica.volume_db = -8.0
		add_child(musica)
		musica.play()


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
	_velraton = 0.0
	if _al_cerrar.is_valid():
		_al_cerrar.call()


func _ayuda_fase(f: String) -> void:
	var t := ""
	match f:
		"rastreo":
			t = "CÓMO SE HACE · BAJO LAS PIEDRAS\n\n[RATÓN]  Mueve el ratón para mirar las piedras.\n\n[SEÑAL]  Más barras y pitidos más rápidos = le estás apuntando.\n\n[CLIC]  Clic sobre una piedra para levantarla.\n\n[MAREA]  Si la marea llega arriba, el agua lo cambia de piedra."
		"calma":
			t = "CÓMO SE HACE · CALMA\n\n[CARRIL]  Se ha cerrado en una bola. Pasa una onda suave, como una música tranquila: mantén el ratón DENTRO del carril, en la línea blanca.\n\n[TRAMOS]  La barra tarda 10 segundos en llenarse mientras estés dentro (oirás un zumbido tranquilo que sube de tono); si te sales, se vacía. Hay que llenarla 3 veces (los 3 puntos de arriba).\n\n[3 FALLOS]  Si te sales, chirría y se enfada: es un fallo (las cruces) y la barra se vacía. A la tercera, se va y hay que volver a buscarlo.\n\n[MÁS DIFÍCIL]  Cada tramo el carril va algo más deprisa (el ancho no cambia)."
		"captura":
			t = "CÓMO SE HACE · CAPTURA\n\n[SOLO]  No tienes que hacer nada: en cuanto queda abierto, se transforma en luz y ¡es tuyo!"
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


func _centro_iso() -> Vector3:
	return bicho.global_position + Vector3(0, 0.22 * bicho.escala, 0)


# ===================================================================== bucle ====
func _process(delta: float) -> void:
	_t += delta
	if fase != "calma":
		hud.cursor = Vector2(-999, -999)
		if Input.mouse_mode == Input.MOUSE_MODE_HIDDEN:
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	hud.t = _t
	agua_mat.set_shader_parameter("tiempo", _t)
	for c in get_children():
		if c is MeshInstance3D and c.has_meta("mar"):
			((c as MeshInstance3D).material_override as ShaderMaterial).set_shader_parameter("tiempo", _t)
	# lo deprisa que mueves el raton (px/s, suavizado)
	_velraton = lerpf(_velraton, _mov / maxf(delta, 0.001), clampf(delta * 8.0, 0.0, 1.0))
	_mov = 0.0
	_ola_t -= delta
	if _ola_t <= 0.0:
		_ola_t = _rng.randf_range(5.0, 9.0)
		if sfx_ola.stream:
			sfx_ola.pitch_scale = _rng.randf_range(0.8, 1.05)
			sfx_ola.play()
	match "" if _pausa else fase:
		"rastreo":
			_rastreo(delta)
		"calma":
			_calma(delta)
		"captura":
			_capturar(delta)
	_clic = false
	if fase == "rastreo":
		cam.rotation_degrees = Vector3(pitch, yaw, 0)
	elif bicho.visible:
		var mira := cam.global_transform.looking_at(_centro_iso(), Vector3.UP)
		cam.global_transform = cam.global_transform.interpolate_with(mira, clampf(delta * 2.5, 0, 1))
		cam.fov = lerpf(cam.fov, 46.0, clampf(delta * 1.5, 0, 1))      # el visor hace zoom sobre el
	# HUD
	hud.fase = fase
	hud.senal = senal
	hud.marea = marea
	hud.calma = calma
	hud.captura = captura
	hud.susto = _velraton / (SUSTO_CALMA if fase == "calma" else SUSTO_CAPTURA)
	var cp := _centro_iso()
	hud.punto = cam.unproject_position(cp) if bicho.visible and not cam.is_position_behind(cp) else Vector2(-999, -999)
	hud.radio = clampf(260.0 / maxf(cam.global_position.distance_to(cp), 0.5), 45.0, 150.0)
	if fase == "captura":
		var total := (grieta - _salida).length()
		hud.escape = 1.0 - Vector2(grieta.x - bicho.position.x, grieta.z - bicho.position.z).length() / maxf(total, 0.01)
	if fase == "rastreo" and apuntada >= 0:
		var pz: Vector3 = piedras[apuntada].pos + Vector3(0, 0.1, 0)
		hud.piedra = cam.unproject_position(pz)
		var lado := cam.unproject_position(pz + cam.global_transform.basis.x * piedras[apuntada].r)
		hud.piedra_r = absf(lado.x - hud.piedra.x) + 10.0
	else:
		hud.piedra = Vector2(-999, -999)
	hud.queue_redraw()
	if not _capturas.is_empty() and _t >= _capturas[0]:
		var dir := base_dir.path_join("capturas")
		DirAccess.make_dir_recursive_absolute(dir)
		get_viewport().get_texture().get_image().save_png(dir.path_join("poza_%04.1f.png" % _capturas[0]))
		_capturas.pop_front()


# ----------------------------------------------------------- BAJO LAS PIEDRAS ----
func _rastreo(delta: float) -> void:
	var objetivo: Vector3 = piedras[escondite].pos
	if _auto:
		var d := objetivo - cam.global_position
		var yo := rad_to_deg(atan2(-d.x, -d.z))
		var po := rad_to_deg(atan2(d.y, Vector2(d.x, d.z).length()))
		yaw = rad_to_deg(lerp_angle(deg_to_rad(yaw), deg_to_rad(yo), delta * 1.2))
		pitch = lerpf(pitch, po, delta * 1.2)
		_clic = senal > 0.97 and apuntada == escondite
	var fwd := -cam.global_transform.basis.z
	var ang := rad_to_deg(fwd.angle_to((objetivo - cam.global_position).normalized()))
	senal = pow(clampf(1.0 - ang / 55.0, 0.0, 1.0), 1.4)
	# piedra apuntada: la mas cercana al centro del visor (dentro de su tamano aparente)
	apuntada = -1
	var mejor := 999.0
	for i in piedras.size():
		if piedras[i].levantada:
			continue
		var hacia: Vector3 = piedras[i].pos - cam.global_position
		var a := rad_to_deg(fwd.angle_to(hacia.normalized()))
		var tam := rad_to_deg(atan(piedras[i].r / hacia.length())) + 2.5
		if a < tam and a < mejor:
			mejor = a
			apuntada = i
	_beep_t -= delta
	if _beep_t <= 0.0:
		_beep_t = lerpf(1.1, 0.1, senal)
		sfx_beep.pitch_scale = 0.8 + senal * 0.9
		sfx_beep.play()
	marea += delta / T_MAREA
	if marea >= 1.0:
		_sube_marea()
	elif _clic and apuntada >= 0:
		_levantar(apuntada)


func _levantar(i: int) -> void:
	var p: Dictionary = piedras[i]
	p.levantada = true
	p.hueco.visible = true
	var tw := create_tween()
	tw.tween_property(p.base, "rotation:z", deg_to_rad(-70.0), 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	if i == escondite:
		_aparecer()
		return
	sfx_fallo.play()
	# frio / templado / caliente: lo cerca que esta de la buena
	var d: float = (p.pos - piedras[escondite].pos).length()
	var pista := "Frío…" if d > 3.2 else ("Templado" if d > 1.8 else "¡Caliente!")
	_decir("Nada bajo esta piedra", pista + "  ·  la señal viene de otro sitio")
	_callar(1.6)
	marea = minf(marea + 0.06, 0.99)                    # cada piedra cuesta tiempo


func _bajar(i: int) -> void:
	var p: Dictionary = piedras[i]
	if p.levantada:
		p.levantada = false
		var tw := create_tween()
		tw.tween_property(p.base, "rotation:z", 0.0, 0.5).set_trans(Tween.TRANS_SINE)
		tw.tween_callback(func(): p.hueco.visible = false)


func _sube_marea() -> void:
	flash.color = Color(0.7, 0.9, 1.0, 0.45)
	create_tween().tween_property(flash, "color:a", 0.0, 0.8)
	sfx_ola.volume_db = -8.0
	sfx_ola.play()
	create_tween().tween_property(sfx_ola, "volume_db", -20.0, 3.0)
	_esconder()
	_decir("¡Ha subido la marea!", "El agua lo ha movido a otra piedra")
	_doctora("«Las olas lo han cambiado de sitio. Vuelve a seguir la señal… y no te entretengas.»")
	_callar(2.5)


# ----------------------------------------------------------------- APARICION ----
var _salida := Vector3.ZERO                            # donde se abre la bola (en la poza)


func _aparecer() -> void:
	fase = "aparicion"
	senal = 0.0
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var pie: Vector3 = piedras[escondite].pos
	bicho.position = Vector3(pie.x, _suelo(pie.x, pie.z), pie.z)
	var hacia_cam: Vector3 = cam.global_position - bicho.position
	bicho.rotation.y = atan2(hacia_cam.x, hacia_cam.z)
	bicho.visible = true
	_poner_brillo()
	_brillo(0.6)
	create_tween().tween_method(_brillo, 0.6, 0.0, 1.0)
	bicho.reproducir("idle_action", 1.4)
	bicho._sfx("burbujas", 0.0)
	_decir("¡Un Isopod salvaje!", "")
	_ayuda_fase("")
	_doctora("«¡Ahí está! Uy… se ha asustado. Tranquilo, no le hagas movimientos bruscos.»")
	# se asusta, se enrosca y rueda hasta la poza
	_salida = POZA + Vector3(_rng.randf_range(-0.6, 0.6), 0, _rng.randf_range(0.3, 0.9))
	_salida.y = _suelo(_salida.x, _salida.z)
	var tw := create_tween()
	tw.tween_interval(1.1)
	tw.tween_callback(func():
		bicho.reproducir("shield", 1.0, 0.15)
		bicho._sfx("sacudida", -2.0))
	tw.tween_interval(0.5)
	tw.tween_method(_rodar.bind(bicho.position, _salida), 0.0, 1.0, 1.4).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	tw.tween_callback(func():
		bicho._sfx("salpicon", 0.0)
		_empieza_calma())


## La bola rueda de a hasta b (gira sobre su centro, no sobre los pies)
func _rodar(k: float, a: Vector3, b: Vector3) -> void:
	var p := a.lerp(b, k)
	p.y = maxf(_suelo(p.x, p.z), lerpf(a.y, b.y, k))
	bicho.position = p
	var dist := Vector2(b.x - a.x, b.z - a.z).length() * k
	_rueda = dist / maxf(_rueda_h * bicho.escala, 0.05)
	var dir := Vector3(b.x - a.x, 0, b.z - a.z).normalized()
	bicho.rotation.y = atan2(dir.x, dir.z)
	_girar_bola(_rueda)


func _girar_bola(a: float) -> void:
	var h := Vector3(0, _rueda_h * bicho.escala, 0)
	var rb := Basis(Vector3.RIGHT, a)
	bicho.cuerpo.transform = Transform3D(rb * Basis.from_scale(Vector3.ONE * bicho.escala), h - rb * h)


# --------------------------------------------------------------------- CALMA ----
func _empieza_calma() -> void:
	fase = "calma"
	calma = 0.0
	tramo = 0
	fallos = 0
	_estaba_dentro = true
	hud.fallos = 0
	hud.gracia = 0.0
	hud.nueva_forma(_rng)
	hud.carril_t = 0.0
	_arranca_cuenta()
	_girar_bola(0.0)
	var hacia_cam: Vector3 = cam.global_position - bicho.position
	bicho.rotation.y = atan2(hacia_cam.x, hacia_cam.z)
	bicho.reproducir("shield", 1.0, 0.1)
	_decir("Se ha cerrado en una bola", "Mantén el ratón dentro del carril de la música")
	_callar(3.0)
	_ayuda_fase("calma")
	_leer("calma", func(): pass)


## 3, 2, 1: el carril se queda quieto, el raton se coloca en el centro del carril y aun no cuenta nada
func _arranca_cuenta() -> void:
	_cuenta = CUENTA_ATRAS
	hud.cuenta = _cuenta
	_estaba_dentro = true
	sfx_bien.stop()
	if not _auto:
		Input.mouse_mode = Input.MOUSE_MODE_HIDDEN         # se ve el cursor propio de la calma
		var x: float = hud.size.x * 0.5
		get_viewport().warp_mouse(Vector2(x, hud.onda(x)))
	sfx_beep.play()


func _calma(delta: float) -> void:
	if _cuenta > 0.0:                                     # cuenta atras: el carril esta quieto y nada cuenta
		var antes := ceili(_cuenta)
		_cuenta = maxf(0.0, _cuenta - delta)
		hud.cuenta = _cuenta
		var r0 := get_viewport().get_mouse_position()
		hud.cursor = r0
		hud.cursor_x = clampf(r0.x, 0.0, hud.size.x)
		hud.dentro = absf(r0.y - hud.onda(hud.cursor_x)) < float(hud.carril_ancho) * 0.5
		if ceili(_cuenta) != antes:
			if _cuenta > 0.0:
				sfx_beep.play()
			else:                                         # ¡ya!: medio segundo de margen por si estabas en el borde
				hud.gracia = 0.5
				_estaba_dentro = hud.dentro
				sfx_captura.play()
		return
	var k := mini(tramo, TRAMOS - 1)
	hud.carril_t += delta * float(CARRIL_VEL[k])
	hud.carril_ancho = float(CARRIL_ANCHO[k])
	hud.tramo = tramo
	var raton := get_viewport().get_mouse_position()
	hud.cursor = raton
	hud.cursor_x = clampf(raton.x, 0.0, hud.size.x)
	var cy: float = hud.onda(hud.cursor_x)         # se mide el carril justo donde esta el cursor
	var dentro: bool = absf(raton.y - cy) < float(hud.carril_ancho) * 0.5
	hud.gracia = maxf(0.0, hud.gracia - delta)
	if _auto:
		dentro = true
	hud.dentro = dentro
	if dentro:
		calma += delta / T_TRAMO
		# vas bien: suena un zumbido tranquilo que sube de tono a medida que se llena la barra
		sfx_bien.pitch_scale = lerpf(0.9, 1.35, clampf(calma, 0.0, 1.0))
		if not sfx_bien.playing:
			sfx_bien.play()
	else:
		sfx_bien.stop()                                         # fuera del carril: el tramo se VACIA y la bola tiembla
		calma = 0.0
		_temblor = maxf(_temblor, 0.4)
		if _estaba_dentro and hud.gracia <= 0.0:  # te acabas de salir: chirria, se enfada y es un FALLO al momento
			_se_enfada()
			if fallos >= FALLOS_MAX:
				_estaba_dentro = false
				_escapa(true)
				return
	_estaba_dentro = dentro
	if calma >= 1.0 and tramo < TRAMOS - 1:      # tramo completado: un poco mas tranquilo
		tramo += 1
		calma = 0.0
		bicho._sfx("burbujas", -8.0)
		_decir("¡Se está calmando!", "%d / %d" % [tramo, TRAMOS])
		_callar(1.5)
		return
	# la bola tiembla cuando le asustas y "respira" cuando esta tranquilo
	_temblor = maxf(0.0, _temblor - delta)
	var tiembla := sin(_t * 40.0) * 0.08 * _temblor
	bicho.cuerpo.rotation.z = tiembla
	if _clic:
		bicho._sfx("sacudida", -6.0)
	if calma >= 1.0:
		tramo = TRAMOS
		hud.tramo = tramo
		_se_abre()


## Te has salido del carril: la bola chirria y se sacude enfadada, y cuenta como un fallo
func _se_enfada() -> void:
	fallos += 1
	hud.fallos = fallos
	sfx_fallo.play()
	bicho._sfx("bicho_chasquido", 0.0)            # el chirrido
	bicho._sfx("sacudida", -2.0)
	_temblor = 1.0                                # sacudida fuerte
	hud.nueva_forma(_rng)                         # el carril vuelve a aparecer con otra forma
	hud.gracia = GRACIA_FALLO                     # un respiro para volver a meterte dentro
	bicho.reproducir("shield", 1.4, 0.05)
	if fallos < FALLOS_MAX:
		_decir("¡Se ha enfadado!", "Fallo %d / %d · el tramo vuelve a empezar" % [fallos, FALLOS_MAX])
		_callar(1.5)


func _se_abre() -> void:
	fase = "aparicion"
	sfx_bien.stop()
	bicho.cuerpo.rotation.z = 0.0
	_girar_bola(0.0)
	bicho.reproducir("idle_action", 1.0, 0.3)
	bicho._sfx("burbujas", -2.0)
	_decir("¡Se está abriendo!", "")
	_doctora("«Bien… ya confía en ti. Va a salir a curiosear: ¡captúralo antes de que se meta en una grieta!»")
	# la grieta: en el borde de la poza, hacia el lado contrario a ti
	var lado := 1.0 if _rng.randf() < 0.5 else -1.0
	grieta = POZA + Vector3(lado * (R_POZA - 0.3), 0, -0.9)
	grieta.y = _suelo(grieta.x, grieta.z)
	_salida = bicho.position
	get_tree().create_timer(1.6).timeout.connect(func():
		_ayuda_fase("captura")
		_leer("captura", _empieza_captura))


# ------------------------------------------------------------------- CAPTURA ----
func _empieza_captura() -> void:
	fase = "captura"
	captura = 0.0
	_velraton = 0.0
	var d: Vector3 = grieta - bicho.position
	bicho.rotation.y = atan2(d.x, d.z)
	bicho.reproducir("walk", 0.7, 0.3)
	_pulsado = false
	get_tree().create_timer(1.2).timeout.connect(func():       # se CAPTURA SOLO: sin clic, se transforma en luz
		if fase == "captura":
			_capturado())
	_decir("¡Se ha abierto!", "")
	_callar(2.5)


func _capturar(delta: float) -> void:
	# camina hacia la grieta
	var d: Vector3 = Vector3(grieta.x - bicho.position.x, 0, grieta.z - bicho.position.z)
	if d.length() < 0.08:
		_escapa()
		return
	var p: Vector3 = bicho.position + d.normalized() * VEL_ISO * delta
	p.y = _suelo(p.x, p.z)
	bicho.position = p
	bicho.rotation.y = lerp_angle(bicho.rotation.y, atan2(d.x, d.z), clampf(delta * 3.0, 0, 1))
	# (se captura solo en cuanto se abre: no da tiempo a llegar a la grieta)


## Un tiron brusco: se vuelve a cerrar en bola (pierde algo de lo que llevabas)
func _asustado() -> void:
	sustos += 1
	sfx_bien.stop()
	sfx_escaneo.stop()
	sfx_fallo.play()
	captura *= 0.5
	_brillo(0.0)
	_decir("¡Lo has asustado!", "Otra vez en bola… calma")
	_callar(2.0)
	fase = "calma"
	calma = 0.0
	_arranca_cuenta()
	bicho.reproducir("shield", 1.4, 0.08)
	bicho._sfx("sacudida", -2.0)


func _escapa(por_fallos := false) -> void:
	fase = "escapa"
	sfx_bien.stop()
	_pulsado = false
	sfx_escaneo.stop()
	_brillo(0.0)
	bicho._sfx("salpicon", -2.0)
	var tw := create_tween()
	tw.tween_property(bicho.cuerpo, "scale", Vector3.ONE * 0.01, 0.4)
	tw.tween_callback(func():
		bicho.visible = false
		bicho.cuerpo.scale = Vector3.ONE * bicho.escala)
	if por_fallos:
		_decir("Se ha ido…", "Te has salido del carril %d veces: búscalo otra vez" % FALLOS_MAX)
		_doctora("«Lo has asustado demasiado y se ha escondido. Sigue la señal y esta vez no te salgas del camino.»")
	else:
		_decir("Se ha metido en la grieta…", "Ha salido por debajo de las rocas: búscalo otra vez")
		_doctora("«¡Casi! Haz clic sobre él antes de que llegue a la grieta. Vuelve a seguir la señal.»")
	var re := create_tween()
	re.tween_interval(3.0)
	re.tween_property(fundido, "color:a", 1.0, 0.5)
	re.tween_callback(func():
		_esconder()
		captura = 0.0
		cam.fov = 62.0
		cam.position = OJO
		pitch = -24.0
		yaw = 0.0
		fase = "rastreo"
		_decir("Busca bajo las piedras", "Sigue la señal")
		_callar(2.5)
		if not _auto:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED)
	re.tween_property(fundido, "color:a", 0.0, 0.5)


func _capturado() -> void:
	fase = "capturado"
	_pulsado = false
	sfx_captura.play()
	captura = 1.0
	_poner_brillo()
	CapturaLuz.transformar(self, bicho, _centro_iso(), LILA, _brillo, func():      # se transforma en luz y estalla
		bicho.visible = false
		flash.color = Color(1, 1, 1, 0.8)
		create_tween().tween_property(flash, "color:a", 0.0, 0.9)
		CapturaLuz.cartel(flash.get_parent(), "Isopod", "+%d chispas" % _premio())
		_decir("", "")
		_ayuda_fase("")
		_doctora("«¡Un Isopod! Con paciencia se consigue todo. Ya lo tienes en el bestiario.»"))
	_guardar()
	var fin := create_tween()
	fin.tween_interval(6.5)                          # la transformacion en luz (~1,8 s) y el cartel
	fin.tween_property(fundido, "color:a", 1.0, 1.0)
	if musica:                                       # la musica sigue hasta el fundido
		fin.parallel().tween_property(musica, "volume_db", -80.0, 1.0)
	fin.tween_callback(func():
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		if _nuevo:                                   # NUEVO Luminimal: a su ficha del catalogo, con la musica de captura
			Engine.set_meta("cat_nuevo", "isopod")
			get_tree().change_scene_to_file("res://catalogo.tscn")
		else:
			get_tree().change_scene_to_file("res://mapa.tscn"))


## Mas chispas si no lo asustaste ni una vez
func _premio() -> int:
	return 30 + 10 * maxi(0, 3 - sustos)


func _poner_brillo() -> void:
	if not _overlay_mats.is_empty():
		return
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never;
uniform float k = 0.0;
void fragment() {
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 1.5);
	ALBEDO = mix(vec3(0.8, 0.65, 1.0), vec3(1.0), k) * (k * 1.6 + rim * k * 2.0);
}
"""
	for mi in bicho.model.find_children("*", "MeshInstance3D", true, false):
		var m := ShaderMaterial.new()
		m.shader = sh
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
	var ya := bool(d.get("isopod", false))
	_nuevo = not ya
	d["isopod"] = true
	d["tutorial_poza"] = true
	d["chispas"] = int(d.get("chispas", 0)) + (_premio() if not ya else 10)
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
	if event is InputEventMouseMotion:
		var mm := event as InputEventMouseMotion
		_mov += mm.relative.length()
		if fase == "rastreo" and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			yaw -= mm.relative.x * 0.12
			pitch = clampf(pitch - mm.relative.y * 0.12, -70.0, 15.0)
	elif event is InputEventMouseButton and (event as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT:
		_pulsado = (event as InputEventMouseButton).pressed
		if _pulsado:
			_clic = true
