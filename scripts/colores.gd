extends Node
## COLOR PROPIO de una criatura (el selector del bestiario, estilo "resonante"): gira el tono de sus texturas.
## No hacen falta mascaras: en la GPU se pasa cada pixel a HSV y se gira su tono para que el color PRINCIPAL de
## la criatura (el tono dominante de su piel) quede en el tono elegido. Los pixeles casi grises (blancos, negros,
## dientes, brillos) no se tocan, asi que conserva sus sombras, degradados y detalles pintados.
## Ajuste (lo que se guarda en progreso.json, "colores" -> id de la linea): {"tono": 0..1, "sat": x, "luz": x};
## vacio = el color original.

const SHADER := """
shader_type canvas_item;
render_mode unshaded;
uniform float giro = 0.0;
uniform float sat = 1.0;
uniform float luz = 1.0;
uniform bool activo = true;

vec3 rgb2hsv(vec3 c) {
	vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
	vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
	vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
	float d = q.x - min(q.w, q.y);
	return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + 1e-10)), d / (q.x + 1e-10), q.x);
}

vec3 hsv2rgb(vec3 c) {
	vec3 p = abs(fract(c.xxx + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
	return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y);
}

vec4 girar(vec4 c) {
	vec3 h = rgb2hsv(c.rgb);
	float w = smoothstep(0.10, 0.28, h.y) * smoothstep(0.04, 0.14, h.z);   // solo lo que tiene color
	vec3 n = hsv2rgb(vec3(fract(h.x + giro), clamp(h.y * sat, 0.0, 1.0), clamp(h.z * luz, 0.0, 1.0)));
	return vec4(mix(c.rgb, n, w), c.a);
}

void fragment() {
	vec4 c = texture(TEXTURE, UV) * COLOR;
	if (!activo) { COLOR = c; } else { COLOR = girar(c); }
}
"""

## Colores rapidos del selector (tono 0..1); "Original" es el ajuste vacio
const MUESTRAS := [
	["Rojo", 0.0], ["Naranja", 0.07], ["Oro", 0.13], ["Lima", 0.24], ["Verde", 0.36], ["Turquesa", 0.48],
	["Azul", 0.6], ["Violeta", 0.74], ["Rosa", 0.88],
]

static var _shader: Shader
static var _dominantes: Dictionary = {}       # textura -> su tono dominante (0..1), o -1 si es casi gris

var _orig: Array = []          # [material, {param: valor original}]
var _dominante := -1.0         # tono principal de esta criatura (su textura de piel)
var _vp: SubViewport
var _rect: TextureRect
var _ocupado := false
var _pendiente = null          # ultimo ajuste pedido mientras se recoloreaba
var _cache: Dictionary = {}    # [textura, giro, sat, luz] -> textura recoloreada


static func shader() -> Shader:
	if _shader == null:
		_shader = Shader.new()
		_shader.code = SHADER
	return _shader


## Material para un TextureRect (los retratos de las fichas): el mismo giro, pero al dibujar
static func material_retrato(img: Image, ajuste: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = shader()
	var giro := 0.0
	if not _dominantes.has(img):
		_dominantes[img] = dominante_img(img)
	var dom: float = _dominantes[img]
	if not ajuste.is_empty() and dom >= 0.0:
		giro = float(ajuste.get("tono", dom)) - dom
	m.set_shader_parameter("giro", giro)
	m.set_shader_parameter("sat", float(ajuste.get("sat", 1.0)))
	m.set_shader_parameter("luz", float(ajuste.get("luz", 1.0)))
	m.set_shader_parameter("activo", not ajuste.is_empty())
	return m


## Tono dominante de una imagen: media circular del tono de sus pixeles con color, pesada por saturacion y brillo
static func dominante_img(src: Image) -> float:
	if src == null or src.is_empty():
		return -1.0
	var img := src.duplicate() as Image
	if img.is_compressed():
		img.decompress()
	img.convert(Image.FORMAT_RGBA8)
	img.resize(48, 48, Image.INTERPOLATE_BILINEAR)
	var sx := 0.0
	var sy := 0.0
	var peso := 0.0
	for y in img.get_height():
		for x in img.get_width():
			var c := img.get_pixel(x, y)
			if c.a < 0.5 or c.s < 0.25 or c.v < 0.15:
				continue
			var w := c.s * c.v
			sx += cos(c.h * TAU) * w
			sy += sin(c.h * TAU) * w
			peso += w
	if peso < 1.0:
		return -1.0
	return fposmod(atan2(sy, sx) / TAU, 1.0)


static func dominante_tex(t: Texture2D) -> float:
	if t == null:
		return -1.0
	if not _dominantes.has(t):
		_dominantes[t] = dominante_img(t.get_image())
	return _dominantes[t]


## Recuerda las texturas y colores originales de la criatura (despues de que rayos.gd ponga sus materiales)
func preparar(model: Node, rayos) -> void:
	_orig.clear()
	var ojos: Array = rayos.ojos if rayos else []
	for mi in model.find_children("*", "MeshInstance3D", true, false):
		var m := mi as MeshInstance3D
		if m.mesh == null:
			continue
		for s in m.mesh.get_surface_count():
			var mat := m.get_active_material(s)
			if mat == null or mat in ojos or _orig.any(func(e): return e[0] == mat):
				continue
			var o := {}
			if mat is ShaderMaterial:
				for p in ["tex", "emi_tex", "emi_col"]:
					var v = mat.get_shader_parameter(p)
					if v != null:
						o[p] = v
			elif mat is BaseMaterial3D:
				o["albedo_texture"] = mat.albedo_texture
				if mat.emission_enabled:
					o["emission_texture"] = mat.emission_texture
					o["emission"] = mat.emission
			if o.is_empty():
				continue
			_orig.append([mat, o])
			if _dominante < 0.0:
				_dominante = dominante_tex(o.get("tex", o.get("albedo_texture")))


## Pone el color elegido (o el original con un ajuste vacio). Se puede llamar seguido (arrastrando el
## deslizador): si aun esta recoloreando, se queda con el ultimo ajuste y lo aplica al acabar.
func aplicar(ajuste: Dictionary) -> void:
	if _ocupado:
		_pendiente = ajuste
		return
	_ocupado = true
	await _aplicar(ajuste)
	while _pendiente != null and is_inside_tree():
		var a: Dictionary = _pendiente
		_pendiente = null
		await _aplicar(a)
	_ocupado = false


func _aplicar(ajuste: Dictionary) -> void:
	var original := ajuste.is_empty() or _dominante < 0.0
	var giro := 0.0 if original else float(ajuste.get("tono", _dominante)) - _dominante
	var sat := 1.0 if original else float(ajuste.get("sat", 1.0))
	var luz := 1.0 if original else float(ajuste.get("luz", 1.0))
	for e in _orig:
		var mat: Material = e[0]
		var o: Dictionary = e[1]
		if not is_instance_valid(mat):
			continue
		for p in o:
			var v = o[p]
			if v is Texture2D:
				v = v if original else await _recolor(v, giro, sat, luz)
				if not is_inside_tree():
					return
			elif v is Color:
				v = v if original else _girar_color(v, giro, sat)
			elif v is Vector3:
				var c := _girar_color(Color(v.x, v.y, v.z), giro, sat) if not original else Color(v.x, v.y, v.z)
				v = Vector3(c.r, c.g, c.b)
			if mat is ShaderMaterial:
				mat.set_shader_parameter(p, v)
			else:
				mat.set(p, v)


static func _girar_color(c: Color, giro: float, sat: float) -> Color:
	if c.s < 0.1:
		return c
	return Color.from_hsv(fposmod(c.h + giro, 1.0), clampf(c.s * sat, 0.0, 1.0), c.v, c.a)


## La textura con el tono girado: se dibuja una vez en un SubViewport con el shader y se lee de vuelta
func _recolor(t: Texture2D, giro: float, sat: float, luz: float) -> Texture2D:
	var clave := [t, snappedf(giro, 0.001), snappedf(sat, 0.001), snappedf(luz, 0.001)]
	if _cache.has(clave):
		return _cache[clave]
	if _vp == null:
		_vp = SubViewport.new()
		_vp.transparent_bg = true
		_vp.disable_3d = true
		_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		add_child(_vp)
		_rect = TextureRect.new()
		_rect.material = ShaderMaterial.new()
		_rect.material.shader = shader()
		_rect.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		_vp.add_child(_rect)
	var tam := Vector2i(t.get_width(), t.get_height())
	_vp.size = tam
	_rect.size = Vector2(tam)
	_rect.texture = t
	var sm := _rect.material as ShaderMaterial
	sm.set_shader_parameter("giro", giro)
	sm.set_shader_parameter("sat", sat)
	sm.set_shader_parameter("luz", luz)
	_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	await RenderingServer.frame_post_draw
	if not is_inside_tree():
		return t
	var img := _vp.get_texture().get_image()
	if img == null or img.is_empty():
		return t                           # sin GPU (headless): se queda como estaba
	img.generate_mipmaps()
	var nueva := ImageTexture.create_from_image(img)
	if _cache.size() > 24:
		_cache.clear()
	_cache[clave] = nueva
	return nueva
