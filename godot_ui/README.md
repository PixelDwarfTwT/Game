# Godot-native Iron Spire UI preview

This folder is the native Godot UI scaffold. It uses Godot `Control` nodes in
`scenes/iron_spire_ui.tscn`, the shared `theme/iron_spire_theme.tres` resource,
and `scripts/iron_spire_ui.gd` for presentation state and signals.

## Open the preview

Open this folder as a project in Godot 4, then press **F5** to run the project
from the editor (**F6** runs the current scene). The sample values and
pixel-art-style
silhouettes are placeholders; this preview is not connected to the Python
game, and it does not apply movement, combat, class progression, or save rules.

The HTML file in `../docs/godot-ui/` is only a visual reference. Godot does not
load it into the game.

## Preview navigation

- `1` / `2` — open exploration / combat; during combat, `1`–`5` emit Attack, Skills, Item, Guard, and Flee
- `I` — inventory
- `P` — class paths
- `Esc` — pause, then close back to exploration
- `WASD` or arrow keys — emit movement intents while exploring
- `Enter` or `U` — emit an interact intent while exploring
- `C` / `Q` / `L` / `V` — emit crafting, quest, event-log, and save intents

Buttons emit `action_requested(action_id)` and screen changes emit
`view_changed(view_id)`. A future game scene can connect those signals to its
controller and call `apply_snapshot(snapshot)` with current floor, player, map,
combat, and event data. Keep gameplay validation and state changes outside this
presentation layer.

The initial snapshot is deliberately local demo data so the interface can be
reviewed without the Python game or a bridge process.

## Pixel UI textures

The stone panels, wooden action buttons and tiled map use original project
textures in `assets/ui/`. They were generated from the source script with
`python tools/generate_ui_textures.py` and use nearest-neighbor filtering. The
provenance register is in `../docs/godot-ui/asset-register.csv`. The provided
top-down roguelike image informed the style only; no artwork was copied.
