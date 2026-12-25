extends Control
## MENU DE INICIO (fondo blanco con panal de hexagonos a los lados, logo oficial quieto con destello, musica Jungle Battle): "Iniciar juego" (partida nueva: video de la doctora -> caza del primer Lightdrog ->
## bestiario), "Continuar" (si ya tienes un Lightdrog capturado) y el Laboratorio de criaturas.

const Ic := preload("res://scripts/ic.gd")      # iconos propios (sin emojis)
const PROGRESO := "user://progreso.json"

var fundido: ColorRect
var _confirmar := false
var _btn_nueva: Button
var _ocupado := false


func _ready() -> void:
	_filtro = FiltroPsp.instalar(self)                    # filtro PSP: se queda en la raiz para todo el juego
	if Engine.has_meta("musica_combate"):
		Engine.remove_meta("musica_combate")      # el tema de un lugar del mapa no se cuela en otros duelos
	set_anchors_preset(Control.PRESET_FULL_RECT)
	theme = _tema()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	add_child(load("res://scripts/musica_menu.gd").crear("calma.ogg", -9.0))      # al entrar: Luz de tarde, lo-fi tranquilo (Jungle Battle se queda para los combates)
	# fondo blanco con hexagonos grises finos a los lados (shader: derivan despacio y les pasan ondas de luz)
	var fondo := ColorRect.new()
	fondo.set_anchors_preset(Control.PRESET_FULL_RECT)
	fondo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mh := ShaderMaterial.new()
	mh.shader = Shader.new()
	mh.shader.code = HEXAGONOS
	fondo.material = mh
	add_child(fondo)

	# el logo, quieto: solo le cruza un destello de vez en cuando
	var logo := TextureRect.new()
	if ResourceLoader.exists("res://intro/logo.png"):
		logo.texture = load("res://intro/logo.png")
	logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	logo.anchor_left = 0.2; logo.anchor_right = 0.8; logo.anchor_top = 0.04; logo.anchor_bottom = 0.3
	logo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var ml := ShaderMaterial.new()
	ml.shader = Shader.new()
	ml.shader.code = DESTELLO
	logo.material = ml
	add_child(logo)

	var sub := Label.new()
	sub.text = "INVIZIMALS FANMADE"
	sub.add_theme_font_size_override("font_size", 52)
	sub.add_theme_font_override("font", _fuente(700))
	sub.add_theme_color_override("font_color", Color(0.35, 0.37, 0.45, 0.85))
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.anchor_left = 0.0; sub.anchor_right = 1.0; sub.anchor_top = 0.3; sub.anchor_bottom = 0.3
	sub.offset_top = 4
	add_child(sub)

	var caja := VBoxContainer.new()
	caja.anchor_left = 0.5; caja.anchor_right = 0.5; caja.anchor_top = 0.39; caja.anchor_bottom = 0.98
	caja.offset_left = -300; caja.offset_right = 300
	caja.add_theme_constant_override("separation", 9)
	add_child(caja)

	var d := _progreso()
	var tiene := not d.is_empty() and bool(d.get("capturado", d.has("fase") or d.has("evolucionado")))
	if tiene:
		caja.add_child(_boton("Continuar", _continuar, true))
	_btn_nueva = _boton("Iniciar juego" if not tiene else "Nueva partida", _nueva.bind(tiene), not tiene)
	caja.add_child(_btn_nueva)
	caja.add_child(_boton("Canciones", func(): _ir("res://canciones.tscn"), false))
	var psp := _boton("", func(): pass, false)                # filtro PSP (luminimals y videos), tambien con F9
	psp.pressed.connect(func():
		_filtro.poner(not FiltroPsp.encendido(self))
		_texto_psp.call_deferred(psp))
	caja.add_child(psp)
	_texto_psp.call_deferred(psp)
	caja.add_child(_boton("Salir", func(): get_tree().quit(), false))

	fundido = ColorRect.new()
	fundido.set_anchors_preset(Control.PRESET_FULL_RECT)
	fundido.color = Color(1, 1, 1, 1)                  # se entra desde blanco
	fundido.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fundido)
	create_tween().tween_property(fundido, "color:a", 0.0, 0.9)
	if OS.get_cmdline_user_args().has("--foto"):             # pruebas: captura del menu
		for t in [1.5, 3.5]:
			get_tree().create_timer(t).timeout.connect(func():
				get_viewport().get_texture().get_image().save_png(ProjectSettings.globalize_path("res://capturas/menu_%d.png" % int(t))))
	for a in OS.get_cmdline_user_args():                     # pruebas: --ir=res://x.tscn (pasando por el menu: con filtro PSP)
		if a.begins_with("--ir="):
			get_tree().change_scene_to_file.call_deferred(a.get_slice("=", 1))
	if OS.get_cmdline_user_args().has("--nueva"):           # pruebas: empieza partida directamente
		_nueva(false)


const FiltroPsp := preload("res://scripts/filtro_psp.gd")
var _filtro: Node


func _texto_psp(b: Button) -> void:
	b.text = "PSP  %s" % (Ic.OK if FiltroPsp.encendido(self) else Ic.NO)
	b.tooltip_text = "Filtro de pantalla de PSP (F9)"


const MORADO := Color("#7a3cf0")
const NARANJA := Color("#ff8a1a")
const TINTA := Color("#2a2540")


## Fuente del juego: Exo 2 cursiva (OFL, fuentes/), con el grosor que se pida (variable: 100-900)
func _fuente(peso: int) -> Font:
	var fv := FontVariation.new()
	if ResourceLoader.exists("res://fuentes/Exo2-Italic.ttf"):
		fv.base_font = load("res://fuentes/Exo2-Italic.ttf")
		var ts := TextServerManager.get_primary_interface()
		fv.variation_opentype = {ts.name_to_tag("wght"): peso}
	return fv


func _tema() -> Theme:
	var th := Theme.new()
	th.default_font = _fuente(800)
	return th


## Botones inclinados como las letras del logo. El principal en morado con brillo; al pasar el raton se
## encienden en naranja y se desplazan un poco hacia la derecha.
func _boton(texto: String, cb: Callable, principal: bool) -> Button:
	var b := Button.new()
	b.text = texto.to_upper()
	b.custom_minimum_size = Vector2(600, 72)
	b.alignment = HORIZONTAL_ALIGNMENT_CENTER
	b.add_theme_font_override("font", _fuente(900))
	b.add_theme_font_size_override("font_size", 52)
	b.add_theme_color_override("font_color", Color.WHITE if principal else TINTA)
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_pressed_color", Color.WHITE)
	b.add_theme_color_override("font_focus_color", Color.WHITE if principal else TINTA)
	b.add_theme_color_override("font_outline_color", Color(0.12, 0.05, 0.25, 0.55))
	b.add_theme_constant_override("outline_size", 6 if principal else 0)
	for est in ["normal", "hover", "pressed", "focus"]:
		var sb := StyleBoxFlat.new()
		var encima: bool = est in ["hover", "pressed"]
		sb.skew = Vector2(0.28, 0.0)                     # paralelogramo, como la cursiva del logo
		if encima:
			sb.bg_color = NARANJA
			sb.border_color = Color("#ffd04a")
			sb.shadow_color = Color(1.0, 0.55, 0.1, 0.45)
			sb.shadow_size = 16
		elif principal:
			sb.bg_color = MORADO
			sb.border_color = Color("#c79bff")
			sb.shadow_color = Color(0.48, 0.24, 0.94, 0.4)
			sb.shadow_size = 14
		else:
			sb.bg_color = Color(1, 1, 1, 0.95)
			sb.border_color = Color(0.72, 0.7, 0.8)
			sb.shadow_color = Color(0.2, 0.15, 0.35, 0.16)
			sb.shadow_size = 8
		sb.border_width_left = 3; sb.border_width_right = 3; sb.border_width_top = 3; sb.border_width_bottom = 5
		sb.set_corner_radius_all(6)
		sb.shadow_offset = Vector2(0, 3)
		b.add_theme_stylebox_override(est, sb)
	b.mouse_entered.connect(func():
		b.pivot_offset = b.size * 0.5
		var tw := create_tween().set_parallel()
		tw.tween_property(b, "scale", Vector2(1.05, 1.05), 0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		tw.tween_property(b, "position:x", 12.0, 0.12))
	b.mouse_exited.connect(func():
		var tw := create_tween().set_parallel()
		tw.tween_property(b, "scale", Vector2.ONE, 0.12)
		tw.tween_property(b, "position:x", 0.0, 0.12))
	b.pressed.connect(cb)
	return b


## Fondo: blanco con un panal de hexagonos grises finos que solo se ve a los lados. El panal deriva hacia
## arriba muy despacio y le cruzan ondas de luz que encienden algunas celdas en los colores del logo.
const HEXAGONOS := """
shader_type canvas_item;
uniform float tam = 44.0;
const vec2 R = vec2(1.0, 1.7320508);

float hexdist(vec2 p) {
	p = abs(p);
	return max(dot(p, normalize(R)), p.x);
}

void fragment() {
	vec2 p = FRAGCOORD.xy / tam + vec2(0.0, -TIME * 0.12);
	vec2 h = R * 0.5;
	vec2 a = mod(p, R) - h;
	vec2 b = mod(p - h, R) - h;
	vec2 gv = dot(a, a) < dot(b, b) ? a : b;
	vec2 id = round((p - gv) / h);                     // celda exacta (sin ruido de coma flotante)
	float cx = UV.x - gv.x * tam * SCREEN_PIXEL_SIZE.x;  // x del centro de la celda: se enciende entera
	float d = hexdist(gv);
	float borde = smoothstep(0.455, 0.49, d);
	float lado = abs(UV.x - 0.5) * 2.0;
	float mascara = smoothstep(0.38, 0.92, lado);
	float rnd = fract(sin(dot(id, vec2(12.9898, 78.233))) * 43758.5453);
	float onda = sin(TIME * 1.3 - id.y * 0.2 - abs(cx - 0.5) * 9.0 + rnd * 2.5);
	float luz = smoothstep(0.86, 1.0, onda) * step(0.45, rnd);
	vec3 acento = mix(vec3(0.48, 0.24, 0.94), vec3(1.0, 0.54, 0.1), UV.y);
	vec3 col = vec3(0.975, 0.976, 0.985);
	col = mix(col, acento, luz * 0.18 * mascara);
	vec3 linea = mix(vec3(0.6, 0.62, 0.68), acento, luz);
	col = mix(col, linea, borde * mascara * (0.55 + 0.45 * luz));
	COLOR = vec4(col, 1.0);
}
"""

## Logo: un destello diagonal lo cruza cada pocos segundos
const DESTELLO := """
shader_type canvas_item;
void fragment() {
	vec4 c = texture(TEXTURE, UV);
	float x = UV.x + UV.y * 0.3;
	float t = mod(TIME * 0.45, 2.2) - 0.35;
	float banda = smoothstep(0.07, 0.0, abs(x - t));
	COLOR = vec4(min(c.rgb + banda * 0.6, vec3(1.0)), c.a);
}
"""


func _progreso() -> Dictionary:
	if FileAccess.file_exists(PROGRESO):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PROGRESO))
		if d is Dictionary:
			return d
	return {}


func _continuar() -> void:
	_ir("res://mapa.tscn")


func _nueva(habia: bool) -> void:
	if habia and not _confirmar:
		_confirmar = true
		_btn_nueva.text = ("¿SEGURO?  " + Ic.PAPELERA)                  # se borra todo: pulsa otra vez para confirmar
		_btn_nueva.tooltip_text = "Se borra todo tu progreso. Pulsa otra vez para confirmar."
		return
	var f := FileAccess.open(PROGRESO, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify({"chispas": 0, "fase": 1, "evolucionado": false, "capturado": false}))
	Engine.set_meta("tras_intro", "res://mapa.tscn")          # la historia empieza en el mapa del mundo
	_ir("res://intro.tscn")


func _ir(escena: String) -> void:
	if _ocupado:
		return
	_ocupado = true
	fundido.color = Color(0, 0, 0, 0)                  # se sale a negro
	var tw := create_tween()
	tw.tween_property(fundido, "color:a", 1.0, 0.6)
	tw.tween_callback(func(): get_tree().change_scene_to_file(escena))
