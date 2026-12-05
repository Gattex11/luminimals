extends Camera3D
## Cámara orbital: arrastrar (izq.) gira, botón central/derecho desplaza, rueda hace zoom.

var target := Vector3(0, 2, 0)
var distance := 14.0
var yaw := deg_to_rad(-30.0)
var pitch := deg_to_rad(-12.0)

var _goal_target := target
var _goal_distance := distance
var _rotating := false
var _panning := false


func _ready() -> void:
	fov = 40.0
	near = 0.05
	far = 500.0
	_apply()


func frame_aabb(box: AABB) -> void:
	_goal_target = box.get_center()
	var radius: float = max(box.size.length() * 0.5, 0.5)
	_goal_distance = radius / tan(deg_to_rad(fov * 0.5)) * 1.1


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		match mb.button_index:
			MOUSE_BUTTON_LEFT:
				_rotating = mb.pressed
			MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_RIGHT:
				_panning = mb.pressed
			MOUSE_BUTTON_WHEEL_UP:
				if mb.pressed:
					_goal_distance = max(_goal_distance * 0.9, 0.5)
			MOUSE_BUTTON_WHEEL_DOWN:
				if mb.pressed:
					_goal_distance = min(_goal_distance * 1.1, 200.0)
	elif event is InputEventMouseMotion:
		var mm := event as InputEventMouseMotion
		if _rotating:
			yaw -= mm.relative.x * 0.006
			pitch = clamp(pitch - mm.relative.y * 0.006, deg_to_rad(-85), deg_to_rad(85))
		elif _panning:
			var k := distance * 0.0016
			_goal_target += (-global_basis.x * mm.relative.x + global_basis.y * mm.relative.y) * k


func _process(delta: float) -> void:
	var k := 1.0 - exp(-delta * 12.0)
	target = target.lerp(_goal_target, k)
	distance = lerp(distance, _goal_distance, k)
	_apply()


func _apply() -> void:
	var dir := Vector3(sin(yaw) * cos(pitch), -sin(pitch), cos(yaw) * cos(pitch))
	global_position = target + dir * distance
	look_at(target, Vector3.UP)
