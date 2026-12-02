"""High-level UI-agnostic game controller (structured for future co-op/Godot porting)."""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.combat import CombatSession
from core.config import (
    ActionFailedError,
    EventLogger,
    InsufficientGoldError,
    InventoryFullError,
    MAX_FLOORS,
    SAVE_FILE,
    TileType,
    generate_seed,
)
from core.data_loader import GameData
from core.dungeon import DungeonFloor, Room
from core.economy import ShopSystem
from core.entities import Player, spawn_enemy
from core.models import GameEvent, Item, Relic
from core.save_manager import SaveManager


class GameState:
    """Central authority for run state; any UI (CLI, Pygame, Godot) calls these methods."""

    def __init__(self, data: GameData) -> None:
        self.data = data
        self.logger = EventLogger()
        self.players: Dict[int, Player] = {}
        self.local_peer_id: int = 1
        self.floor: Optional[DungeonFloor] = None
        self.shop_cache: Dict[int, ShopSystem] = {}
        self.seed: str = ""
        self.rng: random.Random = random.Random()
        self.victory: bool = False

    @property
    def player(self) -> Player:
        return self.players[self.local_peer_id]

    def new_run(self, hero_name: str, role: str, raw_seed: str = "") -> None:
        self.seed = raw_seed.strip().upper() or generate_seed()
        self.rng = random.Random(self.seed)
        self.players = {1: Player(hero_name.strip() or "Wanderer", role, data=self.data, peer_id=1)}
        self.local_peer_id = 1
        self.floor = DungeonFloor(1, data=self.data, rng=self.rng)
        self.shop_cache = {}
        self.victory = False
        self.logger.record(f"Started new run as {self.player.name} ({role}) [Seed: {self.seed}]")

    def _unmet_path_requirements(self, player: Player, requirements: Dict[str, Any]) -> List[str]:
        floor_number = self.floor.floor_number if self.floor is not None else 1
        values: Dict[str, Any] = {
            "level": player.level,
            "bosses_slain": player.bosses_slain,
            "enemies_slain": player.enemies_slain,
            "combos_completed": player.combos_completed,
            "crafted_count": player.crafted_count,
            "atk": player.atk,
            "defense": player.defense,
            "crit_chance": player.crit_chance,
            "max_mp": player.max_mp,
            "floor": floor_number,
            "relic_count": len(player.relics),
            "shrines_used": player.shrines_used,
            "shrine_tithe_paid": player.shrine_tithe_paid,
            "gold_cost": player.gold,
        }
        labels = {
            "level": "Level",
            "bosses_slain": "Bosses slain",
            "enemies_slain": "Kills",
            "combos_completed": "Elemental combos",
            "crafted_count": "Crafted items",
            "atk": "ATK",
            "defense": "DEF",
            "crit_chance": "Crit chance",
            "max_mp": "Max MP",
            "floor": "Floor",
            "relic_count": "Relics",
            "shrines_used": "Shrines used",
        }
        unmet: List[str] = []
        for key, required in requirements.items():
            current = values.get(key)
            if current is None:
                unmet.append(f"Unknown requirement: {key}")
                continue
            satisfied = current == required if isinstance(required, bool) else current >= required
            if satisfied:
                continue
            if key == "shrine_tithe_paid":
                unmet.append("Pay the 100G shrine Tithe")
            elif key == "gold_cost":
                unmet.append(f"100G Pact (have {player.gold}G)")
            elif key == "floor":
                unmet.append(f"Floor {required}+ (current: {current})")
            elif key == "crit_chance":
                unmet.append(
                    f"{labels[key]} {int(round(required * 100))}%+ "
                    f"(current: {int(round(current * 100))}%)"
                )
            else:
                unmet.append(f"{labels.get(key, key)} {required}+ (current: {current})")
        return unmet

    def get_class_path_status(self, peer_id: int = 1) -> List[Dict[str, Any]]:
        player = self.players[peer_id]
        preset = self.data.classes[player.role]
        paths: List[Dict[str, Any]] = []
        for tier, catalog_key in (("core", "core_subclasses"), ("prestige", "prestige_subclasses")):
            for path in preset.get(catalog_key, []):
                path_id = str(path["id"])
                selected = (
                    player.core_subclass_id == path_id
                    if tier == "core"
                    else player.prestige_subclass_id == path_id
                )
                unmet: List[str] = []
                if tier == "core":
                    if player.core_subclass_id and not selected:
                        unmet.append("A core subclass is already chosen")
                    elif not selected and player.level < 3:
                        unmet.append(f"Level 3 required (current: {player.level})")
                else:
                    if not player.core_subclass_id:
                        unmet.append("Choose a core subclass first")
                    if player.prestige_subclass_id and not selected:
                        unmet.append("A prestige subclass is already chosen")
                    if not selected:
                        unmet.extend(self._unmet_path_requirements(player, path.get("requirements", {})))
                paths.append(
                    {
                        "tier": tier,
                        "id": path_id,
                        "name": str(path["name"]),
                        "skill_id": str(path["skill_id"]),
                        "skill_name": self.data.skills[path["skill_id"]].name,
                        "bonuses": path.get("bonuses", {}),
                        "selected": selected,
                        "eligible": not selected and not unmet,
                        "unmet_requirements": unmet,
                        "gold_cost": path.get("requirements", {}).get("gold_cost", 0),
                    }
                )
        return paths

    def select_core_subclass(self, subclass_id: str, peer_id: int = 1) -> List[GameEvent]:
        player = self.players[peer_id]
        path = next(
            (item for item in self.data.classes[player.role].get("core_subclasses", []) if item["id"] == subclass_id),
            None,
        )
        if path is None:
            raise ActionFailedError("That core subclass does not belong to your class.")
        status = next(item for item in self.get_class_path_status(peer_id) if item["id"] == subclass_id)
        if not status["eligible"]:
            reason = "; ".join(status["unmet_requirements"]) or "A core subclass is already chosen."
            raise ActionFailedError(f"Cannot choose {path['name']}: {reason}.")
        skill_id = str(path["skill_id"])
        if skill_id not in self.data.skills:
            raise ActionFailedError(f"The {path['name']} skill is unavailable.")

        player.core_subclass_id = subclass_id
        hp_bonus = int(player.class_bonus("hp_bonus"))
        mp_bonus = int(player.class_bonus("mp_bonus"))
        player.hp = min(player.max_hp, player.hp + hp_bonus)
        player.mp = min(player.max_mp, player.mp + mp_bonus)
        if skill_id not in player.skill_ids:
            player.skill_ids.append(skill_id)
        self.logger.record(f"{player.name} chose core subclass {path['name']}")
        return [
            GameEvent("subclass", f"Core subclass chosen: {path['name']}!"),
            GameEvent("skill_unlock", f"NEW CLASS SKILL UNLOCKED: {self.data.skills[skill_id].name}!", {"skill_id": skill_id}),
        ]

    def select_prestige_subclass(self, subclass_id: str, peer_id: int = 1) -> List[GameEvent]:
        player = self.players[peer_id]
        path = next(
            (item for item in self.data.classes[player.role].get("prestige_subclasses", []) if item["id"] == subclass_id),
            None,
        )
        if path is None:
            raise ActionFailedError("That prestige subclass does not belong to your class.")
        status = next(item for item in self.get_class_path_status(peer_id) if item["id"] == subclass_id)
        if not status["eligible"]:
            reason = "; ".join(status["unmet_requirements"]) or "A prestige subclass is already chosen."
            raise ActionFailedError(f"Cannot choose {path['name']}: {reason}.")
        skill_id = str(path["skill_id"])
        if skill_id not in self.data.skills:
            raise ActionFailedError(f"The {path['name']} skill is unavailable.")

        gold_cost = int(path.get("requirements", {}).get("gold_cost", 0))
        player.gold -= gold_cost
        player.prestige_subclass_id = subclass_id
        if skill_id not in player.skill_ids:
            player.skill_ids.append(skill_id)
        self.logger.record(f"{player.name} chose prestige subclass {path['name']}")
        events = [
            GameEvent("subclass", f"Prestige subclass chosen: {path['name']}!"),
            GameEvent("skill_unlock", f"PRESTIGE SKILL UNLOCKED: {self.data.skills[skill_id].name}!", {"skill_id": skill_id}),
        ]
        if gold_cost > 0:
            events.append(GameEvent("pact", f"You paid {gold_cost} G to seal the pact."))
        return events

    def save_run(self, save_path: Path = SAVE_FILE) -> None:
        assert self.floor is not None
        SaveManager.save(self.player, self.floor, self.shop_cache, self.seed, self.rng, save_path)

    def load_run(self, save_path: Path = SAVE_FILE) -> bool:
        """Returns True if a legacy save was upgraded."""
        player, floor, shops, seed, rng, upgraded = SaveManager.load(self.data, save_path)
        self.players = {player.peer_id: player}
        self.local_peer_id = player.peer_id
        self.floor = floor
        self.shop_cache = shops
        self.seed = seed
        self.rng = rng
        self.victory = False
        self.logger.record(f"Loaded save for {player.name} on Floor {floor.floor_number}")
        return upgraded

    def submit_move(self, dx: int, dy: int, peer_id: int = 1) -> Dict[str, Any]:
        assert self.floor is not None
        if not self.floor.can_move(dx, dy):
            return {"moved": False, "reason": "Solid iron wall blocks your way."}
        prev_pos = self.floor.player_pos
        room = self.floor.move(dx, dy)
        self.logger.record(f"Peer {peer_id} moved to {self.floor.player_pos}")
        return {"moved": True, "room": room, "prev_pos": prev_pos}

    def retreat_to(self, pos: Optional[Tuple[int, int]], peer_id: int = 1) -> bool:
        assert self.floor is not None
        if pos is None or pos == self.floor.player_pos:
            return False
        x, y = pos
        if not (0 <= x < self.floor.size and 0 <= y < self.floor.size):
            return False
        if self.floor.grid[y][x].tile == TileType.WALL:
            return False
        self.floor.player_pos = pos
        self.logger.record(f"Peer {peer_id} retreated to {pos}")
        return True

    def get_shop(self) -> ShopSystem:
        assert self.floor is not None
        return self.shop_cache.setdefault(
            self.floor.floor_number,
            ShopSystem(self.floor.floor_number, self.data),
        )

    def create_combat(self, boss: bool = False, peer_id: int = 1) -> CombatSession:
        assert self.floor is not None
        enemy = spawn_enemy(self.floor.floor_number, self.data, self.rng, boss=boss)
        return CombatSession(self.players[peer_id], enemy, self.data, self.logger, self.rng)

    def resolve_trap(self, room: Room, peer_id: int = 1) -> List[GameEvent]:
        assert self.floor is not None
        p = self.players[peer_id]
        biome = self.floor.biome
        dmg = self.rng.randint(10, 18) + self.floor.floor_number * 3
        p.hp = max(1, p.hp - dmg)
        events = [
            GameEvent("trap", f"SNAP! You triggered a {biome.trap_name} and lost {dmg} HP!")
        ]
        if biome.trap_mp_drain > 0:
            drained = min(p.mp, biome.trap_mp_drain)
            p.mp -= drained
            if drained > 0:
                events.append(GameEvent("trap_mp", f"  The rune siphons {drained} MP!"))
        if biome.trap_status is not None:
            p.apply_status(biome.trap_status)
            events.append(GameEvent("trap_status", f"  Hazard effect applied: {biome.trap_status.name}!"))
        room.cleared = True
        return events

    def open_treasure(self, room: Room, peer_id: int = 1) -> List[GameEvent]:
        assert self.floor is not None
        p = self.players[peer_id]
        gold = self.rng.randint(25, 55) * self.floor.floor_number
        p.gold += gold
        pool = ["hp_potion_l", "mp_potion_s", "ember_core", "frost_shard", "shadow_silk", "lucky_charm", "arcane_ring"]
        if self.floor.floor_number >= 3:
            pool.extend(["elixir", "titan_alloy", "flame_brand", "shadow_cloak"])
        reward = self.data.items[self.rng.choice(pool)]
        events = [
            GameEvent("treasure", f"You pry open a gleaming chest! Found {gold} G and {reward.name}!")
        ]
        try:
            p.inventory.add(reward, 1)
        except InventoryFullError:
            events.append(GameEvent("warning", "Inventory full! Couldn't take the item."))
        room.cleared = True
        return events

    def rest_campfire(self, room: Room, peer_id: int = 1) -> List[GameEvent]:
        p = self.players[peer_id]
        hp_gain = p.heal(int(p.max_hp * 0.55))
        mp_gain = p.restore_mp(int(p.max_mp * 0.65))
        room.cleared = True
        return [GameEvent("campfire", f"You rest by the campfire (+{hp_gain} HP, +{mp_gain} MP).")]

    def use_shrine(self, room: Room, blessing: str, peer_id: int = 1) -> List[GameEvent]:
        p = self.players[peer_id]
        if p.gold < 30:
            raise InsufficientGoldError("Not enough gold for an offering. Return when you have 30 G.")
        if blessing not in ("atk", "def", "hp"):
            raise ActionFailedError("Invalid shrine blessing.")
        p.gold -= 30
        p.shrines_used += 1
        p.shrine_gold_paid += 30
        room.cleared = True
        if blessing == "atk":
            p.base_atk += 4
            return [GameEvent("shrine", "Shrine Blessing: Permanent +4 ATK!")]
        if blessing == "def":
            p.base_def += 3
            return [GameEvent("shrine", "Shrine Blessing: Permanent +3 DEF!")]
        p.base_max_hp += 20
        p.hp += 20
        return [GameEvent("shrine", "Shrine Blessing: Permanent +20 Max HP!")]

    def pay_dawnbringer_tithe(self, room: Room, peer_id: int = 1) -> List[GameEvent]:
        p = self.players[peer_id]
        if room.tile != TileType.SHRINE or room.cleared:
            raise ActionFailedError("The Tithe can only be offered at an unused shrine.")
        if p.shrine_tithe_paid:
            raise ActionFailedError("You have already paid the shrine Tithe this run.")
        if p.gold < 100:
            raise InsufficientGoldError("The shrine Tithe requires 100 G.")
        p.gold -= 100
        p.shrine_gold_paid += 100
        p.shrine_tithe_paid = True
        room.cleared = True
        return [GameEvent("shrine", "You pay the 100 G shrine Tithe. Its mark endures for this run.")]

    def draft_boss_relics(self, peer_id: int = 1) -> List[Relic]:
        p = self.players[peer_id]
        available = [r for rid, r in self.data.relics.items() if rid not in p.relics]
        if not available:
            return []
        return self.rng.sample(available, min(3, len(available)))

    def claim_boss_relic(self, relic_id: str, peer_id: int = 1) -> Relic:
        p = self.players[peer_id]
        relic = self.data.relics[relic_id]
        p.add_relic(relic_id)
        self.logger.record(f"Claimed Relic: {relic.name}")
        return relic

    def on_boss_defeated(self) -> Dict[str, Any]:
        assert self.floor is not None
        if self.floor.floor_number >= MAX_FLOORS:
            self.victory = True
            return {"game_won": True, "relic_choices": []}
        self.floor.unlock_stairs()
        return {"game_won": False, "relic_choices": self.draft_boss_relics()}

    def ascend_floor(self, peer_id: int = 1) -> List[GameEvent]:
        assert self.floor is not None
        next_floor = self.floor.floor_number + 1
        self.floor = DungeonFloor(next_floor, data=self.data, rng=self.rng)
        self.shop_cache.clear()
        biome = self.floor.biome
        events = [GameEvent("ascend", f"You climb to Floor {next_floor}: {biome.name}...", {"color": biome.theme_color})]
        for quest in self.players[peer_id].quests:
            if quest.update("floor", str(next_floor)):
                events.append(GameEvent("quest_complete", f"Quest Complete: {quest.title}!"))
        self.logger.record(f"Ascended to Floor {next_floor} ({biome.name})")
        return events

    def claim_completed_quests(self, peer_id: int = 1) -> List[GameEvent]:
        p = self.players[peer_id]
        events: List[GameEvent] = []
        for q in p.quests:
            if not (q.completed and not q.claimed):
                continue
            reward_item: Optional[Item] = None
            if q.reward_item_id and q.reward_item_id in self.data.items:
                reward_item = self.data.items[q.reward_item_id]
                if not p.inventory.can_apply_transaction(add_items=[reward_item.item_id]):
                    events.append(
                        GameEvent(
                            "warning",
                            f"Cannot claim '{q.title}': Inventory full! Free a slot to receive {reward_item.name}.",
                        )
                    )
                    continue
            q.claimed = True
            p.gold += q.reward_gold
            events.append(GameEvent("quest_claimed", f"Claimed '{q.title}': +{q.reward_gold}G, +{q.reward_xp} XP"))
            events.extend(p.gain_xp(q.reward_xp))
            if reward_item is not None:
                p.inventory.add(reward_item, 1)
                events.append(GameEvent("loot", f"  Bonus Item: {reward_item.name}", {"item_id": reward_item.item_id}))
        return events
