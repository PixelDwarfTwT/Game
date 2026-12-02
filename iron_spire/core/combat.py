"""UI-agnostic turn-based combat state machine emitting structured GameEvents."""

from __future__ import annotations

import random
from typing import List, Optional

from core.config import ActionFailedError, Element, EventLogger, InventoryFullError
from core.data_loader import GameData
from core.entities import Enemy, Entity, Player
from core.models import GameEvent, Skill


class CombatSession:
    """Processes one player command at a time and returns events for any UI."""

    def __init__(
        self,
        player: Player,
        enemy: Enemy,
        data: GameData,
        logger: EventLogger,
        rng: random.Random,
    ) -> None:
        self.player = player
        self.enemy = enemy
        self.data = data
        self.logger = logger
        self.rng = rng
        self.turn = 1
        self.outcome: str = "active"  # "active", "victory", "fled", "defeat"

    def start(self) -> List[GameEvent]:
        self.enemy.plan_next_action(self.rng)
        self.logger.record(f"Combat started vs {self.enemy.name}")
        return [
            GameEvent(
                "combat_start",
                f"A wild {self.enemy.name} ({self.enemy.element.value}) blocks your path!",
                {"enemy_name": self.enemy.name, "is_boss": self.enemy.is_boss, "element": self.enemy.element.value},
            )
        ]

    def submit_action(
        self,
        action: str,
        skill_id: Optional[str] = None,
        item_id: Optional[str] = None,
    ) -> List[GameEvent]:
        """Execute a full combat turn for the given player command."""
        if self.outcome != "active":
            raise ActionFailedError("Combat has already ended.")

        events: List[GameEvent] = []

        # Validate inputs before mutating turn state
        if action == "skill":
            if not skill_id or skill_id not in self.player.skill_ids or skill_id not in self.data.skills:
                raise ActionFailedError("You do not know that skill.")
            sk = self.data.skills[skill_id]
            if self.player.cooldowns.get(skill_id, 0) > 0:
                raise ActionFailedError("That skill is still on cooldown!")
            if self.player.mp < sk.mp_cost:
                raise ActionFailedError("Not enough MP!")
        elif action == "item":
            self.player.validate_consumable(item_id or "")
        elif action == "flee":
            if self.enemy.is_boss:
                raise ActionFailedError("You cannot flee from a Floor Boss!")
        elif action not in ("attack", "defend"):
            raise ActionFailedError(f"Unsupported combat action: {action}")

        # Start of player turn
        self.player.defending = False
        events.extend(self.player.tick_statuses())
        if not self.player.is_alive:
            return self._finish_combat(events, "defeat")

        # Execute player action
        if action == "attack":
            events.extend(self._execute_basic_attack(self.player, self.enemy))
        elif action == "skill":
            assert skill_id is not None
            skill = self.data.skills[skill_id]
            self.player.mp -= skill.mp_cost
            if skill.cooldown > 0:
                self.player.cooldowns[skill.skill_id] = skill.cooldown + 1
            events.extend(self._resolve_skill(self.player, self.enemy, skill))
        elif action == "item":
            assert item_id is not None
            chosen, healed_hp, healed_mp = self.player.use_consumable(item_id)
            parts: List[str] = []
            if healed_hp > 0:
                parts.append(f"{healed_hp} HP")
            if healed_mp > 0:
                parts.append(f"{healed_mp} MP")
            kind = "item_heal" if healed_hp > 0 else "item_mp"
            events.append(GameEvent(kind, f"Used {chosen.name} and recovered {' and '.join(parts)}!"))
        elif action == "defend":
            self.player.defending = True
            mp_back = self.player.restore_mp(6)
            events.append(
                GameEvent("defend", f"You brace for impact (-35% incoming damage, +{mp_back} MP).")
            )
            guard_heal = int(self.player.class_bonus("guard_heal_hp"))
            healed = self.player.heal(guard_heal) if guard_heal > 0 else 0
            if healed > 0:
                events.append(GameEvent("heal", f"  Your subclass Guard restores {healed} HP!"))
        elif action == "flee":
            if self.rng.random() < 0.65:
                events.append(GameEvent("fled", "You slipped away into the shadows!"))
                return self._finish_combat(events, "fled")
            events.append(GameEvent("flee_failed", "Escape failed! The enemy cuts off your retreat!"))

        if not self.enemy.is_alive:
            return self._finish_combat(events, "victory")

        # Enemy turn
        self.enemy.defending = False
        events.extend(self.enemy.tick_statuses())
        if not self.enemy.is_alive:
            return self._finish_combat(events, "victory")

        events.extend(self._enemy_turn())
        self.player.tick_cooldowns()
        self.turn += 1

        if not self.player.is_alive:
            return self._finish_combat(events, "defeat")

        self.enemy.plan_next_action(self.rng)
        return events

    def _finish_combat(self, events: List[GameEvent], outcome: str) -> List[GameEvent]:
        self.outcome = outcome
        self.player.defending = False
        self.player.statuses.clear()
        self.player.cooldowns.clear()
        if outcome == "victory":
            events.extend(self._apply_victory_rewards())
        return events

    def _enemy_turn(self) -> List[GameEvent]:
        action, skill = self.enemy.next_intent or self.enemy.choose_action(self.rng)
        self.enemy.next_intent = None
        if action == "defend":
            self.enemy.defending = True
            return [GameEvent("enemy_defend", f"{self.enemy.name} raises its guard (-35% incoming damage)!")]
        if action == "skill" and skill is not None and self.enemy.mp >= skill.mp_cost:
            self.enemy.mp -= skill.mp_cost
            return self._resolve_skill(self.enemy, self.player, skill)
        return self._execute_basic_attack(self.enemy, self.player)

    def _execute_basic_attack(self, attacker: Entity, defender: Entity) -> List[GameEvent]:
        events: List[GameEvent] = []
        raw = int(attacker.atk * self.rng.uniform(0.9, 1.12) * self._outgoing_damage_multiplier(attacker))
        is_crit = self.rng.random() < attacker.crit_chance
        if is_crit:
            raw = int(raw * 1.65)
        elem = attacker.attack_element()
        dmg, mult = defender.take_damage(raw, elem, self.data.element_chart)

        crit_txt = " CRITICAL!" if is_crit else ""
        eff_txt = self._element_label(mult)
        events.append(
            GameEvent(
                "attack",
                f"{attacker.name} strikes {defender.name} for {dmg} damage!{crit_txt}{eff_txt}",
                {"attacker": attacker.name, "defender": defender.name, "damage": dmg, "crit": is_crit, "mult": mult},
            )
        )
        combo_dmg, combo_events = self._apply_elemental_combo(attacker, defender, elem, dmg)
        events.extend(combo_events)
        events.extend(self._apply_lifesteal(attacker, dmg + combo_dmg))
        return events

    def _resolve_skill(self, caster: Entity, target: Entity, skill: Skill) -> List[GameEvent]:
        events: List[GameEvent] = [
            GameEvent("skill_cast", f"{caster.name} casts {skill.name}!", {"caster": caster.name, "skill": skill.name})
        ]
        if skill.heal_amount > 0:
            healed = caster.heal(skill.heal_amount)
            if healed > 0:
                events.append(GameEvent("heal", f"  {caster.name} restores {healed} HP!"))

        if skill.power_multiplier > 0:
            raw = int(
                caster.atk
                * skill.power_multiplier
                * self.rng.uniform(0.95, 1.1)
                * self._outgoing_damage_multiplier(caster)
            )
            dmg, mult = target.take_damage(raw, skill.element, self.data.element_chart)
            eff_txt = self._element_label(mult)
            events.append(
                GameEvent(
                    "skill_damage",
                    f"  Deals {dmg} {skill.element.value} damage!{eff_txt}",
                    {"damage": dmg, "element": skill.element.value, "mult": mult},
                )
            )
            combo_dmg, combo_events = self._apply_elemental_combo(caster, target, skill.element, dmg)
            events.extend(combo_events)
            events.extend(self._apply_lifesteal(caster, dmg + combo_dmg))

        if skill.status_effect and self.rng.random() < skill.status_chance:
            if skill.self_buff:
                if caster.is_alive:
                    caster.apply_status(skill.status_effect)
                    events.append(GameEvent("buff", f"  {caster.name} gains {skill.status_effect.name}!"))
            elif target.is_alive:
                target.apply_status(skill.status_effect)
                events.append(
                    GameEvent("status_apply", f"  {target.name} is afflicted with {skill.status_effect.name}!")
                )
        return events

    def _apply_elemental_combo(
        self,
        caster: Entity,
        target: Entity,
        element: Element,
        base_dmg: int,
    ) -> tuple[int, List[GameEvent]]:
        if not target.is_alive:
            return 0, []
        for status in list(target.statuses):
            combo = self.data.elemental_combos.get((element, status.name))
            if not combo:
                continue
            player_combo_bonus = caster.class_bonus("combo_bonus") if isinstance(caster, Player) else 0.0
            relic_combo_bonus = caster.relic_stat("combo_bonus") if isinstance(caster, Player) else 0.0
            combo_mult = 1.0 + player_combo_bonus + relic_combo_bonus
            bonus_dmg = max(4, int(round(base_dmg * combo.bonus_mult * combo_mult)))
            if status.name == "Poison" and combo.name == "Venom Detonation":
                bonus_dmg += status.damage_per_turn * status.duration

            target.hp = max(0, target.hp - bonus_dmg)
            if combo.consume:
                target.statuses.remove(status)
            if combo.extend_poison:
                status.duration += combo.extend_poison
            if combo.apply_status and target.is_alive:
                target.apply_status(combo.apply_status)
            if isinstance(caster, Player):
                caster.combos_completed += 1
            combo_events: List[GameEvent] = [
                GameEvent(
                    "combo",
                    f"  >> ELEMENTAL COMBO: {combo.name}! +{bonus_dmg} bonus damage! {combo.note}",
                    {"combo": combo.name, "bonus_damage": bonus_dmg},
                )
            ]
            if combo.mp_refund:
                caster.restore_mp(combo.mp_refund)
            if isinstance(caster, Player):
                combo_mp = int(caster.relic_stat("combo_mp_restore"))
                if combo_mp > 0:
                    restored = caster.restore_mp(combo_mp)
                    if restored > 0:
                        combo_events.append(
                            GameEvent("relic_mp", f"  Relic surge restores +{restored} MP!")
                        )
            return bonus_dmg, combo_events
        return 0, []

    @staticmethod
    def _outgoing_damage_multiplier(attacker: Entity) -> float:
        if isinstance(attacker, Player) and attacker.hp < attacker.max_hp * 0.5:
            return 1.0 + attacker.class_bonus("low_hp_damage_pct")
        return 1.0

    @staticmethod
    def _apply_lifesteal(attacker: Entity, damage_dealt: int) -> List[GameEvent]:
        if isinstance(attacker, Player) and damage_dealt > 0:
            pct = attacker.relic_stat("lifesteal_pct") + attacker.class_bonus("lifesteal_pct")
            if pct > 0:
                healed = attacker.heal(max(1, int(round(damage_dealt * pct))))
                if healed > 0:
                    return [GameEvent("lifesteal", f"  Lifesteal restores +{healed} HP!")]
        return []

    @staticmethod
    def _element_label(mult: float) -> str:
        if mult > 1.0:
            return " (Super Effective!)"
        if mult < 1.0:
            return " (Resisted)"
        return ""

    def _apply_victory_rewards(self) -> List[GameEvent]:
        events: List[GameEvent] = [
            GameEvent("victory", f"VICTORY! {self.enemy.name} was defeated!")
        ]
        self.player.gold += self.enemy.gold_reward
        self.player.enemies_slain += 1
        if self.enemy.is_boss:
            self.player.bosses_slain += 1

        mp_kill = int(self.player.relic_stat("mp_on_kill") + self.player.class_bonus("mp_on_kill"))
        if mp_kill > 0:
            restored = self.player.restore_mp(mp_kill)
            if restored > 0:
                events.append(GameEvent("relic_mp", f"  Kill reward restores +{restored} MP!"))

        events.append(
            GameEvent(
                "rewards",
                f"  Rewards: +{self.enemy.gold_reward} Gold | +{self.enemy.xp_reward} XP",
                {"gold": self.enemy.gold_reward, "xp": self.enemy.xp_reward},
            )
        )
        events.extend(self.player.gain_xp(self.enemy.xp_reward))

        for drop in self.enemy.roll_loot(self.rng):
            try:
                self.player.inventory.add(drop, 1)
                events.append(GameEvent("loot", f"  Loot found: {drop.name}", {"item_id": drop.item_id}))
            except InventoryFullError:
                events.append(GameEvent("warning", f"  Inventory full! Left {drop.name} behind."))

        for quest in self.player.quests:
            if quest.update("kill", self.enemy.enemy_id):
                events.append(GameEvent("quest_complete", f"  Quest Complete: {quest.title}! Claim it in the Quest menu."))
            if self.enemy.is_boss and quest.update("boss", self.enemy.enemy_id):
                events.append(GameEvent("quest_complete", f"  Quest Complete: {quest.title}! Claim it in the Quest menu."))

        self.logger.record(f"Defeated {self.enemy.name}")
        return events
