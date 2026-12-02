# Class and subclass progression design

## Intent

Expand the CLI RPG from three starting classes to six and add the requested
level 3 core subclasses and level 5/6 prestige paths. A run should let the
player choose a path, earn its passive bonuses and skills, and see exactly
which prestige requirements remain.

## Goals and boundaries

- Keep class, subclass, ability, and requirement definitions in the existing
  JSON catalogs where practical.
- Keep existing Warrior, Mage, and Rogue starter stats, growth, and starting
  skills. Add Paladin, Ranger, and Warlock by copying the agreed closest class
  presets: Paladin copies Warrior, Ranger copies Rogue, Warlock copies Mage.
- Add Iron Warhammer, Hunter's Shortbow, and Pact Grimoire as common starting
  weapons. Use the corresponding existing starter weapon's stats: +5 ATK for
  the hammer and shortbow; +4 ATK and +15 MP for the grimoire. Keep the
  existing Traveler Tunic as starter armor for all six classes.
- At level 3, let each player choose one of their class's two core subclasses.
  The chosen subclass grants its listed passive and active skill. A separate
  path menu remains available later so the choice is not missed during a
  level-up.
- Let a player choose one of their class's prestige subclasses once its level
  and run requirements are met. Prestige choice adds its named skill and
  keeps the core subclass. The path menu shows unmet requirements.
- Persist chosen paths and requirement counters in saves. Older saves default
  to no chosen subclass and zero new counters, while retaining their saved
  skills and stats.
- Do not add prestige passive stats where the request names only a prestige
  skill and requirements.

## Approaches

- **Data-driven paths with shared mechanics (chosen):** describe paths,
  bonuses, requirements, and skill IDs in JSON, then resolve common bonuses,
  progress counters, and choices in the existing player/combat/game-state
  layers. This follows the current class, skill, item, and relic catalogs.
- **Role-specific Python branches:** encode each class and requirement in
  conditionals. This is direct for six classes but makes later balance edits
  and additions harder to audit.
- **Catalog-only additions:** add names and starter skills without applying
  passives, unlock requirements, or choices. This would not implement the
  requested subclass progression, so it is out of scope.

## Class and path content

| Class | Starter skills and weapon | Level 3 core choices | Prestige choices |
| --- | --- | --- | --- |
| Warrior | Power Strike, Iron Wall, Second Wind; Rusty Blade | Berserker: +6 ATK, +5% crit, +15% damage below half HP, Sundering Cleave. Bastion: +6 DEF, +30 HP, Guard heals +12 HP, Juggernaut Slam. | Warlord Titan, level 5, 1 boss, 28 ATK: Titan Cataclysm. Ironclad Dreadnought, level 6, 2 bosses, 20 DEF, 1 relic: Aegis Shatter. |
| Mage | Fireball, Frost Lance, Thunder Arc; Apprentice Staff | Pyromancer: +5 ATK, +15 max MP, +25% combo damage, Meteor Swarm. Cryomancer: +25 max MP, +4 DEF, +10 MP per kill, Arcane Nova. | Astral Archmage, level 5, 2 combos, 115 max MP: Astral Singularity. Chronomancer, level 6, 2 bosses, 1 shrine, 1 relic: Temporal Rift. |
| Rogue | Venom Slash, Shadow Step, Power Strike; Rusty Blade | Assassin: +5 ATK, +10% crit, Eviscerate. Shadowdancer: +4 ATK, +8% lifesteal, +2 d20, Shadow Flurry. | Nightblade Phantom, level 5, 30% crit, 8 kills, floor 3: Phantom Execution. Master Artificer, level 6, 2 bosses, 2 crafted items, floor 3: Alchemical Barrage. |
| Paladin | Radiant Smite, Lay on Hands, Divine Aegis; Iron Warhammer | Oath of Vengeance: +6 ATK, +8% crit, Judgment Blade. Oath of Devotion: +5 DEF, +30 HP, +15 max MP, Guard heals +10 HP, Consecrated Aura. | Dawnbringer Exemplar, level 5, 1 boss, 1 shrine, 100G shrine tithe: Solar Reckoning. Celestial Templar, level 6, 2 bosses, 22 DEF, 1 relic: Seraphic Bastion. |
| Ranger | Hunter's Mark, Frost Arrow, Storm Volley; Hunter's Shortbow | Gloomstalker: +5 ATK, +9% crit, +2 d20, Umbral Ambush. Stormstrider: +4 ATK, +20 max MP, +30% combo damage, Tempest Barrage. | Apex Deadeye, level 5, 10 kills, 26 ATK, floor 3: Piercing Starfall. Primal Warden, level 6, 2 combos, 2 bosses, 1 relic: Cataclysm Arrow. |
| Warlock | Eldritch Blast, Hellish Hex, Dark Pact; Pact Grimoire | Fiend Pact: +5 ATK, +15 max MP, +10% lifesteal, Hellfire Chain. Hexblade: +6 ATK, +4 DEF, +8% crit, Cursed Cleave. | Abyssal Overlord, level 5, 1 boss, 95 max MP, 100G pact: Abyssal Collapse. Soulreaver Archon, level 6, 2 bosses, 2 combos, 1 relic: Soul Harvest. |

## Rules and implementation calls

- The three existing classes' unconditional level 3/5 skill unlocks will be
  replaced for new runs by the level 3 path choice and the eligible prestige
  choice. This avoids giving both branches' signature abilities automatically.
  Already-saved skill IDs remain intact. Core and prestige signature skills
  are granted on path selection.
- Track successful elemental combos, crafted items, shrine uses, shrine gold
  paid, and the existing kill/boss/relic counters. A shrine use means paying
  for a blessing; merely visiting the room does not count.
- Dawnbringer's 100G Tithe is a single 100G offering at a shrine, exposed as a
  shrine menu option and persisted once paid. It does not grant a separate
  stat blessing. Abyssal Overlord's 100G Pact is paid when that prestige path
  is selected.
- Interpret each “+2 d20” as +10 percentage points of crit chance: the current
  combat system has probability-based critical hits but no d20 attack rolls.
  This avoids adding hit/miss rules to every class.
- Add class passives to the same effective-stat and damage flow already used
  for equipment and relics. Guard healing applies when the player uses the
  existing Defend action, in addition to its current damage reduction and MP
  recovery. Flat max HP/MP bonuses also restore the same amount immediately
  when the core path is selected, capped at the new maximum.
- Reuse existing data definitions for the six named skills that already
  exist (Sundering Cleave, Juggernaut Slam, Meteor Swarm, Arcane Nova,
  Eviscerate, and Shadow Flurry). Define the remaining named skills using the
  current `Skill` schema and tune them within the existing skill damage,
  cost, and cooldown range. Prestige skills grant no extra passive stats.
- Store new class weapon entries in the item catalog as common weapons priced
  like existing starter gear. They are starter equipment; the existing shop
  stock stays curated and unchanged.
- Add a `[P] Class Path` command in the main CLI loop, show the chosen paths
  in the status/inventory view, and make new-class selection accept all six
  classes dynamically.

## Constraints

- The game currently has five floors, probability-based critical hits, and no
  general d20 or hit-check system. Prestige floor requirements use the
  character's current floor; the other counters are run totals.
- Existing combat and persistence are UI-agnostic behind `Player`,
  `CombatSession`, `GameState`, and `SaveManager`; the CLI remains the only
  user interface in scope.
- Keep save compatibility by making missing subclass and counter fields
  optional on load.

## Builder decisions

- Select numeric power/cost/cooldown values and descriptions for the new
  signature skills, keeping the effects legible and comparable with current
  skills. Use existing element/status behavior unless a small shared skill
  field is required for an ability such as an area strike or armor bypass.
- Design the CLI path screen to present available choices and readable unmet
  requirements without blocking movement or combat.
- Keep the work to catalogs, player/combat/progression/save behavior, and the
  existing CLI. No new dependencies or UI framework.
