# Class and Subclass Progression Implementation Plan

> **For agentic workers:** This plan is executed natively in this session, task by task. Steps use checkbox syntax for progress tracking.

**Goal:** Add Paladin, Ranger, and Warlock, and implement the approved data-driven core and prestige subclass paths for all six classes.

**Architecture:** Store class paths, requirements, starter weapons, and skills in the existing JSON catalogs. Extend `Player` with selected path state and persistent run counters; let shared combat and `GameState` logic apply passives, track requirements, and validate path choices. Add the choice and tithe interactions to the existing CLI.

**Tech Stack:** Python, standard library, JSON catalogs, terminal CLI.

**Spec:** `docs/superpowers/specs/2026-12-02-class-subclass-progression-design.md`

## Global Constraints

- Use the closest existing starter profile for new class stats and growth: Paladin copies Warrior, Ranger copies Rogue, and Warlock copies Mage.
- The game has five floors, chance-based critical hits, and no d20 hit checks; implement each `+2 d20` as `+10%` crit chance.
- Keep existing skill data for Sundering Cleave, Juggernaut Slam, Meteor Swarm, Arcane Nova, Eviscerate, and Shadow Flurry; grant them through the selected core path.
- Use current `Skill` fields and established damage/cost/cooldown ranges for new skills; do not add area targeting or a new hit/miss system.
- Keep old saves loadable with optional defaults for new path and counter fields; retain saved skills and stats.
- Dawnbringer's 100G Tithe is one shrine payment. Abyssal Overlord's 100G Pact is charged when that prestige path is selected.
- Keep prestige paths skill-only; do not add unspecified prestige passives.
- Do not add automated tests or run test commands as part of this change unless the user asks for testing or verification.
- Keep the current shop stock curated; new starter weapons are not added to merchant stock.

## Review Focus

- Older saves missing path fields still load with their original stats and skills. Review in Task 2.
- A path cannot be selected for another class or chosen twice. Review in Task 4.
- Prestige thresholds use current effective stats and the correct run totals, including current floor for floor 3 requirements. Review in Task 4.
- Core bonuses stack with gear and apply once; selecting a max HP/MP bonus does not lose the matching current resource. Review in Tasks 2 and 4.
- Low health damage, combo damage, lifesteal, on-kill MP, and Guard healing apply in their intended combat cases. Review in Task 3.

---

### Task 1: Define six classes, subclass data, skills, and starter weapons

**Files:**
- Modify: `iron_spire/data/classes.json`
- Modify: `iron_spire/data/skills.json`
- Modify: `iron_spire/data/items.json`

**Interfaces:**
- Produces class records with `core_subclasses` and `prestige_subclasses` arrays. Each path has a stable `id`, exact display `name`, `skill_id`, `bonuses` for core paths, and a `requirements` object for prestige paths.
- Core bonus keys are `atk_bonus`, `def_bonus`, `hp_bonus`, `mp_bonus`, `crit_bonus`, `combo_bonus`, `lifesteal_pct`, `mp_on_kill`, `low_hp_damage_pct`, and `guard_heal_hp`; store percentage bonuses as fractions (for example, `0.15` for 15%).
- Prestige requirement keys: `level`, `bosses_slain`, `enemies_slain`, `combos_completed`, `crafted_count`, `atk`, `defense`, `crit_chance`, `max_mp`, `floor`, `relic_count`, `shrines_used`, `shrine_tithe_paid`, and `gold_cost` where required.
- Keep role IDs `paladin`, `ranger`, `warlock`; path IDs use the lowercase snake-case form of each exact path name (for example, `oath_of_vengeance`, `warlord_titan`, and `soulreaver_archon`).
- Produces skill IDs used by Tasks 2–5 and item IDs `iron_warhammer`, `hunters_shortbow`, and `pact_grimoire`.

- [x] Add Paladin, Ranger, and Warlock class rows using the approved copied stats/growth, requested starter skills and weapons, and Traveler Tunic.
- [x] Add both core and both prestige path records to each class, preserving the exact names, bonuses, ability IDs, and thresholds from the approved design.
- [x] Remove unconditional level 3/5 unlock records from Warrior, Mage, and Rogue so new runs gain those branch skills only by choosing a path.
- [x] Add the 9 requested new starter skills and all new core/prestige skill records, reusing the six existing signature skills without duplicate IDs.
- [x] Add the three common starter weapons with their approved analog stats and starter-tier prices; leave curated shop stock unchanged.
- [x] Review the catalog diff for every requested class, path name, requirement, bonus, skill link, and weapon entry.

### Task 2: Add path bonuses and save-compatible player state

**Files:**
- Modify: `iron_spire/core/entities.py`

**Interfaces:**
- `Player.core_subclass_id: Optional[str]`
- `Player.prestige_subclass_id: Optional[str]`
- `Player.combos_completed`, `Player.crafted_count`, `Player.shrines_used`, `Player.shrine_gold_paid`, and `Player.shrine_tithe_paid` as persistent run fields.
- `Player.class_bonus(key: str) -> float` reads the selected core path's data bonus and returns zero when there is no matching bonus.

- [x] Initialize new path and counter fields without changing existing starter stats or skills.
- [x] Add `class_bonus` and include its ATK, DEF, max HP, max MP, crit, and damage-related bonuses in the matching effective-stat properties.
- [x] Serialize all selected path IDs and counters in `Player.to_dict`; load them with safe defaults in `Player.from_dict` while retaining saved values and skill IDs.
- [x] Remove automatic class skill granting from `gain_xp`; retain level growth and level-up events.
- [x] Review save/load code paths for absent fields and ensure path bonuses are derived from IDs rather than written into base stats.

### Task 3: Apply subclass combat effects and record combat progress

**Files:**
- Modify: `iron_spire/core/combat.py`
- Modify: `iron_spire/core/entities.py`

**Interfaces:**
- `Player` exposes selected bonus values through `class_bonus`; combat consumes the same helper for passives and existing relic values.
- `Player.combos_completed` increments once for each successful player elemental combo.

- [x] Apply Berserker's 15% bonus to player damage while current HP is below half maximum, for basic attacks and skills.
- [x] Apply core crit and combo bonuses, and combine class lifesteal and MP-on-kill with existing relic effects.
- [x] Heal the class Guard bonus when the player uses Defend, preserving current damage reduction and MP recovery.
- [x] Increment `combos_completed` only when `_apply_elemental_combo` successfully triggers for the player.
- [x] Review the basic-attack, skill, combo, victory, and Defend paths for each passive without changing enemy behavior.

### Task 4: Track crafting/shrine progress and validate path choices

**Files:**
- Modify: `iron_spire/core/economy.py`
- Modify: `iron_spire/core/game_state.py`
- Modify: `iron_spire/core/entities.py`

**Interfaces:**
- `GameState.get_class_path_status(peer_id: int = 1) -> List[Dict[str, Any]]` returns each applicable path with `tier`, `id`, `name`, `skill_id`, `selected`, `eligible`, `unmet_requirements`, and optional `gold_cost`.
- `GameState.select_core_subclass(subclass_id: str, peer_id: int = 1) -> List[GameEvent]` selects the eligible level 3 path, grants its skill, and applies its one-time HP/MP restoration.
- `GameState.select_prestige_subclass(subclass_id: str, peer_id: int = 1) -> List[GameEvent]` validates all gates, charges the Abyssal pact when selected, and grants the prestige skill.
- `GameState.pay_dawnbringer_tithe(room: Room, peer_id: int = 1) -> List[GameEvent]` charges 100G once at a shrine and marks the tithe.

- [x] Increment `crafted_count` only after a successful craft; count one per crafted result.
- [x] Increment `shrines_used` and `shrine_gold_paid` when a paid blessing is taken; add a one-time 100G Tithe action and record its payment.
- [x] Validate that the Tithe is paid at a shrine room, only once per run, and only when the player has 100G; consume the room after payment.
- [x] Implement requirement evaluation against the selected player's effective stats, run counters, relic count, and current floor; return clear unmet requirement descriptions.
- [x] Enforce one core and one prestige choice, class ownership, level thresholds, eligibility, and payment without partially mutating player state on failure.
- [x] Grant the chosen skill once. For a core path, apply permanent stat bonuses through the selected-path bonus data and raise current HP/MP by matching flat max bonuses once.
- [x] Review exact thresholds and all failure paths, including insufficient gold, already-paid tithe, locked path, wrong-class path, and legacy player with no core path.

### Task 5: Expose class paths and the new choices in the CLI

**Files:**
- Modify: `iron_spire/ui/cli.py`

**Interfaces:**
- Add a `[P] Class Path` main-loop command that consumes the `GameState` APIs from Task 4.
- Add the 100G Tithe choice to the existing shrine menu.

- [x] Make starting class prompt text and numeric range reflect all class catalog entries.
- [x] Add the Class Path menu showing chosen paths, available choices, skill names, passive bonuses, and unmet prestige requirements.
- [x] Route selections through `GameState` and render returned events; allow leaving the menu without making a choice.
- [x] Display selected core and prestige path in the status strip and inventory/build view.
- [x] Add the 100G shrine Tithe interaction with current gold and already-paid state shown, while preserving existing blessing choices.
- [x] Review menu navigation at levels below 3, after core selection, with locked prestige paths, and with eligible choices.

## Execution note

Implement natively in this session because the user asked for direct implementation and no delegated execution. The repo has no existing test directory. The current task instructions exclude adding or running tests unless asked; keep progress reviewable through the focused file changes and code review.
