"""Pure shop and crafting transaction logic with zero terminal I/O."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from core.config import ActionFailedError, InsufficientGoldError, InventoryFullError
from core.data_loader import GameData
from core.entities import Player
from core.models import CraftingRecipe, Item


class ShopSystem:
    """Floor merchant stock and atomic buy/sell operations."""

    def __init__(
        self,
        floor: int,
        data: GameData,
        stock: Optional[List[Tuple[Item, int]]] = None,
    ) -> None:
        self.floor = floor
        self._data = data
        self.stock: List[Tuple[Item, int]] = stock if stock is not None else self._build_stock(floor)

    def _build_stock(self, floor: int) -> List[Tuple[Item, int]]:
        catalog = [
            ("hp_potion_s", 5),
            ("mp_potion_s", 4),
            ("hp_potion_l", 2 + floor // 2),
            ("steel_longsword", 1),
            ("chain_hauberk", 1),
            ("lucky_charm", 1),
        ]
        if floor >= 2:
            catalog.extend([("ember_core", 2), ("frost_shard", 2), ("arcane_ring", 1)])
        if floor >= 3:
            catalog.extend([("elixir", 2), ("flame_brand", 1), ("shadow_cloak", 1)])
        if floor >= 4:
            catalog.extend([("heart_amulet", 1), ("titan_alloy", 2)])
        return [(self._data.items[iid], qty) for iid, qty in catalog if iid in self._data.items]

    def buy(self, player: Player, stock_index: int, qty: int) -> Tuple[Item, int]:
        if not (0 <= stock_index < len(self.stock)):
            raise ActionFailedError("Invalid shop slot.")
        item, available = self.stock[stock_index]
        if available <= 0:
            raise ActionFailedError("That item is sold out!")
        if qty < 1 or qty > available:
            raise ActionFailedError(f"Quantity must be between 1 and {available}.")
        total_cost = item.price * qty
        if player.gold < total_cost:
            raise InsufficientGoldError(f"Need {total_cost} G, but you only have {player.gold} G.")
        player.inventory.add(item, qty)
        player.gold -= total_cost
        self.stock[stock_index] = (item, available - qty)
        return item, total_cost

    def sell(self, player: Player, item_id: str, qty: int) -> Tuple[Item, int]:
        if player.inventory.count(item_id) < qty or qty < 1:
            raise ActionFailedError("Not enough of that item to sell.")
        item = self._data.items[item_id]
        earned = item.sell_price() * qty
        player.inventory.remove(item_id, qty)
        player.gold += earned
        return item, earned

    def to_dict(self) -> Dict[str, Any]:
        return {
            "floor": self.floor,
            "stock": [[item.item_id, qty] for item, qty in self.stock],
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any], data: GameData) -> ShopSystem:
        restored = [
            (data.items[iid], int(qty))
            for iid, qty in raw.get("stock", [])
            if iid in data.items
        ]
        return cls(floor=int(raw["floor"]), data=data, stock=restored)


class CraftingSystem:
    """Atomic crafting checks and forging."""

    @staticmethod
    def can_craft(player: Player, recipe: CraftingRecipe) -> bool:
        if player.gold < recipe.gold_cost:
            return False
        return all(player.inventory.count(iid) >= need for iid, need in recipe.ingredients.items())

    @staticmethod
    def craft(player: Player, recipe: CraftingRecipe, data: GameData) -> Item:
        if not CraftingSystem.can_craft(player, recipe):
            raise ActionFailedError("You do not have enough materials or gold.")
        if not player.inventory.can_apply_transaction(recipe.ingredients, [recipe.result_item_id]):
            raise InventoryFullError("Inventory full! Free a slot before forging this item.")

        result = data.items[recipe.result_item_id]
        for iid, need in recipe.ingredients.items():
            player.inventory.remove(iid, need)
        player.gold -= recipe.gold_cost
        player.inventory.add(result, 1)
        player.crafted_count += 1
        return result
