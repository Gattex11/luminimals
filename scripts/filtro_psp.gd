extends CanvasLayer
## FILTRO PSP: todo el juego (3D y menus) se ve como en una PSP de las de antes. La pantalla se reduce a su
## resolucion (272 lineas de alto, el ancho segun la ventana: 480 en 16:9), sin suavizar los pixeles al
## volver a agrandarla, y el color baja a 16 bits (5-6-5) con el tramado ordenado que usaba la consola.
## Se instala UNA vez como hijo de la raiz del arbol (asi sobrevive a los cambios de escena; lo hace el menu)
## y se enciende o apaga desde el menu de inicio o en cualquier momento con F9. Se recuerda en
## user://ajustes.json ("filtro_psp"). Pruebas: --psp lo fuerza encendido.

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

var _rect: ColorRect
var _aviso: Label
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


## Si esta encendido (para el boton del menu)
static func encendido(desde: Node) -> bool:
	var f := desde.get_tree().root.get_node_or_null(NOMBRE)
	if f:
		return f.visible and f._rect.visible
	return _leer()


static func _leer() -> bool:
	if FileAccess.file_exists(AJUSTES):
		var d = JSON.parse_string(FileAccess.get_file_as_string(AJUSTES))
		if d is Dictionary:
			return bool(d.get("filtro_psp", false))
	return false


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
	_aviso.add_theme_font_size_override("font_size", 22)
	_aviso.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	_aviso.add_theme_constant_override("outline_size", 8)
	_aviso.position = Vector2(24, 18)
	_aviso.modulate.a = 0.0
	add_child(_aviso)
	visible = _leer() or OS.get_cmdline_user_args().has("--psp")


## Enciende o apaga el filtro, lo recuerda y lo dice un momento en pantalla
func poner(si: bool) -> void:
	visible = si
	var d := {}
	if FileAccess.file_exists(AJUSTES):
		var p = JSON.parse_string(FileAccess.get_file_as_string(AJUSTES))
		if p is Dictionary:
			d = p
	d["filtro_psp"] = si
	var f := FileAccess.open(AJUSTES, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(d))
	_rect.visible = true
	_aviso.text = "Filtro PSP: %s   (F9)" % ("SÍ" if si else "NO")
	_t_aviso = 1.8
	if not si:                                   # apagado: el aviso se ve igual (la capa se queda visible
		visible = true                            # solo para el texto, sin el filtro)
		_rect.visible = false


func _process(delta: float) -> void:
	if _t_aviso > 0.0:
		_t_aviso -= delta
		_aviso.modulate.a = clampf(_t_aviso / 0.4, 0.0, 1.0)
		if _t_aviso <= 0.0 and not _rect.visible:
			visible = false
			_rect.visible = true


func _input(e: InputEvent) -> void:
	var k := e as InputEventKey
	if k and k.pressed and not k.echo and k.keycode == KEY_F9:
		poner(not (visible and _rect.visible))
		get_viewport().set_input_as_handled()
