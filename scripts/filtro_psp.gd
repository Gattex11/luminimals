extends CanvasLayer
## FILTRO PSP: los LUMINIMALS y los VIDEOS se ven como en una PSP de las de antes (el resto del juego, normal).
## Se pixelan a su resolucion (272 lineas de alto en la pantalla) y el color baja a 16 bits (5-6-5) con el
## tramado ordenado que usaba la consola. A las criaturas se les pone con pixelar() (una pasada mas de su
## material, que lee la pantalla: lo que tapa una caja sigue tapado) y a los videos con material_video().
## Se instala UNA vez como hijo de la raiz del arbol (asi sobrevive a los cambios de escena; lo hace el menu)
## y se enciende o apaga desde el menu de inicio o en cualquier momento con F9. F1 abre el MODO AYUDA: los
## textos que explican cada icono (grupo "ayuda", ver texto_ayuda) se ven y el filtro se quita mientras. Se recuerda en
## user://ajustes.json ("filtro_psp"). Pruebas: --psp lo fuerza encendido, --ayuda abre la ayuda.

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const AJUSTES := "user://ajustes.json"
const NOMBRE := "FiltroPSP"

const SHADER := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pantalla : hint_screen_texture, filter_linear;
uniform float alto = 272.0;          // lineas de la PSP

// tramado ordenado 4x4 (Bayer), de -0.5 a 0.5
float bayer(vec2 p) {
	int x = int(mod(p.x, 4.0));
	int y = int(mod(p.y, 4.0));
	int m[16] = int[](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
	return float(m[y * 4 + x]) / 16.0 - 0.47;
}

void fragment() {
	vec2 tam = 1.0 / SCREEN_PIXEL_SIZE;
	vec2 res = vec2(floor(alto * tam.x / tam.y + 0.5), alto);      // 480 x 272 en 16:9
	vec2 celda = floor(SCREEN_UV * res);
	vec2 c = (celda + 0.5) / res;
	vec2 d = 0.25 / res;                                             // media de 4 muestras: se reduce, no se salta
	vec3 col = (texture(pantalla, c + vec2(-d.x, -d.y)).rgb + texture(pantalla, c + vec2(d.x, -d.y)).rgb
		+ texture(pantalla, c + vec2(-d.x, d.y)).rgb + texture(pantalla, c + vec2(d.x, d.y)).rgb) * 0.25;
	// color de 16 bits (5-6-5) con tramado
	vec3 niveles = vec3(31.0, 63.0, 31.0);
	col = floor(col * niveles + 0.5 + bayer(celda) * 0.9) / niveles;
	COLOR = vec4(clamp(col, 0.0, 1.0), 1.0);
}
"""

const SHADER_3D := """
shader_type spatial;
render_mode unshaded, fog_disabled, depth_draw_never, cull_back, shadows_disabled;
uniform sampler2D pantalla : hint_screen_texture, filter_linear;
uniform float celda = 4.0;            // pixeles de pantalla por pixel de la PSP
uniform float on = 1.0;

float bayer(vec2 p) {
	int x = int(mod(p.x, 4.0));
	int y = int(mod(p.y, 4.0));
	int m[16] = int[](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
	return float(m[y * 4 + x]) / 16.0 - 0.47;
}

void fragment() {
	if (on < 0.5) {
		discard;
	}
	vec2 vp = VIEWPORT_SIZE;
	vec2 cel = floor(FRAGCOORD.xy / celda);
	vec2 c = (cel + 0.5) * celda / vp;
	vec2 d = 0.25 * celda / vp;
	vec3 col = (texture(pantalla, c + vec2(-d.x, -d.y)).rgb + texture(pantalla, c + vec2(d.x, -d.y)).rgb
		+ texture(pantalla, c + vec2(-d.x, d.y)).rgb + texture(pantalla, c + vec2(d.x, d.y)).rgb) * 0.25;
	vec3 s = pow(max(col, vec3(0.0)), vec3(1.0 / 2.2));             // se cuantiza como en la consola (sRGB)
	vec3 niveles = vec3(31.0, 63.0, 31.0);
	s = floor(s * niveles + 0.5 + bayer(cel) * 0.9) / niveles;
	ALBEDO = pow(clamp(s, 0.0, 1.0), vec3(2.2));
}
"""

const SHADER_VIDEO := """
shader_type canvas_item;
uniform float celda = 4.0;
uniform float on = 1.0;

float bayer(vec2 p) {
	int x = int(mod(p.x, 4.0));
	int y = int(mod(p.y, 4.0));
	int m[16] = int[](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
	return float(m[y * 4 + x]) / 16.0 - 0.47;
}

void fragment() {
	if (on < 0.5) {
		COLOR = texture(TEXTURE, UV);
	} else {
		vec2 cel = floor(FRAGCOORD.xy / celda);
		vec2 dc = (cel + 0.5) * celda - FRAGCOORD.xy;
		vec2 uv = UV + dc.x * dFdx(UV) + dc.y * dFdy(UV);
		vec3 col = texture(TEXTURE, uv).rgb;
		vec3 niveles = vec3(31.0, 63.0, 31.0);
		col = floor(col * niveles + 0.5 + bayer(cel) * 0.9) / niveles;
		COLOR = vec4(clamp(col, 0.0, 1.0), 1.0);
	}
}
"""

static var _mat_3d: ShaderMaterial
static var _mat_video: ShaderMaterial


## La pasada PSP de las criaturas (una para todas: se enciende y apaga a la vez)
static func material_3d() -> ShaderMaterial:
	if _mat_3d == null:
		_mat_3d = ShaderMaterial.new()
		_mat_3d.shader = Shader.new()
		_mat_3d.shader.code = SHADER_3D
		_mat_3d.render_priority = 1
		_mat_3d.set_shader_parameter("on", 1.0 if _leer() else 0.0)
	return _mat_3d


## El material de los videos (VideoStreamPlayer.material)
static func material_video() -> ShaderMaterial:
	if _mat_video == null:
		_mat_video = ShaderMaterial.new()
		_mat_video.shader = Shader.new()
		_mat_video.shader.code = SHADER_VIDEO
		_mat_video.set_shader_parameter("on", 1.0 if _leer() else 0.0)
	return _mat_video


## Pone la pasada PSP en todas las mallas de una criatura (despues de que tenga sus materiales)
static func pixelar(raiz: Node) -> void:
	var psp := material_3d()
	for mi in raiz.find_children("*", "MeshInstance3D", true, false):
		var m := mi as MeshInstance3D
		if m.mesh == null:
			continue
		for s in m.mesh.get_surface_count():
			var mat: Material = m.get_active_material(s)
			if mat == null:
				continue
			var ya := false
			while mat.next_pass != null:
				if mat.next_pass == psp:
					ya = true
					break
				mat = mat.next_pass
			if not ya:
				mat.next_pass = psp


var activo := false                # el filtro esta puesto (F9 / menu)
var ayuda := false                 # modo AYUDA (F1 / boton ?): se ven los textos que explican cada icono, sin filtro
var _sin_filtro: Node              # pantalla llena de texto (el laboratorio): sin filtro mientras este abierta
var _rect: ColorRect
var _aviso: Label
var _cartel: Label
var _t_aviso := 0.0


## Lo pone en la raiz del arbol si aun no esta (lo llama el menu de inicio). Devuelve el filtro.
static func instalar(desde: Node) -> Node:
	var raiz := desde.get_tree().root
	var ya := raiz.get_node_or_null(NOMBRE)
	if ya:
		return ya
	var f = load("res://scripts/filtro_psp.gd").new()
	f.name = NOMBRE
	raiz.add_child.call_deferred(f)
	return f


static func _de(desde: Node) -> Node:
	return desde.get_tree().root.get_node_or_null(NOMBRE) if desde.is_inside_tree() else null


## Pantallas con mucho texto (listas, buscador...): el filtro se quita mientras `escena` siga abierta
static func sin_filtro(escena: Node) -> void:
	var f = _de(escena)
	if f:
		f._sin_filtro = escena
		f._aplicar()
		escena.tree_exited.connect(func():
			if is_instance_valid(f) and f._sin_filtro == escena:
				f._sin_filtro = null
				f._aplicar())


## Abre o cierra la ayuda desde el juego (p. ej. la tarjeta del tutorial: se lee sin filtro)
static func ayuda_auto(desde: Node, si: bool) -> void:
	var f = _de(desde)
	if f:
		f.poner_ayuda(si)
	else:
		desde.get_tree().call_group("ayuda", "set_visible", si)


## Si esta encendido (para el boton del menu)
static func encendido(desde: Node) -> bool:
	var f = _de(desde)
	return f.activo if f else _leer()


## Si el modo ayuda esta abierto
static func en_ayuda(desde: Node) -> bool:
	var f = _de(desde)
	return f != null and f.ayuda


## Texto que EXPLICA un icono: solo se ve en el modo ayuda (F1). Va en el grupo "ayuda".
static func texto_ayuda(t: String, tam := 15, col := Color(1, 1, 1, 0.9)) -> Label:
	var l := Label.new()
	l.text = t
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", col)
	l.add_to_group("ayuda")
	l.visible = false
	l.ready.connect(func(): l.visible = en_ayuda(l))
	return l


## Boton "?" que abre y cierra el modo ayuda
static func boton_ayuda(desde: Node) -> Button:
	var b := Button.new()
	b.text = "?"
	b.tooltip_text = "Ayuda (F1)"
	b.custom_minimum_size = Vector2(72, 72)
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_size_override("font_size", 52)
	b.pressed.connect(func():
		var f = _de(b)
		if f:
			f.poner_ayuda(not f.ayuda)
		else:                                           # sin filtro instalado (escena lanzada sola): solo los textos
			var si := true
			for n in b.get_tree().get_nodes_in_group("ayuda"):
				si = not n.visible
				break
			b.get_tree().call_group("ayuda", "set_visible", si))
	return b


static func _leer() -> bool:
	if FileAccess.file_exists(AJUSTES):
		var d = JSON.parse_string(FileAccess.get_file_as_string(AJUSTES))
		if d is Dictionary:
			return bool(d.get("filtro_psp", true))          # por defecto, con filtro PSP
	return true


func _ready() -> void:
	layer = 120                                  # encima de todo lo del juego
	process_mode = Node.PROCESS_MODE_ALWAYS     # tambien con el juego en pausa
	_rect = ColorRect.new()
	_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var m := ShaderMaterial.new()
	m.shader = Shader.new()
	m.shader.code = SHADER
	_rect.material = m
	add_child(_rect)
	_aviso = Label.new()
	_aviso.add_theme_font_size_override("font_size", 52)
	_aviso.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	_aviso.add_theme_constant_override("outline_size", 8)
	_aviso.position = Vector2(24, 18)
	_aviso.modulate.a = 0.0
	_aviso.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_aviso)
	_cartel = Label.new()                        # mientras dura la ayuda
	_cartel.text = "?  AYUDA   ·   F1 para cerrar"         # sin filtro mientras dura: se lee bien
	_cartel.add_theme_font_size_override("font_size", 28)
	_cartel.add_theme_color_override("font_color", Color("#ffe27a"))
	_cartel.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	_cartel.add_theme_constant_override("outline_size", 8)
	_cartel.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_cartel.offset_left = -300; _cartel.offset_right = 300; _cartel.offset_top = -52; _cartel.offset_bottom = -12
	_cartel.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_cartel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_cartel.visible = false
	add_child(_cartel)
	activo = _leer() or OS.get_cmdline_user_args().has("--psp")
	_aplicar()
	if OS.get_cmdline_user_args().has("--ayuda"):          # pruebas: con la ayuda abierta
		get_tree().create_timer(1.0).timeout.connect(poner_ayuda.bind(true))


func _aplicar() -> void:
	_rect.visible = false                         # (ya no se filtra la pantalla entera: solo criaturas y videos)
	var on := 1.0 if activo and not ayuda and not is_instance_valid(_sin_filtro) else 0.0   # con la ayuda abierta, sin filtro
	material_3d().set_shader_parameter("on", on)
	material_video().set_shader_parameter("on", on)
	_cartel.visible = ayuda


## Enciende o apaga el filtro, lo recuerda y lo dice un momento en pantalla
func poner(si: bool) -> void:
	activo = si
	var d := {}
	if FileAccess.file_exists(AJUSTES):
		var p = JSON.parse_string(FileAccess.get_file_as_string(AJUSTES))
		if p is Dictionary:
			d = p
	d["filtro_psp"] = si
	var f := FileAccess.open(AJUSTES, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(d))
	_aviso.text = "PSP %s" % (Ic.OK if si else Ic.NO)            # F9
	_t_aviso = 1.8
	_aplicar()


## Abre o cierra el modo ayuda: los textos del grupo "ayuda" de la escena se ven, y el filtro se quita mientras
func poner_ayuda(si: bool) -> void:
	ayuda = si
	get_tree().call_group("ayuda", "set_visible", si)
	_aplicar()


func _process(delta: float) -> void:
	var celda := maxf(get_viewport().get_visible_rect().size.y / 272.0, 1.0)   # 272 lineas, como la PSP
	material_3d().set_shader_parameter("celda", celda)
	material_video().set_shader_parameter("celda", celda)
	if _t_aviso > 0.0:
		_t_aviso -= delta
		_aviso.modulate.a = clampf(_t_aviso / 0.4, 0.0, 1.0)


func _input(e: InputEvent) -> void:
	var k := e as InputEventKey
	if k and k.pressed and not k.echo:
		if k.keycode == KEY_F9:
			poner(not activo)
			get_viewport().set_input_as_handled()
		elif k.keycode == KEY_F1:
			poner_ayuda(not ayuda)
			get_viewport().set_input_as_handled()
