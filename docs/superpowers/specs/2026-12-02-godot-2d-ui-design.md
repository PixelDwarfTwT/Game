# Iron Spire 2D Interface Design

## Intent

Prepare a coherent 2D interface direction for a later Godot port of Chronicles
of the Iron Spire. The current game is a Python terminal RPG with a procedural
7x7/8x8 dungeon grid, five industrial-fantasy biomes, turn-based combat, and
UI-neutral `GameEvent` records. There is no Godot project yet.

## Chosen approach

Create a visual screen mockup and a developer handoff for the future Godot UI.
The handoff will describe the HUD, combat state, navigation, visual tokens,
accessibility, and a view-data contract that can be produced from current game
state and events. This follows the selected “Future Godot 2D design + handoff”
scope and avoids introducing a second runtime before the Godot project exists.

Other approaches considered:

- Polish the current terminal UI with richer ASCII and color. This would help
  the Python version, but would not define the 2D screen composition the user
  asked to prepare for.
- Create Godot scenes now. There is no Godot project, scene structure, or asset
  pipeline in the workspace; establishing those would expand the task beyond
  the requested later port.

## Goals

- Give the game a distinctive 2D industrial-fantasy look grounded in its
  existing foundry, smeltery, cryo-vault, umbral-sanctum, and Omega Core
  settings.
- Make the dungeon grid and the player's next useful action easy to read.
- Carry current gameplay information into the new interface: floor/biome,
  player resources, class paths, room content, enemy intent, actions, and
  recent events.
- Provide enough layout and behavior detail for a future Godot implementation
  without changing the Python game or creating Godot scenes now.

## Screen scope

The main deliverable is one 16:9 desktop game-screen mockup with these states:

1. **Exploration:** the top-down dungeon occupies the central canvas. A compact
   header names the floor and biome. A side rail shows hero level, class path,
   HP, MP, ATK, DEF, gold, and active effects. A bottom dock shows movement,
   interaction, inventory, class path, and menu controls. A small event feed
   displays recent room and reward events.
2. **Combat:** keep the dungeon scene as the backdrop and raise a focused
   combat panel. Show the enemy name, health, telegraphed intent, player
   resources, and a clear row of Attack, Skills, Item, Guard, and Flee actions.
   Skills expand into a selectable list with MP cost and cooldown.
3. **Context panels:** inventory, class paths, shrine, shop, and crafting open
   as readable overlays over the dungeon. They keep the same panel style and
   always provide an obvious close/back action.

The mockup targets a 1280x720 presentation and scales via anchored margins and
container layout rather than fixed coordinates. The dungeon viewport remains
the visual focus; HUD panels use a stable safe-area margin and do not cover the
player tile or nearby threats.

## Visual direction

- **Mood:** worn, dangerous, mechanical, and quietly arcane.
- **World art:** original top-down pixel-art tiles with iron framing, rust,
  furnace glow, frost haze, shadow shapes, and arc conduits. Use the current
  five biome names and favored elements as the visual theme source.
- **Palette:** deep iron charcoal `#10161B`, raised slate `#202A30`, oxidized
  rust `#8B4D36`, aged brass `#C2A067`, readable parchment `#E9E0D0`, arc teal
  `#69C6C2`, and danger red `#D75A4A`.
- **Type:** a compact, highly legible sans for stats and controls; a restrained
  display face for floor names and major enemy titles. Keep labels readable at
  720p and support UI scaling.
- **Panels:** dark opaque surfaces with thin brass/rust borders, squared or
  lightly clipped corners, clear separators, and small controlled glows for
  focus and important actions. Avoid glass effects and large decorative
  gradients that obscure the map.
- **Hierarchy:** the player and current room remain the focal point. Enemy
  intent uses danger color plus text/icon, never color alone. Primary actions
  have stronger contrast and larger hit areas than secondary information.

## Navigation and states

- Keyboard: WASD or arrows move; Enter/Space interacts; `I` opens inventory;
  `P` opens class paths; `Esc` opens the pause panel. Combat actions remain
  available through visible controls and optional number shortcuts.
- Controller: D-pad/left stick moves; confirm interacts; shoulder/tab controls
  move between menu sections; face buttons choose combat actions.
- Focus is visible on every selectable control. Closing a context panel returns
  focus to the control that opened it.
- Disabled actions state why they are unavailable, such as insufficient MP or
  unmet prestige requirements. Enemy intent remains visible until the enemy
  acts.

## Future UI data contract

The Godot presentation layer should receive a frame-ready snapshot with:

- floor number, biome name/theme, grid cells and their visible/cleared states,
  player coordinates, and current room kind;
- hero name, level, role, selected core/prestige paths, HP/MP current and max,
  ATK/DEF, gold, equipment summary, and active statuses;
- combat state, enemy name/element/HP, telegraphed intent, known skills with
  cost/cooldown, and available action flags;
- class-path options with selected/eligible state and unmet requirements;
- recent `GameEvent` values for presentation as a feed, toast, or animation cue.

Input actions should be sent back as small commands (move, interact, choose
combat action, open/close panel, select path). The Godot view should not own
combat rules or progression checks. This is a handoff contract; it does not
require a Python-to-Godot bridge in this task.

## Accessibility and non-goals

- Keep body text and controls readable at a 1280x720 viewport; support UI scale.
- Pair state colors with labels/icons; provide clear keyboard/controller focus.
- Keep the full information available to keyboard navigation and avoid
  animation-only feedback.
- Do not modify the current terminal interface, gameplay, balance, data model,
  or save format. Do not create a Godot project, scenes, or art assets in this
  design slice.

## Deliverables after design approval

- A self-contained HTML/CSS visual mockup that can be opened independently.
- A Godot-oriented screen and interaction handoff based on the layout and data
  contract above.
