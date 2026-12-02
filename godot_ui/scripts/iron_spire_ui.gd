class_name IronSpireUI
extends Control
## Godot-native presentation layer. It renders snapshots and emits player intents;
## the host game remains responsible for movement, combat, progression, and saves.

signal action_requested(action_id: StringName)
signal view_changed(view_id: StringName)

const MAP_ROWS: Array[String] = [
	"???????",
	"?.|.???",
	"?..|.??",
	"??..P.!",
	"??..|E?",
	"???T|.?",
	"????.>?",
]

const DUNGEON_TILE_TEXTURE: Texture2D = preload("res://assets/ui/dungeon_tile.png")

@onready var map_grid: GridContainer = %MapGrid
@onready var event_list: VBoxContainer = %EventList
@onready var overlay_panel: PanelContainer = %OverlayPanel
@onready var overlay_body: VBoxContainer = %OverlayBody
@onready var dimmer: ColorRect = %Dimmer

var _snapshot: Dictionary = {}
var _current_view: StringName = &"explore"
var _return_focus: Control
var _skill_picker: HBoxContainer


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_apply_resource_colors()
	_connect_view_button(%ExploreButton, &"explore")
	_connect_view_button(%CombatButton, &"combat")
	_connect_view_button(%PackButton, &"inventory")
	_connect_view_button(%PathButton, &"paths")
	_connect_view_button(%PauseButton, &"pause")
	%MoveButton.pressed.connect(_emit_action.bind(&"move"))
	%InteractButton.pressed.connect(_emit_action.bind(&"interact"))
	%OverlayClose.pressed.connect(_close_overlay)
	apply_snapshot(_demo_snapshot())
	_show_view(&"explore")


## Public entry point for a future controller or game scene.
func apply_snapshot(snapshot: Dictionary) -> void:
	_snapshot = snapshot.duplicate(true)
	var floor_data: Dictionary = _snapshot.get("floor", {})
	var player: Dictionary = _snapshot.get("player", {})
	var map_data: Dictionary = _snapshot.get("map", {})
	var combat: Dictionary = _snapshot.get("combat", {})
	var enemy: Dictionary = combat.get("enemy", {})

	%BiomeLabel.text = "FLOOR %02d / %02d · %s" % [
		int(floor_data.get("number", 1)),
		int(floor_data.get("max_floors", 5)),
		str(floor_data.get("element", "PHYSICAL")),
	]
	%BiomeName.text = str(floor_data.get("name", "The Rusted Foundry"))
	%WorldSubtitle.text = str(floor_data.get("subtitle", "A maze of iron and old machinery."))
	%SeedLabel.text = "RUN %02d  ·  SEED %s" % [int(_snapshot.get("run_number", 1)), str(floor_data.get("seed", "----"))]
	%RoomCountLabel.text = "%d / %d ROOMS" % [int(map_data.get("mapped_count", 0)), int(map_data.get("total_count", 0))]

	%HeroName.text = str(player.get("name", "Wanderer"))
	%ClassLabel.text = "%s · %s" % [str(player.get("role", "Hero")).to_upper(), str(player.get("path_name", "Unsworn")).to_upper()]
	%LevelLabel.text = "LEVEL %02d" % int(player.get("level", 1))
	_update_bar(%HPBar, %HPLabel, "♥ VITALITY", int(player.get("hp", 1)), int(player.get("max_hp", 1)))
	_update_bar(%MPBar, %MPLabel, "✦ FOCUS", int(player.get("mp", 0)), int(player.get("max_mp", 1)))
	%StatsLabel.text = "ATK %02d     DEF %02d\nCRIT %d%%   COMBO +%d%%" % [
		int(player.get("atk", 0)),
		int(player.get("defense", 0)),
		int(round(float(player.get("crit_chance", 0.0)) * 100.0)),
		int(round(float(player.get("combo_bonus", 0.0)) * 100.0)),
	]
	var xp_to_next := maxi(1, int(player.get("xp_to_next", 1)))
	%XPLabel.text = "EXPERIENCE  %s / %s" % [_number(int(player.get("xp", 0))), _number(xp_to_next)]
	%XPBar.max_value = xp_to_next
	%XPBar.value = clampi(int(player.get("xp", 0)), 0, xp_to_next)
	%EquipmentLabel.text = "⚔ WEAPON  %s\n▣ ARMOR  %s" % [str(player.get("weapon", "None")), str(player.get("armor", "None"))]
	%EffectLabel.text = str(player.get("effect_summary", "No active effects"))
	%GoldLabel.text = "◉ CARRIED GOLD   %s G" % _number(int(player.get("gold", 0)))

	%ThreatLabel.text = "%s · %s" % [str(enemy.get("name", "No nearby threat")).to_upper(), str(enemy.get("rank", "SCOUTED")).to_upper()]
	%ThreatIntent.text = str(combat.get("intent_text", "The room is quiet."))
	%EnemyHPBar.max_value = maxi(1, int(enemy.get("max_hp", 1)))
	%EnemyHPBar.value = clampi(int(enemy.get("hp", 0)), 0, int(%EnemyHPBar.max_value))
	_build_map(map_data)
	_build_event_list(_snapshot.get("recent_events", []))
	if _current_view != &"explore":
		_show_view(_current_view)


func _update_bar(bar: ProgressBar, label: Label, label_text: String, current: int, maximum: int) -> void:
	var safe_maximum := maxi(1, maximum)
	bar.max_value = safe_maximum
	bar.value = clampi(current, 0, safe_maximum)
	label.text = "%s   %d / %d" % [label_text, current, safe_maximum]


func _build_map(map_data: Dictionary) -> void:
	for child in map_grid.get_children():
		map_grid.remove_child(child)
		child.queue_free()
	var cells: Array = map_data.get("cells", [])
	map_grid.columns = maxi(1, int(map_data.get("width", 7)))
	for cell_data in cells:
		if not cell_data is Dictionary:
			continue
		var kind := str(cell_data.get("kind", "unknown"))
		var tile := PanelContainer.new()
		tile.custom_minimum_size = Vector2(42, 42)
		tile.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		tile.mouse_filter = Control.MOUSE_FILTER_IGNORE
		tile.add_theme_stylebox_override("panel", _tile_style(kind))
		var symbol := Label.new()
		symbol.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		symbol.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		symbol.add_theme_font_size_override("font_size", 16)
		symbol.add_theme_color_override("font_color", _tile_color(kind))
		symbol.text = _tile_symbol(kind)
		tile.add_child(symbol)
		map_grid.add_child(tile)


func _build_event_list(events: Array) -> void:
	for child in event_list.get_children():
		event_list.remove_child(child)
		child.queue_free()
	for event in events.slice(0, 4):
		var event_label := Label.new()
		var message := str(event)
		if event is Dictionary:
			message = str(event.get("message", event))
		event_label.text = "▸  %s" % message
		event_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		event_label.add_theme_font_size_override("font_size", 10)
		event_label.add_theme_color_override("font_color", Color("#c6c1b4"))
		event_list.add_child(event_label)


func _connect_view_button(button: Button, view_id: StringName) -> void:
	button.toggle_mode = true
	button.focus_mode = Control.FOCUS_ALL
	button.pressed.connect(_open_view.bind(view_id, button))


func _open_view(view_id: StringName, trigger: Control) -> void:
	if view_id == &"explore":
		_return_focus = null
		_show_view(view_id)
		%ExploreButton.grab_focus()
		return
	_return_focus = trigger
	_show_view(view_id)
	%OverlayClose.grab_focus()


func _show_view(view_id: StringName) -> void:
	_current_view = view_id
	var is_overlay := view_id != &"explore"
	dimmer.visible = is_overlay
	overlay_panel.visible = is_overlay
	%ExploreButton.set_pressed_no_signal(view_id == &"explore")
	%CombatButton.set_pressed_no_signal(view_id == &"combat")
	%PackButton.set_pressed_no_signal(view_id == &"inventory")
	%PathButton.set_pressed_no_signal(view_id == &"paths")
	%PauseButton.set_pressed_no_signal(view_id == &"pause")
	for child in overlay_body.get_children():
		child.queue_free()
	_skill_picker = null
	if is_overlay:
		_render_overlay(view_id)
	view_changed.emit(view_id)


func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED and is_node_ready():
		var viewport_size := get_viewport_rect().size
		overlay_panel.custom_minimum_size = Vector2(
			maxf(240.0, minf(760.0, viewport_size.x - 32.0)),
			maxf(280.0, minf(440.0, viewport_size.y - 32.0)),
		)


func _render_overlay(view_id: StringName) -> void:
	match view_id:
		&"combat":
			%OverlayEyebrow.text = "HOSTILE ENCOUNTER · TURN 03"
			%OverlayTitle.text = "The furnace stirs"
			%OverlaySubtitle.text = "Read the tell. Choose your response."
			_add_card("CINDER SENTINEL · 92 / 146 HP", "Armored construct · fire element · vulnerable to ice", Color("#d75a4a"))
			_add_card("TELEGRAPH · HEAVY STRIKE", "It braces, then winds up a slag hammer aimed at one target.", Color("#e48b6a"))
			_add_action_row([
				["Attack", "No cost", &"combat_attack"],
				["Skills", "8–14 MP", &"combat_skills"],
				["Item", "Field tonic ×2", &"combat_item"],
				["Guard", "Reduce next hit", &"combat_guard"],
				["Flee", "Risk an opportunity strike", &"combat_flee"],
			])
		&"inventory":
			%OverlayEyebrow.text = "FIELD KIT · 6 / 18 SLOTS"
			%OverlayTitle.text = "Pack & provisions"
			%OverlaySubtitle.text = "Equipment and supplies for the next descent."
			_add_card("HUNTER'S SHORTBOW", "Equipped weapon · ATK +4", Color("#e0bb73"))
			_add_card("FIELD TONIC ×2", "Consumable · restore 45 HP", Color("#87ad83"))
			_add_card("SMELTER'S SIGIL", "Relic · combo damage +8%", Color("#69c6c2"))
			_add_card("EMBER SHARD ×3", "Crafting material · uncommon", Color("#d09068"))
		&"paths":
			%OverlayEyebrow.text = "RANGER · LEVEL 04"
			%OverlayTitle.text = "Choose your path"
			%OverlaySubtitle.text = "Core paths unlock at level 3. Prestige paths require high-level feats."
			_add_card("TIER I · GLOOMSTALKER", "+5 ATK · +9% Crit · +2 d20 · Umbral Ambush\nAvailable to select", Color("#c2a067"))
			_add_card("TIER I · STORMSTRIDER", "+4 ATK · +20 MP · +30% combo damage · Tempest Barrage\nSelected path", Color("#69c6c2"))
			_add_card("TIER II · APEX DEADEYE", "Requires Lv. 5 · 10 kills · 26 ATK · Floor 3+\nLocked · 2 requirements unmet", Color("#d09068"))
			_add_card("TIER II · PRIMAL WARDEN", "Requires Lv. 6 · 2 combos · 2 bosses · 1 relic\nLocked · 4 requirements unmet", Color("#d09068"))
		&"pause":
			%OverlayEyebrow.text = "ASCENT SUSPENDED · PREVIEW"
			%OverlayTitle.text = "Pause the ascent"
			%OverlaySubtitle.text = "Your run is safe. Choose where to go next."
			_add_action_row([
				["Resume", "Return to the foundry", &"resume"],
				["Save run", "Store progress", &"save"],
				["Options", "Audio, display, controls", &"options"],
				["Return to title", "Leave this run", &"return_to_title"],
			])


func _add_card(title_text: String, detail_text: String, accent: Color) -> void:
	var card := PanelContainer.new()
	var stack := VBoxContainer.new()
	stack.add_theme_constant_override("separation", 3)
	var title := Label.new()
	title.text = title_text
	title.add_theme_font_size_override("font_size", 12)
	title.add_theme_color_override("font_color", accent)
	var detail := Label.new()
	detail.text = detail_text
	detail.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	detail.add_theme_font_size_override("font_size", 10)
	stack.add_child(title)
	stack.add_child(detail)
	card.add_child(stack)
	overlay_body.add_child(card)


func _add_action_row(actions: Array) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 7)
	for entry in actions:
		var button := Button.new()
		button.text = "%s\n%s" % [str(entry[0]), str(entry[1])]
		button.custom_minimum_size = Vector2(115, 54)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.focus_mode = Control.FOCUS_ALL
		var action_id := StringName(entry[2])
		if action_id == &"combat_skills":
			button.pressed.connect(_toggle_skill_picker)
		else:
			button.pressed.connect(_emit_action.bind(action_id))
		row.add_child(button)
	overlay_body.add_child(row)


func _toggle_skill_picker() -> void:
	if is_instance_valid(_skill_picker):
		_skill_picker.visible = not _skill_picker.visible
		return
	_skill_picker = HBoxContainer.new()
	_skill_picker.add_theme_constant_override("separation", 7)
	var skills := [
		["Hunter's Mark", "8 MP · expose target", &"skill_hunters_mark"],
		["Frost Arrow", "10 MP · ice damage", &"skill_frost_arrow"],
		["Storm Volley", "14 MP · chain lightning", &"skill_storm_volley"],
	]
	for skill in skills:
		var button := Button.new()
		button.text = "%s\n%s" % [str(skill[0]), str(skill[1])]
		button.custom_minimum_size = Vector2(145, 48)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.focus_mode = Control.FOCUS_ALL
		button.pressed.connect(_emit_action.bind(StringName(skill[2])))
		_skill_picker.add_child(button)
	overlay_body.add_child(_skill_picker)


func _tile_style(kind: String) -> StyleBoxTexture:
	var style := StyleBoxTexture.new()
	style.texture = DUNGEON_TILE_TEXTURE
	style.texture_margin_left = 1.0
	style.texture_margin_top = 1.0
	style.texture_margin_right = 1.0
	style.texture_margin_bottom = 1.0
	style.content_margin_left = 3.0
	style.content_margin_top = 3.0
	style.content_margin_right = 3.0
	style.content_margin_bottom = 3.0
	style.modulate_color = _tile_tint(kind)
	return style


func _tile_tint(kind: String) -> Color:
	match kind:
		"floor": return Color("#aab7ca")
		"corridor": return Color("#8494b0")
		"player": return Color("#8c9cb7")
		"enemy", "trap": return Color("#c5625b")
		"treasure", "stairs": return Color("#d6b66f")
		"unknown": return Color("#404a64")
		_: return Color("#74819a")


func _tile_color(kind: String) -> Color:
	match kind:
		"player": return Color("#fff0c1")
		"enemy", "trap": return Color("#fff0df")
		"treasure", "stairs": return Color("#fff0b0")
		"corridor": return Color("#e1e8f3")
		"unknown": return Color("#b5bfd2")
		"floor": return Color("#4e5a73")
		_: return Color("#d3dbea")


func _tile_symbol(kind: String) -> String:
	match kind:
		"player": return "▲"
		"enemy": return "E"
		"treasure": return "◆"
		"trap": return "!"
		"stairs": return "⇧"
		"corridor": return "┼"
		"floor": return "·"
		_: return "?"


func _apply_resource_colors() -> void:
	var mana_fill := StyleBoxFlat.new()
	mana_fill.bg_color = Color("#63b5d8")
	mana_fill.border_color = Color("#a1d6ed")
	%MPBar.add_theme_stylebox_override("fill", mana_fill)
	var xp_fill := StyleBoxFlat.new()
	xp_fill.bg_color = Color("#d5a84e")
	xp_fill.border_color = Color("#f2d080")
	%XPBar.add_theme_stylebox_override("fill", xp_fill)
	var enemy_fill := StyleBoxFlat.new()
	enemy_fill.bg_color = Color("#d94d49")
	enemy_fill.border_color = Color("#f08072")
	%EnemyHPBar.add_theme_stylebox_override("fill", enemy_fill)


func _emit_action(action_id: StringName) -> void:
	action_requested.emit(action_id)
	%FooterLabel.text = "UI PREVIEW · emitted intent: %s · connect a game controller to handle it" % String(action_id)


func _close_overlay() -> void:
	_show_view(&"explore")
	if is_instance_valid(_return_focus):
		_return_focus.grab_focus()
	else:
		%ExploreButton.grab_focus()
	_return_focus = null


func _unhandled_key_input(event: InputEvent) -> void:
	var key_event := event as InputEventKey
	if key_event == null or not key_event.pressed or key_event.echo:
		return
	var handled := true
	match key_event.keycode:
		KEY_ESCAPE:
			if _current_view == &"explore":
				var focus_owner := get_viewport().gui_get_focus_owner() as Control
				_open_view(&"pause", focus_owner if is_instance_valid(focus_owner) else self)
			else:
				_close_overlay()
		KEY_1:
			if _current_view == &"combat": _emit_action(&"combat_attack")
			else: _open_view(&"explore", self)
		KEY_2:
			if _current_view == &"combat": _emit_action(&"combat_skills")
			else: _open_view(&"combat", self)
		KEY_3:
			if _current_view == &"combat": _emit_action(&"combat_item")
		KEY_4:
			if _current_view == &"combat": _emit_action(&"combat_guard")
		KEY_5:
			if _current_view == &"combat": _emit_action(&"combat_flee")
		KEY_I:
			_open_view(&"inventory", self)
		KEY_P:
			_open_view(&"paths", self)
		KEY_C:
			_emit_action(&"open_crafting")
		KEY_Q:
			_emit_action(&"open_quests")
		KEY_L:
			_emit_action(&"open_event_log")
		KEY_V:
			_emit_action(&"save_run")
		KEY_W, KEY_UP:
			if _current_view == &"explore": _emit_action(&"move_up")
		KEY_S, KEY_DOWN:
			if _current_view == &"explore": _emit_action(&"move_down")
		KEY_A, KEY_LEFT:
			if _current_view == &"explore": _emit_action(&"move_left")
		KEY_D, KEY_RIGHT:
			if _current_view == &"explore": _emit_action(&"move_right")
		KEY_ENTER, KEY_KP_ENTER, KEY_U:
			if _current_view == &"explore": _emit_action(&"interact")
		_:
			handled = false
	if handled:
		get_viewport().set_input_as_handled()


func _number(value: int) -> String:
	return str(value)


func _demo_snapshot() -> Dictionary:
	var kind_for_code := {
		"?": "unknown", ".": "floor", "|": "corridor", "P": "player",
		"E": "enemy", "T": "treasure", "!": "trap", ">": "stairs",
	}
	var cells: Array[Dictionary] = []
	for y in range(MAP_ROWS.size()):
		for x in range(MAP_ROWS[y].length()):
			var code := MAP_ROWS[y].substr(x, 1)
			cells.append({"x": x, "y": y, "kind": kind_for_code.get(code, "unknown"), "visited": code != "?"})
	return {
		"run_number": 7,
		"floor": {"number": 2, "max_floors": 5, "name": "Cinder Smeltery", "subtitle": "Molten slag channels superheat the iron walkways.", "element": "FIRE", "seed": "4F2A"},
		"map": {"width": 7, "height": 7, "cells": cells, "mapped_count": 12, "total_count": 31},
		"player": {"name": "Ash Vale", "role": "Ranger", "path_name": "Stormstrider", "level": 4, "hp": 78, "max_hp": 105, "mp": 34, "max_mp": 75, "atk": 21, "defense": 7, "crit_chance": 0.22, "combo_bonus": 0.30, "xp": 3480, "xp_to_next": 4200, "gold": 284, "weapon": "Hunter's Shortbow", "armor": "Worn Fieldcoat", "effect_summary": "ϟ  STATIC CHARGE · next storm skill +1 chain"},
		"combat": {"intent_text": "It is drawing heat into its hammer.", "enemy": {"name": "Cinder Sentinel", "rank": "DANGER", "hp": 92, "max_hp": 146}},
		"recent_events": [
			{"message": "Storm charge gathers along your bowstring."},
			{"message": "Magma Vent discovered in the eastern passage."},
			{"message": "Found an Ember Shard cache."},
			{"message": "Scrap Hound defeated · 42 XP."},
		],
	}
