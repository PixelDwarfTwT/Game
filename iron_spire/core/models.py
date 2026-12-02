"""Data models for statuses, biomes, skills, items, inventory, quests, and relics."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from core.config import Element, InventoryFullError, ItemType, MAX_INVENTORY_SLOTS, Rarity


@dataclass
class StatusEffect:
    name: str
    duration: int
    damage_per_turn: int = 0
    heal_per_turn: int = 0
    atk_modifier: int = 0
    def_modifier: int = 0

    def copy(self) -> StatusEffect:
        return StatusEffect(
            name=self.name,
            duration=self.duration,
            damage_per_turn=self.damage_per_turn,
            heal_per_turn=self.heal_per_turn,
            atk_modifier=self.atk_modifier,
            def_modifier=self.def_modifier,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "duration": self.duration,
            "damage_per_turn": self.damage_per_turn,
            "heal_per_turn": self.heal_per_turn,
            "atk_modifier": self.atk_modifier,
            "def_modifier": self.def_modifier,
        }

    @classmethod
    def from_dict(cls, raw: Optional[Dict[str, Any]]) -> Optional[StatusEffect]:
        if not raw:
            return None
        return cls(
            name=str(raw["name"]),
            duration=int(raw["duration"]),
            damage_per_turn=int(raw.get("damage_per_turn", 0)),
            heal_per_turn=int(raw.get("heal_per_turn", 0)),
            atk_modifier=int(raw.get("atk_modifier", 0)),
            def_modifier=int(raw.get("def_modifier", 0)),
        )


@dataclass(frozen=True)
class FloorBiome:
    floor_number: int
    name: str
    subtitle: str
    theme_color: str
    grid_size: int
    room_density: float
    favored_element: Element
    trap_name: str
    trap_status: Optional[StatusEffect] = None
    trap_mp_drain: int = 0
    extra_shrines: int = 0
    extra_treasures: int = 0


@dataclass(frozen=True)
class Skill:
    skill_id: str
    name: str
    description: str
    mp_cost: int
    power_multiplier: float
    element: Element = Element.PHYSICAL
    cooldown: int = 0
    heal_amount: int = 0
    status_effect: Optional[StatusEffect] = None
    status_chance: float = 0.0
    self_buff: bool = False


@dataclass(frozen=True)
class Item:
    item_id: str
    name: str
    item_type: ItemType
    rarity: Rarity
    price: int
    description: str
    atk_bonus: int = 0
    def_bonus: int = 0
    hp_bonus: int = 0
    mp_bonus: int = 0
    crit_bonus: float = 0.0
    heal_hp: int = 0
    heal_mp: int = 0
    element: Element = Element.PHYSICAL

    def sell_price(self) -> int:
        return max(1, int(self.price * 0.5))


@dataclass
class InventorySlot:
    item: Item
    quantity: int = 1


@dataclass(frozen=True)
class CraftingRecipe:
    recipe_id: str
    result_item_id: str
    ingredients: Dict[str, int]
    gold_cost: int = 0


@dataclass
class Quest:
    quest_id: str
    title: str
    description: str
    target_type: str
    target_key: str
    goal: int
    reward_gold: int
    reward_xp: int
    reward_item_id: Optional[str] = None
    progress: int = 0
    completed: bool = False
    claimed: bool = False

    def copy(self) -> Quest:
        return Quest(
            quest_id=self.quest_id,
            title=self.title,
            description=self.description,
            target_type=self.target_type,
            target_key=self.target_key,
            goal=self.goal,
            reward_gold=self.reward_gold,
            reward_xp=self.reward_xp,
            reward_item_id=self.reward_item_id,
        )

    def update(self, event_type: str, key: str, amount: int = 1) -> bool:
        if self.completed or self.target_type != event_type:
            return False
        if self.target_key == "*" or self.target_key == key:
            self.progress = min(self.goal, self.progress + amount)
            if self.progress >= self.goal:
                self.completed = True
                return True
        return False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "quest_id": self.quest_id,
            "progress": self.progress,
            "completed": self.completed,
            "claimed": self.claimed,
        }


@dataclass(frozen=True)
class Relic:
    relic_id: str
    name: str
    description: str
    atk_bonus: int = 0
    def_bonus: int = 0
    hp_bonus: int = 0
    mp_bonus: int = 0
    crit_bonus: float = 0.0
    lifesteal_pct: float = 0.0
    mp_on_kill: int = 0
    combo_bonus: float = 0.0
    combo_mp_restore: int = 0


@dataclass(frozen=True)
class EnemyTemplate:
    enemy_id: str
    name: str
    max_hp: int
    atk: int
    defense: int
    xp_reward: int
    gold_reward: int
    element: Element
    skills: Tuple[str, ...]
    loot_table: Tuple[Tuple[str, float], ...]
    is_boss: bool = False


@dataclass(frozen=True)
class ElementalCombo:
    attack_element: Element
    target_status: str
    name: str
    bonus_mult: float
    consume: bool
    note: str
    apply_status: Optional[StatusEffect] = None
    mp_refund: int = 0
    extend_poison: int = 0


@dataclass
class GameEvent:
    """UI-agnostic event emitted by core systems for any renderer to display."""

    kind: str
    message: str
    payload: Dict[str, Any] = field(default_factory=dict)


class Inventory:
    """Stackable inventory with capacity validation and atomic transaction checks."""

    def __init__(self, capacity: int = MAX_INVENTORY_SLOTS) -> None:
        self.capacity = capacity
        self.slots: Dict[str, InventorySlot] = {}

    def can_apply_transaction(
        self,
        remove_items: Optional[Dict[str, int]] = None,
        add_items: Optional[List[str]] = None,
    ) -> bool:
        simulated = {iid: slot.quantity for iid, slot in self.slots.items()}
        for iid, qty in (remove_items or {}).items():
            if simulated.get(iid, 0) < qty:
                return False
            simulated[iid] -= qty
            if simulated[iid] <= 0:
                del simulated[iid]
        for iid in (add_items or []):
            simulated[iid] = simulated.get(iid, 0) + 1
        return len(simulated) <= self.capacity

    def add(self, item: Item, quantity: int = 1) -> None:
        if quantity <= 0:
            return
        if item.item_id in self.slots:
            self.slots[item.item_id].quantity += quantity
        else:
            if len(self.slots) >= self.capacity:
                raise InventoryFullError("Your inventory is full!")
            self.slots[item.item_id] = InventorySlot(item=item, quantity=quantity)

    def remove(self, item_id: str, quantity: int = 1) -> bool:
        slot = self.slots.get(item_id)
        if not slot or slot.quantity < quantity:
            return False
        slot.quantity -= quantity
        if slot.quantity <= 0:
            del self.slots[item_id]
        return True

    def count(self, item_id: str) -> int:
        slot = self.slots.get(item_id)
        return slot.quantity if slot else 0

    def filter_by_type(self, item_type: ItemType) -> List[InventorySlot]:
        return [s for s in self.slots.values() if s.item.item_type == item_type]

    def sorted_slots(self) -> List[InventorySlot]:
        type_order = {
            ItemType.WEAPON: 0,
            ItemType.ARMOR: 1,
            ItemType.ACCESSORY: 2,
            ItemType.CONSUMABLE: 3,
            ItemType.MATERIAL: 4,
        }
        return sorted(
            self.slots.values(),
            key=lambda s: (type_order[s.item.item_type], s.item.name),
        )

    def to_dict(self) -> Dict[str, int]:
        return {item_id: slot.quantity for item_id, slot in self.slots.items()}

    @classmethod
    def from_dict(cls, data: Dict[str, int], items_db: Dict[str, Item]) -> Inventory:
        inv = cls()
        for item_id, qty in data.items():
            if item_id in items_db:
                inv.add(items_db[item_id], int(qty))
        return inv
