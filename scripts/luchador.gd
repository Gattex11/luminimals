extends Node3D
## Un luchador del duelo: carga la criatura (.glb) con sus rayos y sus sonidos,
## y lleva su vida, energia, guardia y esquiva.

const Rayos := preload("res://scripts/rayos.gd")
const Ragdoll := preload("res://scripts/ragdoll.gd")
const Colores := preload("res://scripts/colores.gd")
const DatosCombate := preload("res://scripts/datos_combate.gd")

signal golpe(quien, ataque)            # el ataque llega al rival en este instante
signal empieza_ataque(quien, ataque)   # para que el rival pueda reaccionar (cubrirse / esquivar)

var nombre := "Lightdrog"
var vida_max := 100.0
var vida := 100.0
var energia_max := 100.0
var energia := 100.0                   # se empieza el combate con la energia al maximo
const REGEN_BASE := 3.5                 # energia por segundo: LENTA, la energia es un recurso que hay que vigilar
const COSTE_ESQUIVA := 6.0              # la esquiva perfecta cuesta POCO (no debe atrapar en un bucle de esquivar sin atacar), pero sin energia no se puede
const GUARDIA_DRENA := 4.0              # energia por segundo mientras se mantiene el escudo
const COSTE_ESCUDO := 8.0               # energia al SUBIR el escudo: con los 2 s minimos, cubrirse cuesta >= 16 (mas que una esquiva perfecta, 6)
const ESCUDO_MIN := 2.0                 # s: una vez arriba, el escudo no baja antes (cubrirse es un compromiso)
const ESCUDO_ARRANQUE := 0.3            # s desde que se pone en pose hasta que el escudo protege de verdad
const ESCUDO_TAM := Vector2(1.9, 1.5)   # m: la pared de hexagonos mide lo mismo para todos (Pup o Max)
var _guardia_desde := 0.0
var guardia_aleteando := false          # cubriendose sigue con su animacion de vuelo (el Skylance)
var _meciendo := false
var regen := REGEN_BASE
var fuerza := 1.0                       # multiplica el dano de sus ataques (crece con la forma: DatosCombate.FORMAS)


## Vida, fuerza y energia de su forma (1 Pup, 2 Colt, 3 Max)
func poner_forma(st: Dictionary) -> void:
	vida_max = float(st.vida)
	fuerza = float(st.fuerza)
	energia_max = float(st.energia)
	regen = float(st.regen) * DatosCombate.REGEN_MULT   # x1,5 para todos (datos_combate.gd)
var gain_db := -7.0                    # volumen de sus sonidos (por debajo de la musica)

var cuerpo: Node3D                     # lleva el modelo (se mueve al esquivar / caer)
var baile: Node3D                      # encima del cuerpo: saltos, giros y estirones de los ataques (combate.gd)
var model: Node3D
var ap: AnimationPlayer
var skel: Skeleton3D
var rayos
var escudo: MeshInstance3D
var _escudo_centro := Vector3.ZERO      # centro del morro de la criatura (espacio del cuerpo), donde va el escudo
var ragdoll
var colores                            # su color propio (colores.gd), si se le ha puesto
var escala := 1.0                      # tamano de la criatura en el juego ("_escala" en su .rayos.json)

var ocupado := false                   # atacando o encajando un golpe
var muerto := false
var ganador := false
var guardia := false
var esquiva_t := 0.0                   # > 0: invulnerable (esquivando)
var _esquivando := false
var ataque := {}
var _golpe_dado := false
var cooldown: Dictionary = {}          # anim -> segundos restantes
var _aturdido_hasta := 0.0             # tiempo de juego (s) hasta el que dura el aturdimiento
var _reloj := 0.0

var _sfx_dir := ""
var _sfx_dir2 := ""             # donde buscar lo que no este en la suya
var _sfx_events: Dictionary = {}
var _sfx_cache: Dictionary = {}
var _players: Array[AudioStreamPlayer] = []
var _pn := 0
var _last_anim := ""
var _last_pos := 0.0
var _golpes_cache: Dictionary = {}


func cargar(path: String) -> bool:
	baile = Node3D.new()
	add_child(baile)
	cuerpo = Node3D.new()
	baile.add_child(cuerpo)
	var doc := GLTFDocument.new()
	var st := GLTFState.new()
	if doc.append_from_file(path, st) != OK:
		return false
	# (sin quitar las pistas quietas: si le daban en pleno salto, el "impact" no traia la altura y se quedaba flotando)
	model = doc.generate_scene(st, 30, false, false)
	cuerpo.add_child(model)
	_mate(model, _con_pbr(path.get_basename() + ".rayos.json"))
	var sks := model.find_children("*", "Skeleton3D", true, false)
	skel = sks[0] if sks.size() > 0 else null
	var aps := model.find_children("*", "AnimationPlayer", true, false)
	ap = aps[0] if aps.size() > 0 else null
	if ap:
		for n in ap.get_animation_list():
			var a := ap.get_animation(n)
			a.loop_mode = Animation.LOOP_LINEAR if String(n) in ["idle", "walk"] else Animation.LOOP_NONE
		ap.animation_finished.connect(_on_fin)
	rayos = Rayos.new()
	add_child(rayos)
	rayos.setup(path.get_basename() + ".rayos.json", model, skel)
	escala = float(rayos.data.get("_escala", 1.0))
	cuerpo.scale = Vector3.ONE * escala
	_cargar_sfx(path)
	for i in 14:                              # voz, alas, agua, cadena... a la vez
		var p := AudioStreamPlayer.new()
		add_child(p)
		_players.append(p)
	_crear_escudo()
	load("res://scripts/filtro_psp.gd").pixelar(model)   # el luminimal se ve como en la PSP (el resto, normal)
	reproducir("idle")
	return true


## "_pbr" en su .rayos.json: conserva el metal, la rugosidad y los reflejos que trae pintados (Phantire). El numero es lo claro
## que sale su color (0 o sin el: mate, como los demas)
func _con_pbr(ruta: String) -> float:
	var d = JSON.parse_string(FileAccess.get_file_as_string(ruta)) if FileAccess.file_exists(ruta) else null
	return float(d.get("_pbr", 0.0)) if d is Dictionary else 0.0


## Sin especular ni Fresnel (igual que en el visor), y con mipmaps
func _mate(root: Node, pbr := 0.0) -> void:
	for mi in root.find_children("*", "MeshInstance3D", true, false):
		var m: Mesh = (mi as MeshInstance3D).mesh
		if m == null:
			continue
		for s in m.get_surface_count():
			var mat := m.surface_get_material(s) as BaseMaterial3D
			if mat == null:
				continue
			# mipmaps: el glb se carga en tiempo de ejecucion y su textura llega sin ellos; con los atlas muy
			# troceados (como el del Isopod Oscuro) eso hace que la textura "granule" en cuanto se ve un poco lejos
			var tex := mat.albedo_texture
			if tex != null:
				var img := tex.get_image()
				if img != null and not img.has_mipmaps():
					if img.is_compressed():
						img.decompress()
					img.generate_mipmaps()
					mat.albedo_texture = ImageTexture.create_from_image(img)
			mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
			if pbr > 0.0:                                         # reflejos si, pero sin que las luces fuertes le blanqueen el color
				mat.metallic_specular = 0.22
				mat.albedo_color = Color(pbr, pbr * 0.92, pbr * 0.92)
				continue
			mat.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
			mat.metallic = 0.0
			mat.roughness = 1.0
			mat.rim_enabled = false


## Su COLOR PROPIO (el elegido en el bestiario; vacio = el original). Despues de cargar().
func colorear(ajuste: Dictionary) -> void:
	if model == null:
		return
	if colores == null:
		if ajuste.is_empty():
			return                            # nunca se ha cambiado: nada que hacer
		colores = Colores.new()
		add_child(colores)
		colores.preparar(model, rayos)
	colores.aplicar(ajuste)


## ESCUDO: una PARED de hexagonos de energia delante del morro (no una burbuja entera), ligeramente curvada.
## Mide lo mismo para todos (ESCUDO_TAM, en metros); de la malla solo se saca donde va (delante del morro)
func _crear_escudo() -> void:
	var mn := Vector3(INF, INF, INF)
	var mx := -mn
	for m in model.find_children("*", "MeshInstance3D", true, false):
		var xf := Transform3D()
		var n: Node = m
		while n != null and n != cuerpo:
			xf = (n as Node3D).transform * xf if n is Node3D else xf
			n = n.get_parent()
		var b: AABB = xf * (m as MeshInstance3D).get_aabb()
		mn = mn.min(b.position)
		mx = mx.max(b.end)
	if mx.x < mn.x:
		mn = Vector3(-0.4, 0, -0.6)
		mx = Vector3(0.4, 0.8, 0.6)
	_escudo_centro = Vector3((mn.x + mx.x) * 0.5, mn.y + (mx.y - mn.y) * 0.55, mx.z)
	escudo = MeshInstance3D.new()
	var q := QuadMesh.new()
	q.subdivide_width = 16
	q.subdivide_depth = 8
	escudo.mesh = q
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
uniform float t = 0.0;        // intensidad general
uniform float golpe = 0.0;    // destello al bloquear
uniform vec2 celdas = vec2(9.0, 7.0);
uniform float curva = 0.0;    // los lados se doblan hacia atras
float hexd(vec2 p) {
	p = abs(p);
	return max(dot(p, normalize(vec2(1.0, 1.7320508))), p.x);
}
void vertex() {
	VERTEX.z -= curva * VERTEX.x * VERTEX.x;
}
void fragment() {
	vec2 c = UV * 2.0 - 1.0;
	float forma = 1.0 - smoothstep(0.62, 1.0, length(c * vec2(1.0, 1.15)));   // pared ovalada que se desvanece al borde
	vec2 uv = UV * celdas * vec2(1.0, 1.7320508);
	vec2 r = vec2(1.0, 1.7320508);
	vec2 a = mod(uv, r) - r * 0.5;
	vec2 b = mod(uv - r * 0.5, r) - r * 0.5;
	vec2 g = dot(a, a) < dot(b, b) ? a : b;
	float borde = smoothstep(0.38, 0.46, hexd(g));
	float barrido = 0.5 + 0.5 * sin(UV.y * 14.0 - TIME * 6.0);
	float chispa = step(0.975, fract(sin(dot(floor(uv * 1.0), vec2(12.9898, 78.233)) + floor(TIME * 12.0)) * 43758.5453));
	vec3 col = vec3(0.25, 0.65, 1.0);
	float k = 0.12 + borde * (0.45 + 0.45 * barrido) + chispa * 0.9;
	ALBEDO = (col * k + vec3(0.7, 0.9, 1.0) * golpe * (0.5 + borde)) * t * forma;
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = sh
	mat.set_shader_parameter("celdas", Vector2(ESCUDO_TAM.x / ESCUDO_TAM.y * 5.0, 5.0))   # hexagonos del mismo tamano en todos
	escudo.material_override = mat
	_medir_escudo()
	escudo.visible = false
	cuerpo.add_child(escudo)


# ------------------------------------------------------------ animaciones ----
func reproducir(n: String, vel := 1.0, mezcla := 0.12) -> void:
	if ap == null or not ap.has_animation(n):
		return
	ap.play(n, mezcla)
	ap.seek(0.0, true)
	ap.speed_scale = vel
	_last_anim = n
	_last_pos = -0.001


func _on_fin(n: StringName) -> void:
	if muerto and String(n) == "defeat":
		_ragdoll_on()                        # acabo de caer: el cuerpo pasa a ser un peso muerto
		return
	if ganador and String(n) == "victory":
		reproducir("idle", 1.0, 0.4)          # tras celebrar se queda tranquilo en idle
		return
	if muerto or ganador:
		return
	if String(n) == "dodge":
		_esquivando = false
	if aturdido():
		return                              # sigue aturdido: lo suelta _process al acabar el tiempo
	if ocupado and String(n) != "idle":
		ocupado = false
		ataque = {}
		reproducir("idle")


func duracion(n: String) -> float:
	return ap.get_animation(n).length if ap and ap.has_animation(n) else 1.0


## Instante en que el ataque conecta: el chasquido del mordisco o la primera descarga de rayos
func tiempo_golpe(n: String) -> float:
	if _golpes_cache.has(n):
		return _golpes_cache[n]
	var t := -1.0
	if rayos and rayos.data.get("_golpes", {}).has(n):     # instante fijado en su .rayos.json (criaturas sin rayos)
		t = float(rayos.data["_golpes"][n])
	for ev in ([] if t >= 0.0 else _sfx_events.get(n, [])):
		if String(ev[1]).begins_with("mordisco"):
			t = float(ev[0])
			break
	var d: Dictionary = rayos.data.get(n, {}) if rayos else {}
	if t < 0.0:
		var cands: Array = []
		for k in ["anillo", "estallido", "maza"]:
			for x in d.get(k, []):
				cands.append(float(x))
		for k in ["disparo", "tormenta"]:
			for w in d.get(k, []):
				cands.append(float(w[0]) + 0.15)
		if not cands.is_empty():
			cands.sort()
			t = cands[0]
	if t < 0.0:
		t = duracion(n) * 0.5
	_golpes_cache[n] = t
	return t


# --------------------------------------------------------------- acciones ----
func puede_atacar(atk: Dictionary) -> bool:
	return not (ocupado or muerto or ganador or _esquivando) and energia >= DatosCombate.coste(atk) \
		and cooldown.get(atk.anim, 0.0) <= 0.0


## Velocidad de la animacion de un ataque HASTA QUE CONECTA: la justa para golpear a los segundos de su tipo
## (datos_combate.gd TIPOS), igual para todas las criaturas. Tras el golpe se recupera a "vel_tras".
func velocidad(atk: Dictionary) -> float:
	return clampf(tiempo_golpe(atk.anim) / DatosCombate.golpe_en(atk), 0.4, 2.5)


func atacar(atk: Dictionary) -> bool:
	if not puede_atacar(atk):
		return false
	energia -= DatosCombate.coste(atk)
	cooldown[atk.anim] = atk.cd
	ocupado = true
	guardia = false
	ataque = atk
	_golpe_dado = false
	reproducir(atk.anim, velocidad(atk))
	empieza_ataque.emit(self, atk)
	return true


## Tamano fijo en metros: el escudo cuelga del cuerpo (que va escalado), asi que se deshace su escala
func _medir_escudo() -> void:
	var k := 1.0 / maxf(cuerpo.scale.x, 0.01)
	(escudo.mesh as QuadMesh).size = ESCUDO_TAM * k
	var y := maxf(_escudo_centro.y, ESCUDO_TAM.y * 0.5 * k)    # que no se meta en el suelo en los pequenos
	escudo.position = Vector3(_escudo_centro.x, y, _escudo_centro.z + 0.28 * k)
	(escudo.material_override as ShaderMaterial).set_shader_parameter("curva", 1.6 / (ESCUDO_TAM.x * k))   # misma curva


## El escudo protege de verdad (no solo la pose): pasado ESCUDO_ARRANQUE desde que se subio
func escudo_activo() -> bool:
	return guardia and _reloj - _guardia_desde >= ESCUDO_ARRANQUE


func poner_guardia(on: bool) -> void:
	var antes := guardia
	if antes and not on and _reloj - _guardia_desde < ESCUDO_MIN:
		on = true                               # aun no han pasado los 2 s minimos: sigue arriba
	guardia = on and not ocupado and not muerto and not ganador and not _esquivando 		and (energia > COSTE_ESCUDO or (antes and energia > 0.0))
	if guardia and not antes:
		energia -= COSTE_ESCUDO
		_guardia_desde = _reloj
		# se planta en pose (o sigue aleteando si vuela): el escudo aun tarda ESCUDO_ARRANQUE en salir
		reproducir("idle" if guardia_aleteando else "shield", 1.25 if guardia_aleteando else 1.0, 0.1)
		_medir_escudo()                         # en la arena la escala del cuerpo cambia despues de cargar
		escudo.scale = Vector3.ONE * 0.3
		var tw := create_tween()
		tw.tween_interval(ESCUDO_ARRANQUE)
		tw.tween_callback(func():
			if guardia:
				_sfx("chispazo_suave", -8.0))
		tw.tween_property(escudo, "scale", Vector3.ONE, 0.16).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	elif antes and not guardia and not ocupado and not muerto and not ganador and not _esquivando:
		reproducir("idle", 1.0, 0.18)


## Segundos que faltan para que este luchador conecte su ataque en curso (INF si no ataca)
func tiempo_hasta_golpe() -> float:
	if ataque.is_empty() or _golpe_dado or ap == null:
		return INF
	# en segundos reales (el ataque rapido va acelerado)
	return (tiempo_golpe(ataque.anim) - ap.current_animation_position) / maxf(ap.speed_scale, 0.01)


## ESQUIVA PERFECTA: corre hacia atras y vuelve. Cuesta energia: sin energia, no hay esquiva
func esquiva_perfecta() -> bool:
	if ocupado or muerto or ganador or _esquivando or energia < COSTE_ESQUIVA:
		return false
	guardia = false
	_esquivando = true
	ocupado = true
	esquiva_t = 0.6
	energia -= COSTE_ESQUIVA
	reproducir("dodge", 1.0, 0.05)
	print("[duelo] %s: ESQUIVA PERFECTA" % nombre)
	_sfx("pisada_1", -6.0)
	get_tree().create_timer(0.12).timeout.connect(func(): _sfx("pisada_2", -8.0))
	get_tree().create_timer(0.24).timeout.connect(func(): _sfx("pisada_3", -8.0))
	get_tree().create_timer(0.62).timeout.connect(func(): _sfx("pisada_4", -8.0))
	get_tree().create_timer(0.78).timeout.connect(func(): _sfx("pisada_1", -8.0))
	return true


func esquivar(lado: float) -> bool:
	if ocupado or muerto or ganador or _esquivando or energia < 15.0:
		return false
	energia -= 15.0
	guardia = false
	_esquivando = true
	esquiva_t = 0.4
	reproducir("walk", 2.2)
	_sfx("pisada_1", -4.0)
	var tw := create_tween()
	tw.tween_property(cuerpo, "position:x", lado * 0.75, 0.18).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.tween_interval(0.12)
	tw.tween_property(cuerpo, "position:x", 0.0, 0.3).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	tw.tween_callback(func():
		_esquivando = false
		_sfx("pisada_3", -6.0)
		if not muerto and not ganador:
			reproducir("idle"))
	return true


## Devuelve "esquiva", "bloqueo", "rotura" (guardia rota por falta de energia) o "golpe" y el dano aplicado
func recibir(dano: float) -> Array:
	if muerto:
		return ["golpe", 0.0]
	if esquiva_t > 0.0:
		print("[duelo] %s: golpe esquivado" % nombre)
		return ["esquiva", 0.0]
	var tipo := "golpe"
	# parar un golpe NO cuesta energia extra: el escudo ya se paga mientras lo mantienes (GUARDIA_DRENA).
	# Solo si te has quedado a cero justo al llegar el golpe, la GUARDIA SE ROMPE
	if escudo_activo() and energia <= 0.0:
		guardia = false
		energia = 0.0
		tipo = "rotura"
		print("[duelo] %s: GUARDIA ROTA (sin energia)" % nombre)
		_sfx("cortocircuito_1", -2.0)
	elif escudo_activo():                       # en pose pero sin escudo aun: el golpe entra entero
		dano *= 0.3
		tipo = "bloqueo"
		print("[duelo] %s: BLOQUEO con escudo" % nombre)
		_sfx("cortocircuito_%d" % (randi() % 4 + 1), -4.0)
		var mat := escudo.material_override as ShaderMaterial
		mat.set_shader_parameter("golpe", 1.0)
		create_tween().tween_method(func(v): mat.set_shader_parameter("golpe", v), 1.0, 0.0, 0.35)
	vida = max(0.0, vida - dano)
	if vida <= 0.0:
		morir()
	# (el aturdimiento lo decide combate.gd con aturdir(): dura lo que tarda el atacante en recuperarse)
	return [tipo, dano]


## Segundos (reales) que le quedan a la animacion en curso para acabar
func tiempo_hasta_libre() -> float:
	if ap == null or ap.assigned_animation == "":
		return 0.0
	var a := ap.get_animation(ap.assigned_animation)
	return maxf(0.0, (a.length - ap.current_animation_position) / maxf(ap.speed_scale, 0.01))


## Encaja un golpe: queda aturdido 'segundos' (interrumpe su ataque, baja el escudo).
## La animacion de impacto se estira para durar justo eso.
func aturdir(segundos: float) -> void:
	if muerto:
		return
	ocupado = true
	ataque = {}
	_golpe_dado = true
	guardia = false
	_esquivando = false
	_aturdido_hasta = _reloj + segundos
	var largo := duracion("impact")
	reproducir("impact", clampf(largo / maxf(segundos, 0.01), 0.35, 1.6), 0.05)


func aturdido() -> bool:
	return _reloj < _aturdido_hasta


## Al acabar de derrumbarse: el cuerpo entero pasa a ragdoll (cae por su peso y se asienta)
func _ragdoll_on() -> void:
	if skel == null:
		return
	if rayos and bool(rayos.data.get("_sin_ragdoll", false)):   # los de dos patas ya acaban tumbados en su animacion
		return
	if ragdoll == null:
		ragdoll = Ragdoll.new()
		add_child(ragdoll)
	ap.pause()
	ragdoll.empezar(skel, global_position.y, model)   # cuerpo entero (mide la malla para no hundirse)


func morir() -> void:
	muerto = true
	guardia = false
	ocupado = true
	if ap and ap.has_animation("defeat"):
		reproducir("defeat")          # se tambalea mareado y se derrumba (copiada del video)
		return
	reproducir("impact", 0.8)
	_sfx("quejido", 0.0)
	var tw := create_tween().set_parallel(true)
	tw.tween_property(cuerpo, "rotation:z", deg_to_rad(82.0), 0.9).set_delay(0.35).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)
	tw.tween_property(cuerpo, "position:y", 0.12, 0.9).set_delay(0.35)
	tw.tween_property(ap, "speed_scale", 0.0, 0.8).set_delay(0.6)


func celebrar() -> void:
	ganador = true
	guardia = false
	reproducir("victory")


func reiniciar() -> void:
	vida = vida_max
	energia = energia_max                 # cada combate empieza con la energia llena
	muerto = false
	ganador = false
	ocupado = false
	guardia = false
	_esquivando = false
	esquiva_t = 0.0
	ataque = {}
	_aturdido_hasta = 0.0
	if ragdoll:
		ragdoll.activo = false
	if skel:
		skel.reset_bone_poses()      # el ragdoll movio posiciones que el idle no anima: todo a reposo
	if ap:
		ap.speed_scale = 1.0
	cooldown.clear()
	cuerpo.position = Vector3.ZERO
	cuerpo.rotation = Vector3.ZERO
	baile.transform = Transform3D.IDENTITY
	cuerpo.scale = Vector3.ONE * escala
	reproducir("idle")


# ------------------------------------------------------------------ tick ----
func _process(delta: float) -> void:
	_reloj += delta
	if ocupado and ataque.is_empty() and not muerto and not ganador and not _esquivando 			and _aturdido_hasta > 0.0 and not aturdido():
		_aturdido_hasta = 0.0                   # se acabo el aturdimiento: vuelve a estar listo
		ocupado = false
		reproducir("idle", 1.0, 0.2)
	for k in cooldown.keys():
		cooldown[k] = max(0.0, cooldown[k] - delta)
	esquiva_t = max(0.0, esquiva_t - delta)
	if guardia:
		energia -= GUARDIA_DRENA * delta
		if energia <= 0.0:
			energia = 0.0
			guardia = false
	elif not muerto:
		energia = min(energia_max, energia + regen * delta)
	escudo.visible = escudo_activo()
	# cubriendose no se queda de piedra: respira, se mece y se echa un poco atras
	if guardia and not muerto:
		_meciendo = true
		cuerpo.position.y = (0.5 + 0.5 * sin(_reloj * 3.4)) * 0.035 * escala
		cuerpo.rotation.x = -0.07 + 0.035 * sin(_reloj * 2.3)
		cuerpo.rotation.z = 0.03 * sin(_reloj * 1.7)
	elif _meciendo:
		_meciendo = false
		if not muerto:
			cuerpo.position.y = 0.0
			cuerpo.rotation.x = 0.0
			cuerpo.rotation.z = 0.0
	if guardia:
		(escudo.material_override as ShaderMaterial).set_shader_parameter("t", 0.8 + 0.2 * sin(Time.get_ticks_msec() * 0.01))
	if ap == null or ap.assigned_animation == "":
		return
	var n := String(ap.assigned_animation)
	var pos := ap.current_animation_position
	var playing := ap.is_playing()
	if not ataque.is_empty() and not _golpe_dado and n == ataque.anim and pos >= tiempo_golpe(n):
		_golpe_dado = true
		print("[duelo] %s: %s conecta a los %.2f s" % [nombre, ataque.nombre, pos / maxf(ap.speed_scale, 0.01)])
		ap.speed_scale = float(DatosCombate.TIPOS[ataque.tipo].vel_tras)    # la recuperacion, a su ritmo
		golpe.emit(self, ataque)
	_tick_sfx(n, pos, playing)
	rayos.tick(n, pos, playing)


# ---------------------------------------------------------------- sonido ----
func _cargar_sfx(model_path: String) -> void:
	_sfx_dir = model_path.get_basename() + ".sonidos"
	var otros := String(rayos.data.get("_sonidos", "")) if rayos else ""
	if otros != "":                          # el Oscuro: los suyos y, los que no tenga, los del Max
		_sfx_dir2 = model_path.get_base_dir().path_join(otros + ".sonidos")
		if not DirAccess.dir_exists_absolute(_sfx_dir):
			_sfx_dir = _sfx_dir2
	if not DirAccess.dir_exists_absolute(_sfx_dir):
		_sfx_dir = ""
		return
	var jf := _sfx_dir.path_join("eventos.json")
	if FileAccess.file_exists(jf):
		var data = JSON.parse_string(FileAccess.get_file_as_string(jf))
		if data is Dictionary:
			_sfx_events = data


func _sfx(nombre_s: String, g := 0.0) -> void:
	if _sfx_dir == "":
		return
	if not _sfx_cache.has(nombre_s):         # todas sus variantes: canto.wav, canto_b.wav, canto_c.wav...
		var lista: Array[AudioStream] = []
		for sufijo in ["", "_b", "_c", "_d"]:
			for d in [_sfx_dir, _sfx_dir2]:
				var p: String = d.path_join(nombre_s + sufijo + ".wav")
				if d != "" and FileAccess.file_exists(p):
					lista.append(AudioStreamWAV.load_from_file(p))
					break
		_sfx_cache[nombre_s] = lista
	var s: AudioStream = null if _sfx_cache[nombre_s].is_empty() else _sfx_cache[nombre_s].pick_random()
	if s == null:
		return
	var pl := _players[_pn]
	_pn = (_pn + 1) % _players.size()
	pl.stream = s
	pl.volume_db = g + gain_db
	pl.pitch_scale = randf_range(0.96, 1.04)      # nunca suena dos veces exactamente igual
	pl.play()


func _tick_sfx(n: String, pos: float, playing: bool) -> void:
	if n != _last_anim:
		_last_anim = n
		_last_pos = pos
		return
	if playing and _sfx_events.has(n) and pos >= _last_pos:
		for ev in _sfx_events[n]:
			if ev[0] > _last_pos and ev[0] <= pos:
				_sfx(ev[1], float(ev[2]) if ev.size() > 2 else 0.0)
	_last_pos = pos
