extends AudioStreamPlayer
## Musica de MENU en bucle que sigue por donde iba al cambiar de escena (menu de inicio <-> laboratorio).
## Uso:  add_child(MusicaMenu.crear("laboratorio.mp3", -10.0))
## Pistas: musica/calma.ogg (menu de inicio), musica/mapa.mp3 (mapa del mundo), musica/laboratorio.mp3 (laboratorio), musica/bestiario.mp3 (tus criaturas), musica/tienda.mp3 (tienda), musica/captura_completa.mp3 (catalogo tras capturar uno nuevo).

var clave := ""


static func crear(archivo: String, db: float):
	var base := ProjectSettings.globalize_path("res://") if OS.has_feature("editor") \
		else OS.get_executable_path().get_base_dir() + "/"
	var path := base.path_join("musica/" + archivo)
	var p = load("res://scripts/musica_menu.gd").new()
	p.clave = "musica_pos_" + archivo.get_basename()
	p.volume_db = -60.0
	if FileAccess.file_exists(path) and archivo.ends_with(".ogg"):      # (.ogg: el bucle no hace hueco)
		var so := AudioStreamOggVorbis.load_from_file(path)
		if so:
			so.loop = true
			p.stream = so
	elif FileAccess.file_exists(path):
		var st := AudioStreamMP3.new()
		st.data = FileAccess.get_file_as_bytes(path)
		st.loop = true
		p.stream = st
	p.set_meta("db", db)
	return p


func _ready() -> void:
	if stream == null:
		return
	var desde := float(Engine.get_meta(clave, 0.0))
	play(fmod(desde, stream.get_length()))
	create_tween().tween_property(self, "volume_db", float(get_meta("db", -10.0)), 1.2)


func _exit_tree() -> void:
	if playing:
		Engine.set_meta(clave, get_playback_position())
