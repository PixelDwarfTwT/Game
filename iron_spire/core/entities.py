"""Entity hierarchy: abstract Entity, Player, Enemy, and seeded enemy spawner."""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

from core.config import (
    ActionFailedError,
    DEFENSE_SCALE,
    Element,
    GUARD_DAMAGE_MULT,
    InventoryFullError,
    ItemType,
    clamp,
)
from core.data_loader import GameData
from core.models import EnemyTemplate, GameEvent, Inventory, Item, Quest, Skill, StatusEffect


class Entity(ABC):
    """Shared combat stats, status effects, and mitigation math."""

    def __init__(
        self,
        name: str,
        max_hp: int,
        max_mp: int,
        base_atk: int,
        base_def: int,
        crit_chance: float = 0.08,
        element: Element = Element.PHYSICAL,
    ) -> None:
        self.name = name
        self.base_max_hp = max_hp
        self.base_max_mp = max_mp
        self.base_atk = base_atk
        self.base_def = base_def
        self.base_crit = crit_chance
        self.element = element
        self.hp = max_hp
        self.mp = max_mp
        self.defending = False
        self.statuses: List[StatusEffect] = []

    @property
    def max_hp(self) -> int:
        return self.base_max_hp

    @property
    def max_mp(self) -> int:
        return self.base_max_mp

    @property
    def atk(self) -> int:
        bonus = sum(s.atk_modifier for s in self.statuses)
        return max(1, self.base_atk + bonus)

    @property
    def defense(self) -> int:
        bonus = sum(s.def_modifier for s in self.statuses)
        return max(0, self.base_def + bonus)

    @property
    def damage_reduction_pct(self) -> int:
        mult = 100.0 / (100.0 + self.defense * DEFENSE_SCALE)
        return int(round((1.0 - mult) * 100))

    @property
    def crit_chance(self) -> float:
        return min(0.75, self.base_crit)

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    def take_damage(
        self,
        raw_amount: int,
        attack_element: Element,
        element_chart: Dict[Tuple[Element, Element], float],
    ) -> Tuple[int, float]:
        elem_mult = element_chart.get((attack_element, self.element), 1.0)
        defense_mult = 100.0 / (100.0 + self.defense * DEFENSE_SCALE)
        guard_mult = GUARD_DAMAGE_MULT if self.defending else 1.0
        mitigated = max(1, int(round(raw_amount * elem_mult * defense_mult * guard_mult)))
        self.hp = max(0, self.hp - mitigated)
        return mitigated, elem_mult

    def heal(self, amount: int) -> int:
        before = self.hp
        self.hp = clamp(self.hp + amount, 0, self.max_hp)
        return self.hp - before

    def restore_mp(self, amount: int) -> int:
        before = self.mp
        self.mp = clamp(self.mp + amount, 0, self.max_mp)
        return self.mp - before

    def apply_status(self, effect: StatusEffect) -> None:
        for existing in self.statuses:
            if existing.name == effect.name:
                existing.duration = max(existing.duration, effect.duration)
                existing.damage_per_turn = max(existing.damage_per_turn, effect.damage_per_turn)
                existing.heal_per_turn = max(existing.heal_per_turn, effect.heal_per_turn)
                if abs(effect.atk_modifier) >= abs(existing.atk_modifier):
                    existing.atk_modifier = effect.atk_modifier
                if abs(effect.def_modifier) >= abs(existing.def_modifier):
                    existing.def_modifier = effect.def_modifier
                return
        self.statuses.append(effect.copy())

    def tick_statuses(self) -> List[GameEvent]:
        events: List[GameEvent] = []
        remaining: List[StatusEffect] = []
        for eff in self.statuses:
            if eff.damage_per_turn > 0:
                self.hp = max(0, self.hp - eff.damage_per_turn)
                events.append(
                    GameEvent(
                        "status_damage",
                        f"{self.name} suffers {eff.damage_per_turn} damage from {eff.name}!",
                        {"target": self.name, "status": eff.name, "amount": eff.damage_per_turn},
                    )
                )
            if eff.heal_per_turn > 0 and self.is_alive:
                healed = self.heal(eff.heal_per_turn)
                if healed > 0:
                    events.append(
                        GameEvent(
                            "status_heal",
                            f"{self.name} recovers {healed} HP from {eff.name}.",
                            {"target": self.name, "status": eff.name, "amount": healed},
                        )
                    )
            eff.duration -= 1
            if eff.duration > 0:
                remaining.append(eff)
            else:
                events.append(
                    GameEvent(
                        "status_expire",
                        f"{eff.name} wore off on {self.name}.",
                        {"target": self.name, "status": eff.name},
                    )
                )
        self.statuses = remaining
        return events

    @abstractmethod
    def attack_element(self) -> Element:
        """Return the element of this entity's basic attack."""


class Player(Entity):
    """Player character state, gear, relics, skills, quests, and progression."""

    def __init__(self, name: str, role: str, data: GameData, peer_id: int = 1) -> None:
        preset = data.classes[role]
        super().__init__(
            name=name,
            max_hp=int(preset["hp"]),
            max_mp=int(preset["mp"]),
            base_atk=int(preset["atk"]),
            base_def=int(preset["def"]),
            crit_chance=float(preset["crit"]),
        )
        self._data = data
        self.peer_id = peer_id
        self.role = role
        self.core_subclass_id: Optional[str] = None
        self.prestige_subclass_id: Optional[str] = None
        self.level = 1
        self.xp = 0
        self.gold = 60
        self.skill_ids: List[str] = list(preset["skills"])
        self.relics: List[str] = []
        self.cooldowns: Dict[str, int] = {}
        self.inventory = Inventory()
        self.equipment: Dict[ItemType, Optional[Item]] = {
            ItemType.WEAPON: data.items[preset["weapon"]],
            ItemType.ARMOR: data.items[preset["armor"]],
            ItemType.ACCESSORY: None,
        }
        self.inventory.add(data.items["hp_potion_s"], 2)
        self.inventory.add(data.items["mp_potion_s"], 1)
        self.quests: List[Quest] = data.create_default_quests()
        self.enemies_slain = 0
        self.bosses_slain = 0
        self.combos_completed = 0
        self.crafted_count = 0
        self.shrines_used = 0
        self.shrine_gold_paid = 0
        self.shrine_tithe_paid = False
        self.hp = self.max_hp
        self.mp = self.max_mp

    def _gear_bonus(self, attr: str) -> Any:
        gear_sum = sum(getattr(item, attr, 0) for item in self.equipment.values() if item is not None)
        relic_sum = sum(
            getattr(self._data.relics[rid], attr, 0)
            for rid in self.relics
            if rid in self._data.relics
        )
        return gear_sum + relic_sum

    def relic_stat(self, attr: str) -> float:
        return sum(
            float(getattr(self._data.relics[rid], attr, 0.0))
            for rid in self.relics
            if rid in self._data.relics
        )

    def _selected_core_subclass(self) -> Optional[Dict[str, Any]]:
        for subclass in self._data.classes[self.role].get("core_subclasses", []):
            if subclass.get("id") == self.core_subclass_id:
                return subclass
        return None

    def class_bonus(self, key: str) -> float:
        subclass = self._selected_core_subclass()
        if subclass is None:
            return 0.0
        return float(subclass.get("bonuses", {}).get(key, 0.0))

    def add_relic(self, relic_id: str) -> None:
        if relic_id in self._data.relics and relic_id not in self.relics:
            relic = self._data.relics[relic_id]
            self.relics.append(relic_id)
            self.hp = min(self.max_hp, self.hp + relic.hp_bonus)
            self.mp = min(self.max_mp, self.mp + relic.mp_bonus)

    @property
    def max_hp(self) -> int:
        return self.base_max_hp + self._gear_bonus("hp_bonus") + int(self.class_bonus("hp_bonus"))

    @property
    def max_mp(self) -> int:
        return self.base_max_mp + self._gear_bonus("mp_bonus") + int(self.class_bonus("mp_bonus"))

    @property
    def atk(self) -> int:
        status_bonus = sum(s.atk_modifier for s in self.statuses)
        return max(1, self.base_atk + self._gear_bonus("atk_bonus") + int(self.class_bonus("atk_bonus")) + status_bonus)

    @property
    def defense(self) -> int:
        status_bonus = sum(s.def_modifier for s in self.statuses)
        return max(0, self.base_def + self._gear_bonus("def_bonus") + int(self.class_bonus("def_bonus")) + status_bonus)

    @property
    def crit_chance(self) -> float:
        return min(0.80, self.base_crit + self._gear_bonus("crit_bonus") + self.class_bonus("crit_bonus"))

    def attack_element(self) -> Element:
        weapon = self.equipment[ItemType.WEAPON]
        return weapon.element if weapon else Element.PHYSICAL

    def xp_to_next_level(self) -> int:
        return int(60 * (1.45 ** (self.level - 1)))

    def gain_xp(self, amount: int) -> List[GameEvent]:
        events: List[GameEvent] = []
        preset = self._data.classes[self.role]
        growth = preset["growth"]

        self.xp += amount
        while self.xp >= self.xp_to_next_level():
            self.xp -= self.xp_to_next_level()
            self.level += 1
            self.base_max_hp += int(growth["hp"])
            self.base_max_mp += int(growth["mp"])
            self.base_atk += int(growth["atk"])
            self.base_def += int(growth["def"])
            self.hp = self.max_hp
            self.mp = self.max_mp
            events.append(
                GameEvent(
                    "level_up",
                    (
                        f"LEVEL UP! You reached Level {self.level}! "
                        f"(+{growth['hp']} HP, +{growth['mp']} MP, "
                        f"+{growth['atk']} ATK, +{growth['def']} DEF, Full Restore)"
                    ),
                    {"level": self.level},
                )
            )
        return events

    def equip(self, item: Item) -> Optional[Item]:
        if item.item_type not in self.equipment:
            raise ActionFailedError(f"{item.name} cannot be equipped.")
        previous = self.equipment[item.item_type]
        add_ids = [previous.item_id] if previous is not None else []
        if not self.inventory.can_apply_transaction({item.item_id: 1}, add_ids):
            if self.inventory.count(item.item_id) < 1:
                raise ActionFailedError(f"You do not own {item.name}.")
            raise InventoryFullError("Not enough inventory space to swap equipment!")

        self.inventory.remove(item.item_id, 1)
        self.equipment[item.item_type] = item
        if previous is not None:
            self.inventory.add(previous, 1)
        self.hp = min(self.hp, self.max_hp)
        self.mp = min(self.mp, self.max_mp)
        return previous

    def validate_consumable(self, item_id: str) -> Item:
        if not item_id or item_id not in self._data.items or self.inventory.count(item_id) < 1:
            raise ActionFailedError("Item not in inventory.")
        item = self._data.items[item_id]
        if item.item_type != ItemType.CONSUMABLE:
            raise ActionFailedError(f"{item.name} is not consumable.")
        needs_hp = item.heal_hp > 0 and self.hp < self.max_hp
        needs_mp = item.heal_mp > 0 and self.mp < self.max_mp
        if not (needs_hp or needs_mp):
            if item.heal_hp > 0 and item.heal_mp > 0:
                raise ActionFailedError("Your HP and MP are already full!")
            if item.heal_hp > 0:
                raise ActionFailedError("Your HP is already full!")
            if item.heal_mp > 0:
                raise ActionFailedError("Your MP is already full!")
            raise ActionFailedError(f"{item.name} has no usable effect.")
        return item

    def use_consumable(self, item_id: str) -> Tuple[Item, int, int]:
        item = self.validate_consumable(item_id)
        self.inventory.remove(item_id, 1)
        healed_hp = self.heal(item.heal_hp) if item.heal_hp > 0 else 0
        healed_mp = self.restore_mp(item.heal_mp) if item.heal_mp > 0 else 0
        return item, healed_hp, healed_mp

    def tick_cooldowns(self) -> None:
        for sid in list(self.cooldowns.keys()):
            self.cooldowns[sid] -= 1
            if self.cooldowns[sid] <= 0:
                del self.cooldowns[sid]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "peer_id": self.peer_id,
            "name": self.name,
            "role": self.role,
            "core_subclass_id": self.core_subclass_id,
            "prestige_subclass_id": self.prestige_subclass_id,
            "level": self.level,
            "xp": self.xp,
            "gold": self.gold,
            "base_max_hp": self.base_max_hp,
            "base_max_mp": self.base_max_mp,
            "base_atk": self.base_atk,
            "base_def": self.base_def,
            "base_crit": self.base_crit,
            "hp": self.hp,
            "mp": self.mp,
            "skill_ids": self.skill_ids,
            "relics": self.relics,
            "inventory": self.inventory.to_dict(),
            "equipment": {
                slot.name: (item.item_id if item else None)
                for slot, item in self.equipment.items()
            },
            "statuses": [s.to_dict() for s in self.statuses],
            "quests": [q.to_dict() for q in self.quests],
            "enemies_slain": self.enemies_slain,
            "bosses_slain": self.bosses_slain,
            "combos_completed": self.combos_completed,
            "crafted_count": self.crafted_count,
            "shrines_used": self.shrines_used,
            "shrine_gold_paid": self.shrine_gold_paid,
            "shrine_tithe_paid": self.shrine_tithe_paid,
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any], data: GameData) -> Player:
        player = cls(raw["name"], raw["role"], data=data, peer_id=int(raw.get("peer_id", 1)))
        player.level = int(raw["level"])
        player.xp = int(raw["xp"])
        player.gold = int(raw["gold"])
        player.base_max_hp = int(raw["base_max_hp"])
        player.base_max_mp = int(raw["base_max_mp"])
        player.base_atk = int(raw["base_atk"])
        player.base_def = int(raw["base_def"])
        player.base_crit = float(raw["base_crit"])
        player.skill_ids = [sid for sid in raw.get("skill_ids", []) if sid in data.skills]
        player.relics = [rid for rid in raw.get("relics", []) if rid in data.relics]
        valid_core_ids = {str(path["id"]) for path in data.classes[player.role].get("core_subclasses", [])}
        valid_prestige_ids = {str(path["id"]) for path in data.classes[player.role].get("prestige_subclasses", [])}
        core_subclass_id = raw.get("core_subclass_id")
        prestige_subclass_id = raw.get("prestige_subclass_id")
        player.core_subclass_id = core_subclass_id if core_subclass_id in valid_core_ids else None
        player.prestige_subclass_id = prestige_subclass_id if prestige_subclass_id in valid_prestige_ids else None
        player.combos_completed = int(raw.get("combos_completed", 0))
        player.crafted_count = int(raw.get("crafted_count", 0))
        player.shrines_used = int(raw.get("shrines_used", 0))
        player.shrine_gold_paid = int(raw.get("shrine_gold_paid", 0))
        player.shrine_tithe_paid = bool(raw.get("shrine_tithe_paid", False))
        player.inventory = Inventory.from_dict(raw["inventory"], data.items)
        for slot_name, item_id in raw["equipment"].items():
            slot = ItemType[slot_name]
            player.equipment[slot] = data.items[item_id] if item_id in data.items else None
        player.hp = clamp(int(raw["hp"]), 1, player.max_hp)
        player.mp = clamp(int(raw["mp"]), 0, player.max_mp)
        player.statuses = [
            eff
            for raw_eff in raw.get("statuses", [])
            if (eff := StatusEffect.from_dict(raw_eff)) is not None
        ]
        player.enemies_slain = int(raw.get("enemies_slain", 0))
        player.bosses_slain = int(raw.get("bosses_slain", 0))

        saved_quests = {q["quest_id"]: q for q in raw.get("quests", [])}
        for quest in player.quests:
            if quest.quest_id in saved_quests:
                sq = saved_quests[quest.quest_id]
                quest.progress = int(sq["progress"])
                quest.completed = bool(sq["completed"])
                quest.claimed = bool(sq["claimed"])
        return player


class Enemy(Entity):
    """Dungeon monster or Floor Boss with telegraphed tactical AI."""

    def __init__(self, template: EnemyTemplate, floor: int, data: GameData) -> None:
        scale = 1.0 + (floor - 1) * 0.28
        super().__init__(
            name=template.name,
            max_hp=int(template.max_hp * scale),
            max_mp=60,
            base_atk=int(template.atk * scale),
            base_def=int(template.defense * scale),
            crit_chance=0.12 if template.is_boss else 0.06,
            element=template.element,
        )
        self._data = data
        self.enemy_id = template.enemy_id
        self.xp_reward = int(template.xp_reward * scale)
        self.gold_reward = int(template.gold_reward * scale)
        self.skill_ids = list(template.skills)
        self.loot_table = list(template.loot_table)
        self.is_boss = template.is_boss
        self.next_intent: Optional[Tuple[str, Optional[Skill]]] = None

    def attack_element(self) -> Element:
        return self.element

    def choose_action(self, rng: random.Random) -> Tuple[str, Optional[Skill]]:
        if self.is_boss and self.hp < self.max_hp * 0.35 and rng.random() < 0.25:
            return ("defend", None)
        usable = [
            self._data.skills[sid]
            for sid in self.skill_ids
            if sid in self._data.skills and self._data.skills[sid].mp_cost <= self.mp
        ]
        if usable and rng.random() < (0.50 if self.is_boss else 0.35):
            return ("skill", rng.choice(usable))
        return ("attack", None)

    def plan_next_action(self, rng: random.Random) -> Tuple[str, Optional[Skill]]:
        self.next_intent = self.choose_action(rng)
        return self.next_intent

    def intent_summary(self) -> Dict[str, Any]:
        action, skill = self.next_intent or ("attack", None)
        if action == "defend":
            return {"kind": "defend", "label": "Bracing Guard (-35% incoming damage)"}
        if action == "skill" and skill is not None:
            if skill.power_multiplier > 0:
                est = int(self.atk * skill.power_multiplier)
                return {
                    "kind": "skill_attack",
                    "skill_name": skill.name,
                    "element": skill.element.value,
                    "estimated_damage": est,
                    "label": f"Charging {skill.name} (~{est} {skill.element.value} dmg)!",
                }
            return {
                "kind": "skill_buff",
                "skill_name": skill.name,
                "label": f"Preparing {skill.name} (Buff/Heal)",
            }
        return {
            "kind": "attack",
            "element": self.element.value,
            "estimated_damage": self.atk,
            "label": f"Attacking (~{self.atk} {self.element.value} dmg)",
        }

    def roll_loot(self, rng: random.Random) -> List[Item]:
        drops: List[Item] = []
        for item_id, chance in self.loot_table:
            if item_id in self._data.items and rng.random() < chance:
                drops.append(self._data.items[item_id])
        return drops


def spawn_enemy(floor: int, data: GameData, rng: random.Random, boss: bool = False) -> Enemy:
    if boss:
        idx = min(floor - 1, len(data.bosses) - 1)
        return Enemy(data.bosses[idx], floor, data)

    max_index = min(len(data.mobs), floor + 1)
    candidates = data.mobs[:max_index]
    biome = data.biomes.get(floor)
    weighted = list(candidates)
    if biome:
        weighted.extend(c for c in candidates if c.element == biome.favored_element)
    chosen = rng.choice(weighted)
    return Enemy(chosen, floor, data)
