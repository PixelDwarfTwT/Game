# Iron Spire 2D UI — Godot Handoff

Native Godot preview: [godot_ui project](../../godot_ui/README.md)  
Optional visual reference: [iron-spire-ui-mockup.html](iron-spire-ui-mockup.html)  
Design brief: [approved design direction](../superpowers/specs/2026-12-02-godot-2d-ui-design.md)

## Purpose and status

This handoff accompanies a small Godot-native UI preview project under
`godot_ui/`. Its controls are saved in a `.tscn` scene, use a shared `.tres`
theme, and use GDScript for view state and emitted intents. The optional HTML
file is only a browser-based visual reference; Godot does not load it into the
game. Silhouettes, room arrangement, enemy, and hero values are illustrative,
not final assets or a live connection to the Python game.

The current game remains a Python terminal game. The Godot preview is isolated
and does not change Python gameplay, balance, or saves. There is no art pipeline
or Python-to-Godot bridge. Keep game rules and progression in the game/controller
layer when this UI is integrated into the finished game.

## Visual system

| Token | Value | Use |
| --- | --- | --- |
| Midnight backdrop | `#131120` | Screen background and map wells |
| Inset slate | `#22263A` | Panel interiors and deep surfaces |
| Stone bevel | `#7E8BA7` | Nine-slice frames and room borders |
| Pale stone | `#C5CFE0` | Frame highlights and readable details |
| Worn wood | `#AC815E` | Action buttons and item accents |
| Aged brass | `#C2A067` | Headings, XP, treasure and selected navigation |
| Parchment | `#EFE7D8` | Primary text |
| Focus blue | `#63B5D8` | Mana and focus effects |
| Health red | `#D94D49` | HP, hostile health, hazards and urgent intent |

The preview uses original nine-slice stone and wood textures with nearest
filtering, square borders and a compact pixel-tile map. Keep symbols visible
over every map cell and pair danger colors with readable labels. The supplied
image guides the stone frame, wooden item, and red health-bar language; its
characters, title lettering, and artwork are not copied. Keep enough open map
area to read room connections. The five floor themes already in
`iron_spire/data/biomes.json` can tint small accents while the shared HUD colors
stay stable.

Use a compact, legible sans-serif for stats and controls and a restrained
display face for biome and enemy names. Choose final font resources with the
Godot project; do not depend on a web font. If source artwork is pixel-based,
set nearest-neighbor texture filtering for those textures and test readable UI
text separately at the target viewport.

## Layout at 1280 × 720

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ Game mark            Floor / biome name                       run · seed · pause │
├──────────────────┬─────────────────────────────────────┬─────────────────────┤
│ Hero portrait     │                                     │ Signals & threats   │
│ Role / path       │       Dungeon viewport / map        │ Recent event feed   │
│ HP / MP           │       player and nearby rooms       │ Gold                 │
│ ATK / DEF / crit  │                                     │                     │
│ Gear / effects    │                                     │                     │
├──────────────────┴─────────────────────────────────────┴─────────────────────┤
│ Explore · Combat · Pack · Class Path         Move · Interact · context action │
└──────────────────────────────────────────────────────────────────────────────┘
```

- Keep the world view as the visual anchor. The map and nearby threats must
  remain readable around the player tile.
- Use three columns at desktop size: a narrow hero rail, a flexible dungeon
  viewport, and a narrow signals/event rail. Give the center column the largest
  share of horizontal space.
- Keep floor identity and pause access in the header. Put movement and current
  room actions within reach along the bottom edge.
- At narrower sizes, collapse the event rail first. Move the hero rail beneath
  the world view before shrinking the map cells below comfortable readability.
  All HUD panels should use containers, anchors, and safe margins rather than
  absolute pixel positioning.
- Overlays sit above a dimmed dungeon and keep a visible close/back control.
  Restore focus to the control that opened the overlay when it closes.

## Screen states and behavior

### Exploration

Show biome name and subtitle, mapped/unknown rooms, current position, room
content, player resources, selected class path, equipment, statuses, gold, and a
small feed of recent events. Fog or unknown rooms must be visually distinct
from cleared empty rooms. The map legend uses symbols and text as well as color.

The mockup shows the Cinder Smeltery, based on the current Floor 2 biome data.
Its map grid is a visual sample rather than a generated floor layout.

### Combat

Keep the floor visible under a focused combat panel. Show enemy name and type,
current/max health, and its next intent in plain text and an icon. Present
Attack, Skills, Item, Guard, and Flee as separate, clearly focusable actions.
The skill list shows each skill's MP cost and cooldown/availability. An
unavailable action explains why it cannot be chosen. Preserve the intent text
until the enemy acts; do not communicate intent through color alone.

### Context overlays

The native preview demonstrates inventory, class paths, and pause in one shared
overlay style. Shrine, shop, and crafting can reuse the same frame, spacing,
title placement, and close/back behavior when they are connected to the game.
In the class-path panel, show core paths as selectable from the appropriate
level and prestige paths as locked until their requirements are met. List every
unmet requirement in text.

## Input and focus

Keep existing player habits where practical:

| Action | Suggested input |
| --- | --- |
| Move | WASD or arrow keys; D-pad/left stick |
| Interact with current room | Enter or U; controller confirm |
| Inventory | I; controller shoulder/tab navigation |
| Class path | P |
| Crafting / quests / event log | C / Q / L |
| Save | V |
| Pause or close overlay | Esc / controller back |
| Combat actions | 1–5 when available, plus direct focus/controller selection |

The Godot-native preview uses 1 for exploration and 2 for combat; while in
combat, 1–5 emit Attack, Skills, Item, Guard, and Flee intents. I opens inventory,
P opens class paths, and Esc pauses or closes back to exploration. WASD/arrows and
Enter/U emit movement and interaction intents. C/Q/L/V emit crafting, quest,
event-log, and save intents for a future host controller. These inputs only emit
`action_requested`; they do not execute game actions. The HTML file remains an
optional visual reference only.

Every interactive control needs a visible keyboard/controller focus state and
an accessible name. Focus order follows the screen layout, then the action
dock. Do not require pointer hover to discover an action or requirement. Use
text/icon plus color for health warnings, hazards, and intent. Respect reduced
motion and avoid animation-only state changes.

## Suggested Godot scene composition

The native preview currently uses a full-screen `Control` root. It keeps world
rendering and interface rendering separate. The scene tree is:

```text
IronSpireUI (Control, full-rect anchors)
|-- Backdrop (ColorRect)
|-- SafeArea (MarginContainer)
|   |-- RootLayout (VBoxContainer)
|       |-- HeaderPanel (PanelContainer)
|       |-- MainColumns (HBoxContainer)
|       |   |-- HeroPanel (PanelContainer)
|       |   |-- WorldPanel (PanelContainer)
|       |   |   |-- MapGrid (GridContainer; cells populated from snapshot)
|       |   |-- EventPanel (PanelContainer)
|       |-- ActionDock (PanelContainer)
|       |-- FooterLabel (Label)
|-- OverlayLayer (Control, full-rect anchors)
    |-- Dimmer (ColorRect)
    |-- OverlayPanel (PanelContainer)
```

Use `Control` anchors and `Container` nodes for UI sizing. Keep the overlay layer
separate so it can share dimming, focus handling, and input rules. Use
`TextureRect`/`NinePatchRect` when final frame art exists; use `StyleBoxFlat`
during early implementation. Keep the map in the world layer or a dedicated
map control that receives a read-only map snapshot. Godot's [Control and
container guides](https://docs.godotengine.org/en/stable/tutorials/ui/index.html)
cover the layout model, and its [GUI skinning guide](https://docs.godotengine.org/en/stable/tutorials/ui/gui_skinning.html)
explains shared `Theme` resources and local overrides.
## Presentation data contract

The UI should receive a snapshot and emit player intents. It must not decide
damage, movement legality, rewards, class unlocks, or save behavior.

```text
RunSnapshot
  floor: number, maxFloors, biomeName, subtitle, favoredElement, seed
  map: width, height, cells[]
    cell: x, y, tileType, visited, cleared, playerHere, visibleContent
  player: name, role, level, xp, xpToNext, hp, maxHp, mp, maxMp,
          atk, defense, critChance, gold, equipment[], statuses[]
  selectedPaths[]: pathId, displayName, tier
  inventory[]: itemId, displayName, quantity, slotType, rarity, usable
  combat: active, turn, enemy, intent, actions[]
    enemy: name, element, hp, maxHp, isBoss
    intent: kind, displayText, targetHint
    action: id, displayName, available, reason, mpCost, cooldown
  classPaths[]: pathId, displayName, tier, selected, eligible,
                bonuses[], skillName, requirements[], unmetRequirements[]
  recentEvents[]: kind, message, payload, sequence
```

The current core already emits UI-neutral `GameEvent` records containing a
kind, message, and payload. Translate relevant events into toasts, the short
event feed, or animation cues. The snapshot remains authoritative for persistent
values; events are transient presentation feedback. UI actions should return
small intents such as `move(dx, dy)`, `interact`, `choose_combat_action(id)`,
`open_panel(name)`, `close_panel`, and `select_path(id)` to the game/controller
layer, which validates and applies them.

## Handoff acceptance checks

- At 1280×720, the dungeon remains dominant and each resource value is readable.
- Exploration, combat, inventory, and class paths have distinct and coherent
  states with working back/close behavior.
- Combat intent and disabled-action reasons are legible without relying on
  color alone.
- Class path cards show selected, eligible, and locked states with requirements.
- Keyboard and controller focus is visible and returns correctly after closing
  a panel.
- The layout adapts to a narrow viewport without clipping essential actions.
- The UI consumes snapshots/events and sends intents; gameplay rules remain in
  the core/controller layer.

