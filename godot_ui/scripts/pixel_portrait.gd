extends ColorRect
## Procedural pixel-block portrait placeholder; replace with a Sprite2D/TextureRect
## once final character art is available.

const SCALE_SIZE := Vector2(64.0, 70.0)


func _ready() -> void:
	color = Color("#151c20")
	resized.connect(queue_redraw)
	queue_redraw()


func _draw() -> void:
	var scale_factor := size / SCALE_SIZE
	# Backplate scratches and furnace-lit edge.
	_draw_pixel_rect(scale_factor, 3, 4, 58, 62, Color("#1c282b"))
	_draw_pixel_rect(scale_factor, 4, 5, 2, 60, Color("#8b4d36"))
	_draw_pixel_rect(scale_factor, 7, 9, 50, 43, Color("#253237"))
	# Hood and face.
	_draw_pixel_polygon(scale_factor, [[16, 26], [19, 11], [29, 5], [46, 7], [55, 22], [50, 48], [15, 48]], Color("#8b4d36"))
	_draw_pixel_polygon(scale_factor, [[21, 22], [25, 14], [42, 14], [48, 25], [45, 43], [22, 43]], Color("#b38f69"))
	# Deep visor with a cold arc glint.
	_draw_pixel_rect(scale_factor, 21, 25, 27, 7, Color("#10161b"))
	_draw_pixel_rect(scale_factor, 24, 27, 8, 2, Color("#69c6c2"))
	_draw_pixel_rect(scale_factor, 38, 27, 7, 2, Color("#69c6c2"))
	_draw_pixel_rect(scale_factor, 30, 37, 11, 3, Color("#79583e"))
	# Mantle and small brass armor plates.
	_draw_pixel_polygon(scale_factor, [[18, 47], [25, 42], [43, 42], [51, 49], [59, 67], [7, 67]], Color("#344943"))
	_draw_pixel_rect(scale_factor, 13, 54, 12, 5, Color("#c2a067"))
	_draw_pixel_rect(scale_factor, 40, 52, 13, 4, Color("#8b4d36"))
	_draw_pixel_rect(scale_factor, 28, 48, 10, 17, Color("#202a30"))
	_draw_pixel_rect(scale_factor, 29, 50, 8, 1, Color("#c2a067"))


func _draw_pixel_rect(scale_factor: Vector2, x: float, y: float, width: float, height: float, tint: Color) -> void:
	draw_rect(Rect2(Vector2(x, y) * scale_factor, Vector2(width, height) * scale_factor), tint)


func _draw_pixel_polygon(scale_factor: Vector2, points: Array, tint: Color) -> void:
	var scaled_points := PackedVector2Array()
	for point in points:
		scaled_points.append(Vector2(point[0], point[1]) * scale_factor)
	draw_colored_polygon(scaled_points, tint)
