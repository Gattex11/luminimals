extends Node
## RAGDOLL de cuerpo entero (fisica Verlet propia, estable y sin piezas que se despeguen).
## Se monta con los huesos tal y como acaba la animacion de derrota:
##   - torso rigido (cadera, columna, cuello, hombros, caderas de las patas, raiz de la cola)
##   - cuello + cabeza, cola, y las cuatro patas (hombro-codo-muneca-mano / cadera-rodilla-tobillo-pie)
## Gravedad, longitudes fijas, angulos maximos en codos/rodillas/cuello/cola y choque con el suelo.
## Un "tono muscular" que se apaga poco a poco evita posturas imposibles mientras se desploma.
## Despues los huesos se orientan para seguir los puntos simulados.

const GRAVEDAD := 9.8
const AMORTIGUA := 0.975
const ITER := 10
const DURACION := 5.0

var skel: Skeleton3D
var suelo_y := 0.0
var activo := false
var _t := 0.0

var p: Array = []        # posiciones (mundo)
var prev: Array = []
var margen: Array = []   # altura minima sobre el suelo de cada punto
var palos: Array = []    # [a, b, largo]
var angulos: Array = []  # [a, b, c, ang_max]   angulo entre (b-a) y (c-b)
var torso: Array = []    # indices de puntos del torso rigido
var _rest_local: Array = []   # posicion de cada punto en el marco del torso al empezar
var _b0 := Basis()
var _c0 := Vector3.ZERO
var _cog0w := Transform3D()   # cog en el mundo al empezar
var _id := {}            # nombre de punto -> indice
var apuntar: Array = []  # [hueso, punto_desde, punto_hasta]  el hueso orienta su eje Y
var colocar: Array = []  # [hueso, punto]  el hueso (objetivo IK) se mueve a ese punto
var _cog := -1


func _g(i: int) -> Transform3D:
	return skel.global_transform * skel.get_bone_global_pose(i)


func _b(n: String) -> int:
	return skel.find_bone(n)


var _bajo: Dictionary = {}     # hueso -> y mas baja de la malla que mueve (mundo, al empezar)
var _hueso_pt: Dictionary = {} # punto -> hueso cuya malla lo rodea
var _muestras: Dictionary = {}  # hueso -> vertices de su malla en su espacio local (para comprobar el suelo)
var _tmp_m: Dictionary = {}


## La MALLA no puede atravesar el suelo: el margen de cada punto es cuanta malla cuelga por debajo
## de su articulacion (medido en la pose al empezar). Si no hay malla para ese hueso, 'm' por defecto.
func _pt(nombre: String, pos: Vector3, m: float, hueso := "") -> int:
	_id[nombre] = p.size()
	p.append(pos)
	prev.append(pos)
	var mg := m
	if hueso != "" and _bajo.has(hueso):
		mg = maxf(0.0, pos.y - float(_bajo[hueso])) + 0.008
	margen.append(minf(mg, maxf(pos.y - suelo_y, 0.0)))   # nunca empuja hacia arriba de golpe
	return p.size() - 1


## Recorre la malla con piel y apunta, por hueso, la altura del vertice mas bajo que mueve
## (piel calculada a mano: suma de pesos * pose del hueso * bind).
func _medir_malla(modelo: Node) -> void:
	_bajo.clear()
	_tmp_m.clear()
	for mi_ in modelo.find_children("*", "MeshInstance3D", true, false):
		var mi := mi_ as MeshInstance3D
		if mi.skin == null or mi.mesh == null:
			continue
		var sk := mi.skin
		var mats: Array = []
		var nombres: Array = []
		for bi in sk.get_bind_count():
			var idx := sk.get_bind_bone(bi)
			if idx < 0:
				idx = skel.find_bone(sk.get_bind_name(bi))
			nombres.append(skel.get_bone_name(idx) if idx >= 0 else "")
			mats.append(skel.global_transform * (skel.get_bone_global_pose(maxi(idx, 0)) * sk.get_bind_pose(bi)))
		for sf in mi.mesh.get_surface_count():
			var arr := mi.mesh.surface_get_arrays(sf)
			var vs: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var bs = arr[Mesh.ARRAY_BONES]
			var ws = arr[Mesh.ARRAY_WEIGHTS]
			if bs == null or ws == null or vs.is_empty():
				continue
			var n_inf: int = bs.size() / vs.size()
			for v in vs.size():
				var pos := Vector3.ZERO
				var mejor := -1
				var wmax := -1.0
				for k in n_inf:
					var w: float = ws[v * n_inf + k]
					if w <= 0.0:
						continue
					var b: int = bs[v * n_inf + k]
					pos += (mats[b] * vs[v]) * w
					if w > wmax:
						wmax = w
						mejor = b
				if mejor < 0:
					continue
				var nb: String = nombres[mejor]
				if nb == "":
					continue
				if not _bajo.has(nb) or pos.y < _bajo[nb]:
					_bajo[nb] = pos.y
				if not _tmp_m.has(nb):
					_tmp_m[nb] = []
				_tmp_m[nb].append(pos)
	# muestras por hueso (como mucho 90) guardadas en el espacio del hueso
	_muestras.clear()
	for nb in _tmp_m:
		var lista: Array = _tmp_m[nb]
		var inv := _g(skel.find_bone(nb)).affine_inverse()
		var paso := maxi(1, lista.size() / 90)
		var loc := PackedVector3Array()
		for i in range(0, lista.size(), paso):
			loc.append(inv * lista[i])
		# y siempre los 6 vertices mas bajos (los que tocan antes el suelo)
		lista.sort_custom(func(a, b): return a.y < b.y)
		for i in mini(6, lista.size()):
			loc.append(inv * lista[i])
		_muestras[nb] = loc
	_tmp_m.clear()


func _palo(a: String, b: String) -> void:
	palos.append([_id[a], _id[b], (p[_id[b]] - p[_id[a]]).length()])


func _ang(a: String, b: String, c: String, grados: float) -> void:
	angulos.append([_id[a], _id[b], _id[c], deg_to_rad(grados)])


func _cabeza(n: String) -> Vector3:
	return _g(_b(n)).origin


func _punta(n: String, largo: float) -> Vector3:
	var g := _g(_b(n))
	return g.origin + g.basis.y.normalized() * largo


func empezar(esqueleto: Skeleton3D, suelo: float, modelo: Node = null) -> void:
	skel = esqueleto
	suelo_y = suelo
	if modelo:
		_medir_malla(modelo)
	p.clear(); prev.clear(); margen.clear(); palos.clear(); angulos.clear(); torso.clear()
	apuntar.clear(); colocar.clear(); _id.clear()
	_cog = _b("cog")
	if _cog < 0 or _b("spine") < 0:
		return
	# --- puntos
	for t in [["cad", "hips", 0.16], ["col", "spine", 0.16], ["cue", "neck", 0.14],
			["homL", "arm.L", 0.12], ["homR", "arm.R", 0.12], ["cpL", "thigh.L", 0.12], ["cpR", "thigh.R", 0.12],
			["c1", "tail1", 0.06]]:
		torso.append(_pt(t[0], _cabeza(t[1]), t[2], t[1]))
	_pt("cab", _cabeza("head"), 0.09, "head")
	_pt("hoc", _punta("head", 0.30), 0.06, "jaw")
	for s in ["L", "R"]:
		_pt("cod" + s, _cabeza("forearm." + s), 0.06, "forearm." + s)
		_pt("mun" + s, _cabeza("hand." + s), 0.035, "hand." + s)
		_pt("man" + s, _punta("hand." + s, 0.10), 0.02)
		_pt("rod" + s, _cabeza("shin." + s), 0.07, "shin." + s)
		_pt("tob" + s, _cabeza("foot." + s), 0.04, "foot." + s)
		_pt("pie" + s, _punta("foot." + s, 0.12), 0.02)
	for k in range(2, 6):
		_pt("c%d" % k, _cabeza("tail%d" % k), 0.035, "tail%d" % k)
	_pt("c6", _punta("tail5", 0.12), 0.03)
	if OS.get_cmdline_user_args().has("--debug_ragdoll"):
		var txt := ""
		for nm in _id:
			txt += " %s=%.2f" % [nm, margen[_id[nm]]]
		print("[ragdoll] margenes:", txt)
	# --- torso rigido: todos con todos
	for i in torso.size():
		for j in range(i + 1, torso.size()):
			palos.append([torso[i], torso[j], (p[torso[j]] - p[torso[i]]).length()])
	# --- cadenas
	_palo("cue", "cab"); _palo("cab", "hoc")
	_ang("col", "cue", "cab", 45.0); _ang("cue", "cab", "hoc", 40.0)
	for s in ["L", "R"]:
		_palo("hom" + s, "cod" + s); _palo("cod" + s, "mun" + s); _palo("mun" + s, "man" + s)
		_palo("cp" + s, "rod" + s); _palo("rod" + s, "tob" + s); _palo("tob" + s, "pie" + s)
		_ang("hom" + s, "cod" + s, "mun" + s, 110.0); _ang("cod" + s, "mun" + s, "man" + s, 70.0)
		_ang("cp" + s, "rod" + s, "tob" + s, 120.0); _ang("rod" + s, "tob" + s, "pie" + s, 70.0)
	for k in range(1, 6):
		_palo("c%d" % k, "c%d" % (k + 1))
	_ang("col", "cad", "c2", 60.0)
	for k in range(1, 5):
		_ang("c%d" % k, "c%d" % (k + 1), "c%d" % (k + 2), 40.0)
	# --- huesos que siguen a los puntos (en orden padre -> hijo)
	apuntar = [["neck", "cue", "cab"], ["head", "cab", "hoc"]]
	for k in range(1, 6):
		apuntar.append(["tail%d" % k, "c%d" % k, "c%d" % (k + 1)])
	for s in ["L", "R"]:
		apuntar.append(["arm." + s, "hom" + s, "cod" + s])
		apuntar.append(["forearm." + s, "cod" + s, "mun" + s])
		apuntar.append(["thigh." + s, "cp" + s, "rod" + s])
		apuntar.append(["shin." + s, "rod" + s, "tob" + s])
		colocar.append(["ik_arm." + s, "mun" + s])
		colocar.append(["ik_leg." + s, "tob" + s])
	for s in ["L", "R"]:
		apuntar.append(["hand." + s, "mun" + s, "man" + s])
		apuntar.append(["foot." + s, "tob" + s, "pie" + s])
	# --- marco del torso al empezar
	_b0 = _marco()
	_c0 = _centro()
	_cog0w = _g(_cog)
	_rest_local.clear()
	for i in p.size():
		_rest_local.append(_b0.inverse() * (p[i] - _c0))
	_t = 0.0
	activo = true


func _centro() -> Vector3:
	var c := Vector3.ZERO
	for i in torso:
		c += p[i]
	return c / torso.size()


func _marco() -> Basis:
	var x: Vector3 = (p[_id["homL"]] + p[_id["cpL"]]) - (p[_id["homR"]] + p[_id["cpR"]])
	var y: Vector3 = p[_id["cue"]] - p[_id["cad"]]
	x = x.normalized()
	var z := x.cross(y).normalized()
	y = z.cross(x).normalized()
	return Basis(x, y, z)


func _physics_process(delta: float) -> void:
	if not activo or skel == null:
		return
	_t += delta
	if _t > DURACION:
		return
	var dt := minf(delta, 1.0 / 30.0)
	for k in p.size():
		var v: Vector3 = (p[k] - prev[k]) * AMORTIGUA
		prev[k] = p[k]
		p[k] = p[k] + v + Vector3(0, -GRAVEDAD, 0) * dt * dt
	# tono muscular que se apaga: empuja suavemente hacia la postura inicial (relativa al torso)
	var tono := 0.06 * maxf(0.0, 1.0 - _t / 1.6)
	if tono > 0.0:
		var bm := _marco()
		var cm := _centro()
		for k in p.size():
			if k in torso:
				continue
			p[k] = p[k].lerp(cm + bm * _rest_local[k], tono)
	for _it in ITER:
		for s in palos:
			var a: int = s[0]
			var b: int = s[1]
			var d: Vector3 = p[b] - p[a]
			var l := d.length()
			if l < 0.0001:
				continue
			var corr: Vector3 = d * (0.5 * (l - float(s[2])) / l)
			p[a] += corr
			p[b] -= corr
		for an in angulos:
			var a0: Vector3 = p[an[1]] - p[an[0]]
			var a1: Vector3 = p[an[2]] - p[an[1]]
			if a0.angle_to(a1) > float(an[3]):
				var eje := a0.cross(a1)
				if eje.length() > 0.0001:
					p[an[2]] = p[an[1]] + a0.normalized().rotated(eje.normalized(), float(an[3])) * a1.length()
		for k in p.size():
			var minimo := suelo_y + float(margen[k])
			if p[k].y < minimo:
				p[k].y = minimo
				prev[k].x = lerpf(prev[k].x, p[k].x, 0.5)      # rozamiento con el suelo
				prev[k].z = lerpf(prev[k].z, p[k].z, 0.5)
	_aplicar()
	if _malla_sobre_suelo():
		_aplicar()


func _set_global(i: int, t: Transform3D) -> void:
	var padre := skel.get_bone_parent(i)
	var base := skel.get_bone_global_pose(padre) if padre >= 0 else Transform3D()
	var local := base.affine_inverse() * t
	skel.set_bone_pose_position(i, local.origin)
	skel.set_bone_pose_rotation(i, local.basis.orthonormalized().get_rotation_quaternion())


func _aplicar() -> void:
	var inv := skel.global_transform.affine_inverse()
	# torso: el cog se mueve y gira como el cuerpo rigido simulado
	var r := Basis((_marco() * _b0.inverse()).get_rotation_quaternion())
	var c := _centro()
	var cogw := Transform3D(r * _cog0w.basis, c + r * (_cog0w.origin - _c0))
	_set_global(_cog, inv * cogw)
	# objetivos IK (de ellos cuelgan manos y pies): a su punto
	for e in colocar:
		var i := _b(e[0])
		if i < 0:
			continue
		var g := skel.get_bone_global_pose(i)
		g.origin = inv * p[_id[e[1]]]
		_set_global(i, g)
	# cada hueso apunta su eje Y hacia el siguiente punto
	for e in apuntar:
		var i := _b(e[0])
		if i < 0:
			continue
		var g := skel.get_bone_global_pose(i)
		var actual := g.basis.y.normalized()
		var deseada: Vector3 = (inv.basis * (p[_id[e[2]]] - p[_id[e[1]]])).normalized()
		if actual.dot(deseada) > 0.99999:
			continue
		g.basis = Basis(Quaternion(actual, deseada)) * g.basis.orthonormalized()
		_set_global(i, g)
	# depuracion: alturas de cabeza, torso y patas
	if OS.get_cmdline_user_args().has("--debug_ragdoll") and int(_t * 4.0) != int((_t - get_physics_process_delta_time()) * 4.0):
		print("[ragdoll] t=%.2f cad=%.2f cue=%.2f hoc=%.2f mun=%.2f/%.2f tob=%.2f/%.2f c6=%.2f" % [_t,
			p[_id["cad"]].y - suelo_y, p[_id["cue"]].y - suelo_y, p[_id["hoc"]].y - suelo_y,
			p[_id["munL"]].y - suelo_y, p[_id["munR"]].y - suelo_y, p[_id["tobL"]].y - suelo_y,
			p[_id["tobR"]].y - suelo_y, p[_id["c6"]].y - suelo_y])



## Comprueba la MALLA real de cada hueso contra el suelo: si algun vertice se mete, sube los puntos
## de ese hueso justo lo que falta (sin darles velocidad hacia arriba).
func _malla_sobre_suelo() -> bool:
	var tocado := false
	var lista: Array = []
	for nb in ["hips", "spine"]:
		lista.append([nb, torso])
	for e in apuntar:
		lista.append([e[0], [_id[e[1]], _id[e[2]]]])
	lista.append(["jaw", [_id["cab"], _id["hoc"]]])
	for it in lista:
		var nb: String = it[0]
		if not _muestras.has(nb):
			continue
		var g := _g(skel.find_bone(nb))
		var bajo := INF
		for v in _muestras[nb]:
			bajo = minf(bajo, (g * v).y)
		var falta := suelo_y + 0.004 - bajo
		if falta > 0.001:
			for k in it[1]:
				p[k].y += falta
				prev[k].y += falta
			tocado = true
	return tocado
