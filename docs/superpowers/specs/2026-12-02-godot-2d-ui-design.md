# Iron Spire 2D Interface Design

## Intent

Prepare a coherent 2D interface direction for a later Godot port of Chronicles of the Iron Spire. The current game is a Python terminal RPG with a procedural 7x7/8x8 dungeon grid, five industrial-fantasy biomes, turn-based combat, and UI-neutral GameEvent records. The Godot UI preview is a separate project and does not migrate the game logic.

## Chosen approach

Build a Godot-native UI preview from Control nodes in a .tscn scene, style it with a shared .tres Theme, and use GDScript for screen state and emitted intents. Keep the HTML/CSS mockup as an optional browser reference only. This follows the selected future Godot design and handoff scope while leaving Python gameplay rules untouched.

Other approaches considered:

- Polish the current terminal UI with richer ASCII and color. This would help the Python version, but would not establish the 2D screen composition requested for a later Godot port.
- Port the full game to Godot now. That would expand this UI slice into a complete game port before the Python game is finished.

## Goals

- Give the game a distinctive 2D industrial-fantasy look grounded in its foundry, smeltery, cryo-vault, umbral-sanctum, and Omega Core settings.
- Make the dungeon grid and the player's next useful action easy to read.
- Carry current gameplay information into the interface: floor and biome, player resources, class paths, room content, enemy intent, actions, and recent events.
- Provide a Godot-native preview and implementation handoff without changing Python gameplay, balance, data, or saves.

## Screen scope

The native preview targets one 16:9 desktop game screen with these states:

1. Exploration: the top-down dungeon occupies the central panel. The header names the floor and biome. A side panel shows hero level, class path, HP, MP, ATK, DEF, gold, and active effects. The bottom dock shows movement, interaction, inventory, class paths, and pause. A small feed displays recent room and reward events.
2. Combat: keep the dungeon scene visible beneath a focused panel. Show enemy name, health, telegraphed intent, player resources, and clear Attack, Skills, Item, Guard, and Flee actions.
3. Context and pause: inventory, class paths, and pause open consistent overlays with an obvious close/back action. Shrine, shop, and crafting can follow the same pattern when connected to the finished game.

The target presentation is 1280x720. Use anchors and containers rather than fixed layout coordinates. Keep the dungeon viewport prominent, and keep HUD panels clear of the player tile and nearby threats.

## Visual direction

- Mood: worn, dangerous, mechanical, and quietly arcane.
- World art: top-down pixel-art tiles with iron framing, rust, furnace glow, frost haze, shadow shapes, and arc conduits. Use the five existing biome names and favored elements as the visual theme source.
- Palette: midnight backdrop #131120, inset slate #22263A, blue-gray stone #7E8BA7 with pale bevels #C5CFE0, worn wood #AC815E, brass #C2A067, parchment #EFE7D8, focus blue #63B5D8, and health/danger red #D94D49.
- Type: compact, highly legible sans-serif for stats and controls; restrained display text for floor names and major enemy titles. Keep labels readable at 720p and support UI scaling.
- Panels: use original nine-slice blue-gray pixel-stone frames around dark inset surfaces; use a wood-grain button texture for actions and square pixel tiles for the map. Keep corners hard, borders layered, and focus states bright. The supplied roguelike image is a style reference only; do not reuse its characters, title, or asset pixels.
- Hierarchy: the player and current room remain the focal point. Enemy intent uses danger color plus text/icon, never color alone. Primary actions have stronger contrast and larger targets than secondary information.

## Navigation and states

- Keyboard: WASD or arrows move; Enter/U interact; I opens inventory; P opens class paths; C/Q/L/V emit crafting, quest, event-log, and save intents; Esc opens or closes pause. During combat, 1-5 select actions.
- Controller: D-pad/left stick moves; confirm interacts; focus moves between controls; face buttons can select combat actions when connected by the host game.
- Focus is visible on selectable controls. Closing an overlay returns focus to the control that opened it.
- Disabled actions explain why they are unavailable, such as insufficient MP or unmet prestige requirements. Enemy intent remains visible until the enemy acts.
- The preview emits intents only. The host game/controller validates and applies them.

## Future UI data contract

The Godot presentation layer should receive a frame-ready snapshot with:

- floor number, biome name/theme, grid cells and their visible/cleared states, player coordinates, and current room kind;
- hero name, level, role, selected core/prestige paths, current/max HP and MP, ATK/DEF, gold, equipment, and active statuses;
- combat state, enemy name/element/HP, telegraphed intent, known skills with cost/cooldown, and available action flags;
- class-path options with selected/eligible state and unmet requirements;
- recent GameEvent values for presentation as a feed, toast, or animation cue.

Input actions should be sent back as small intents such as move, interact, choose combat action, open/close panel, and select path. The Godot view should not own combat rules or progression checks. No Python-to-Godot bridge is included.

## Accessibility and scope limits

- Keep body text and controls readable at 1280x720; support UI scaling.
- Pair state colors with labels/icons and provide clear keyboard/controller focus.
- Keep all important information available without pointer hover or animation-only feedback.
- Keep Python gameplay, balance, data, and save format unchanged.
- Use local demo values in the Godot preview. Do not add a Python bridge or treat the HTML reference as runtime UI.

## Deliverables

- A separate Godot-native preview under godot_ui/ with a .tscn screen, a .tres Theme, and GDScript view/input handling.
- A Godot-oriented screen and interaction handoff based on the approved layout and data contract.
- The self-contained HTML/CSS mockup as an optional visual reference only.
