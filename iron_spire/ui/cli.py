"""Terminal frontend that renders GameState and forwards player inputs."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from core.combat import CombatSession
from core.config import GameError, ItemType, MAX_FLOORS, SAVE_FILE, TileType
from core.dungeon import DungeonFloor, Room
from core.economy import CraftingSystem, ShopSystem
from core.entities import Player
from core.game_state import GameState
from core.models import GameEvent
from core.save_manager import SaveManager
from ui.terminal import Color, colored_item_name, divider, progress_bar, prompt_choice, prompt_int


class TerminalUI:
    """Thin presentation layer over core.game_state.GameState."""

    MOVE_DELTAS: Dict[str, Tuple[int, int]] = {
        "w": (0, -1), "n": (0, -1),
        "s": (0, 1),
        "a": (-1, 0),
        "d": (1, 0), "e": (1, 0),
    }

    EVENT_COLORS: Dict[str, str] = {
        "attack": Color.RED,
        "skill_cast": Color.MAGENTA,
        "skill_damage": Color.RED,
        "combo": Color.CYAN,
        "heal": Color.GREEN,
        "item_heal": Color.GREEN,
        "item_mp": Color.BLUE,
        "lifesteal": Color.GREEN,
        "relic_mp": Color.BLUE,
        "buff": Color.CYAN,
        "defend": Color.CYAN,
        "enemy_defend": Color.YELLOW,
        "status_damage": Color.RED,
        "status_heal": Color.GREEN,
        "status_apply": Color.YELLOW,
        "status_expire": Color.DIM,
        "victory": Color.GREEN,
        "level_up": Color.YELLOW,
        "skill_unlock": Color.MAGENTA,
        "subclass": Color.MAGENTA,
        "pact": Color.MAGENTA,
        "quest_complete": Color.YELLOW,
        "quest_claimed": Color.GREEN,
        "trap": Color.RED,
        "trap_mp": Color.BLUE,
        "trap_status": Color.YELLOW,
        "treasure": Color.YELLOW,
        "campfire": Color.GREEN,
        "shrine": Color.CYAN,
        "fled": Color.YELLOW,
        "flee_failed": Color.RED,
        "warning": Color.RED,
    }

    def __init__(self, state: GameState) -> None:
        self.state = state
        self.running = True

    def start(self) -> None:
        self._print_banner()
        while True:
            print("\n[1] New Adventure")
            if SaveManager.exists():
                print("[2] Continue Saved Game")
            print("[0] Exit")

            valid = ["1", "0"] + (["2"] if SaveManager.exists() else [])
            choice = prompt_choice("> ", valid)
            if choice == "0":
                print("Farewell, traveler.")
                return
            if choice == "1":
                self._setup_new_game()
                break
            if choice == "2":
                try:
                    upgraded = self.state.load_run()
                    if upgraded:
                        print(Color.wrap("Upgrading legacy save: regenerated current floor layout.", Color.YELLOW))
                    assert self.state.floor is not None
                    print(Color.wrap(
                        f"Loaded {self.state.player.name} on Floor {self.state.floor.floor_number} "
                        f"(Seed: {self.state.seed})!",
                        Color.GREEN,
                    ))
                    break
                except Exception as exc:
                    print(Color.wrap(f"Failed to load save: {exc}", Color.RED))

        self._main_loop()

    def _print_banner(self) -> None:
        print(divider("=", 60, Color.CYAN))
        print(Color.wrap("        CHRONICLES OF THE IRON SPIRE", Color.YELLOW, Color.BOLD))
        print(Color.wrap("   Ascend 5 Procedural Biomes. Defeat the Omega Core.", Color.DIM))
        print(divider("=", 60, Color.CYAN))

    def _setup_new_game(self) -> None:
        name = input("\nEnter your hero's name: ").strip() or "Wanderer"
        raw_seed = input("Enter run seed (leave blank for random): ").strip()

        print("\nChoose your class:")
        roles = list(self.state.data.classes.keys())
        for idx, role in enumerate(roles, start=1):
            info = self.state.data.classes[role]
            print(f"  {idx}. {role.title():<8} (HP:{info['hp']} MP:{info['mp']} ATK:{info['atk']} DEF:{info['def']})")
            print(f"      {Color.wrap(info['desc'], Color.DIM)}")

        pick = prompt_int(f"Select class (1-{len(roles)}): ", 1, len(roles))
        self.state.new_run(name, roles[pick - 1], raw_seed)
        print(Color.wrap(f"\nRun Seed: {self.state.seed} (save this to replay the exact Spire!)", Color.CYAN))

    def _main_loop(self) -> None:
        while self.running and self.state.player.is_alive:
            assert self.state.floor is not None
            print("\n" + self._render_map(self.state.floor))
            self._print_status_strip()
            print("Commands: [W/A/S/D] Move | [U] Use Room | [I] Build & Bag | [P] Class Path | [C] Craft | [Q] Quests | [L] Log | [V] Save | [X] Quit")
            cmd = input("> ").strip().lower()

            if cmd in self.MOVE_DELTAS:
                dx, dy = self.MOVE_DELTAS[cmd]
                res = self.state.submit_move(dx, dy)
                if not res["moved"]:
                    print(Color.wrap(res["reason"], Color.DIM))
                else:
                    self._handle_room(res["room"], manual_interact=False, prev_pos=res.get("prev_pos"))
            elif cmd == "u":
                self._handle_room(self.state.floor.current_room(), manual_interact=True)
            elif cmd == "i":
                self._inventory_menu()
            elif cmd == "p":
                self._class_path_menu()
            elif cmd == "c":
                self._crafting_menu()
            elif cmd == "q":
                self._quest_menu()
            elif cmd == "l":
                self._show_log()
            elif cmd == "v":
                self.state.save_run()
                print(Color.wrap(f"Game saved to {SAVE_FILE}.", Color.GREEN))
            elif cmd == "x":
                if prompt_choice("Save before quitting? (y/n): ", ["y", "n"]) == "y":
                    self.state.save_run()
                    print(Color.wrap("Saved!", Color.GREEN))
                self.running = False
            else:
                print(Color.wrap("Unknown command. Use W/A/S/D to move or U/I/P/C/Q/L/V/X.", Color.YELLOW))

        if not self.state.player.is_alive:
            self._game_over_screen()

    def _render_map(self, floor: DungeonFloor) -> str:
        theme = Color.from_name(floor.biome.theme_color)
        header = (
            f"=== FLOOR {floor.floor_number}/{MAX_FLOORS}: "
            f"{floor.biome.name.upper()} ({floor.biome.favored_element.value}) | Seed: {self.state.seed} ==="
        )
        lines = [
            Color.wrap(header, theme, Color.BOLD),
            Color.wrap(f"  {floor.biome.subtitle}", Color.DIM),
        ]
        tile_colors = {
            TileType.WALL: Color.DIM,
            TileType.EMPTY: Color.WHITE,
            TileType.START: Color.CYAN,
            TileType.ENEMY: Color.RED,
            TileType.TREASURE: Color.YELLOW,
            TileType.MERCHANT: Color.GREEN,
            TileType.CAMPFIRE: Color.MAGENTA,
            TileType.SHRINE: Color.BLUE,
            TileType.TRAP: Color.RED,
            TileType.BOSS: Color.RED,
            TileType.STAIRS: Color.YELLOW,
        }
        for y in range(floor.size):
            row_chars: List[str] = []
            for x in range(floor.size):
                room = floor.grid[y][x]
                if (x, y) == floor.player_pos:
                    row_chars.append(Color.wrap("@", Color.CYAN, Color.BOLD))
                elif not room.visited:
                    row_chars.append(Color.wrap("?", Color.DIM))
                else:
                    is_spent = room.cleared and room.tile not in (TileType.START, TileType.MERCHANT, TileType.STAIRS)
                    symbol = "." if is_spent else room.tile.value
                    cell_color = Color.WHITE if is_spent else tile_colors.get(room.tile, Color.WHITE)
                    row_chars.append(Color.wrap(symbol, cell_color))
            lines.append("  " + " ".join(row_chars))
        lines.append(
            Color.wrap(
                "Legend: @ You | E Enemy | B Boss | > Stairs | T Treasure | M Shop | C Camp | H Shrine | ^ Trap",
                Color.DIM,
            )
        )
        return "\n".join(lines)

    def _print_status_strip(self) -> None:
        p = self.state.player
        print(
            f"{Color.wrap(p.name, Color.CYAN, Color.BOLD)} Lv.{p.level} ({self._class_label(p)}) | "
            f"HP {p.hp}/{p.max_hp} | MP {p.mp}/{p.max_mp} | "
            f"ATK {p.atk} | DEF {p.defense} ({p.damage_reduction_pct}% DR) | "
            f"Gold {Color.wrap(str(p.gold), Color.YELLOW)}G"
        )
        if p.statuses:
            st = ", ".join(f"{s.name}({s.duration})" for s in p.statuses)
            print(f"  Active Effects: {Color.wrap(st, Color.YELLOW)}")

    def _class_label(self, player: Player) -> str:
        selected_paths = [
            path["name"]
            for path in self.state.get_class_path_status(player.peer_id)
            if path["selected"]
        ]
        suffix = " / ".join(selected_paths)
        return f"{player.role.title()} ({suffix})" if suffix else player.role.title()

    @staticmethod
    def _path_bonus_summary(bonuses: Dict[str, float]) -> str:
        labels = {
            "atk_bonus": "ATK",
            "def_bonus": "DEF",
            "hp_bonus": "Max HP",
            "mp_bonus": "Max MP",
            "crit_bonus": "Crit",
            "combo_bonus": "Combo damage",
            "lifesteal_pct": "Lifesteal",
            "mp_on_kill": "MP per kill",
            "low_hp_damage_pct": "Damage below 50% HP",
            "guard_heal_hp": "Guard heal",
        }
        percentages = {"crit_bonus", "combo_bonus", "lifesteal_pct", "low_hp_damage_pct"}
        parts: List[str] = []
        for key, value in bonuses.items():
            if key not in labels:
                continue
            amount = f"{int(round(value * 100))}%" if key in percentages else str(int(value))
            suffix = " HP" if key == "guard_heal_hp" else ""
            parts.append(f"{labels[key]} +{amount}{suffix}")
        return ", ".join(parts)

    def _class_path_menu(self) -> None:
        paths = self.state.get_class_path_status()
        print(divider("="))
        print(Color.wrap(f"CLASS PATHS: {self.state.player.role.title()}", Color.CYAN, Color.BOLD))
        for tier, title in (("core", "CORE SUBCLASSES (LEVEL 3)"), ("prestige", "PRESTIGE SUBCLASSES")):
            print(f"\n{title}")
            for path in (entry for entry in paths if entry["tier"] == tier):
                if path["selected"]:
                    state = Color.wrap("[CHOSEN]", Color.GREEN, Color.BOLD)
                elif path["eligible"]:
                    state = Color.wrap("[READY]", Color.YELLOW, Color.BOLD)
                else:
                    state = Color.wrap("[LOCKED]", Color.DIM)
                cost = f" | Pact: {path['gold_cost']} G" if path["gold_cost"] else ""
                print(f"  {path['name']} {state} — {path['skill_name']}{cost}")
                bonus_text = self._path_bonus_summary(path["bonuses"])
                if bonus_text:
                    print(f"      {bonus_text}")
                if path["unmet_requirements"]:
                    print(f"      Requires: {'; '.join(path['unmet_requirements'])}")

        available = [path for path in paths if path["eligible"]]
        if not available:
            print("\nNo new subclass paths are ready yet. You can check again later.")
            return
        print("\nChoose a ready path:")
        for idx, path in enumerate(available, start=1):
            cost = f", {path['gold_cost']} G Pact" if path["gold_cost"] else ""
            print(f"  {idx}. {path['name']} ({path['tier'].title()}{cost})")
        print("  0. Close")
        pick = prompt_int("Select path: ", 0, len(available))
        if pick == 0:
            return
        path = available[pick - 1]
        try:
            if path["tier"] == "core":
                events = self.state.select_core_subclass(path["id"])
            else:
                events = self.state.select_prestige_subclass(path["id"])
            self._print_events(events)
        except GameError as exc:
            print(Color.wrap(str(exc), Color.RED))

    def _print_events(self, events: List[GameEvent]) -> None:
        for ev in events:
            if ev.kind == "loot" and "item_id" in ev.payload:
                item = self.state.data.items[ev.payload["item_id"]]
                prefix = ev.message.split(":")[0]
                print(f"{prefix}: {colored_item_name(item)}")
                continue
            color = self.EVENT_COLORS.get(ev.kind, Color.WHITE)
            bold = ev.kind in ("combo", "victory", "level_up", "skill_unlock", "subclass", "treasure")
            print(Color.wrap(ev.message, color, Color.BOLD) if bold else Color.wrap(ev.message, color))

    def _handle_room(
        self,
        room: Room,
        manual_interact: bool,
        prev_pos: Optional[Tuple[int, int]] = None,
    ) -> None:
        if room.tile == TileType.MERCHANT:
            self._shop_menu(self.state.get_shop())
            return

        if room.tile == TileType.STAIRS:
            self._prompt_ascend()
            return

        if room.cleared:
            if manual_interact:
                print(Color.wrap("Nothing left to interact with in this room.", Color.DIM))
            return

        if room.tile == TileType.ENEMY:
            session = self.state.create_combat(boss=False)
            outcome = self._run_combat(session)
            if outcome == "victory":
                room.cleared = True
            elif outcome == "fled":
                if self.state.retreat_to(prev_pos):
                    print(Color.wrap("You fall back to the previous room.", Color.DIM))

        elif room.tile == TileType.BOSS:
            print(Color.wrap("\nAn oppressive aura fills the chamber... The Floor Boss awaits!", Color.RED, Color.BOLD))
            session = self.state.create_combat(boss=True)
            if self._run_combat(session) == "victory":
                boss_res = self.state.on_boss_defeated()
                if boss_res["game_won"]:
                    self._victory_screen()
                    self.running = False
                else:
                    self._offer_boss_relic(boss_res["relic_choices"])
                    print(Color.wrap("Stairs to the next floor have unlocked here (>).", Color.YELLOW, Color.BOLD))
                    self._prompt_ascend()

        elif room.tile == TileType.TREASURE:
            self._print_events(self.state.open_treasure(room))

        elif room.tile == TileType.CAMPFIRE:
            p = self.state.player
            if p.hp >= p.max_hp and p.mp >= p.max_mp:
                print(Color.wrap("A warm campfire crackles here, but you are already at full HP and MP. Saving it for later.", Color.CYAN))
            elif prompt_choice("Rest at the campfire to recover 55% HP & 65% MP? (y/n): ", ["y", "n"]) == "y":
                self._print_events(self.state.rest_campfire(room))
            else:
                print(Color.wrap("You leave the campfire burning for later.", Color.DIM))

        elif room.tile == TileType.SHRINE:
            self._shrine_menu(room)

        elif room.tile == TileType.TRAP:
            self._print_events(self.state.resolve_trap(room))

        elif manual_interact:
            print(Color.wrap("Nothing to interact with here.", Color.DIM))

    def _run_combat(self, session: CombatSession) -> str:
        start_events = session.start()
        print(divider("="))
        tag = Color.wrap("[BOSS] ", Color.RED, Color.BOLD) if session.enemy.is_boss else ""
        print(f"{tag}{start_events[0].message}")
        print(divider("="))

        while session.outcome == "active":
            self._display_combat_hud(session)
            print("\nChoose action: [1] Attack  [2] Skills  [3] Item  [4] Defend  [5] Flee")
            choice = prompt_choice("> ", ["1", "2", "3", "4", "5"])
            try:
                if choice == "1":
                    self._print_events(session.submit_action("attack"))
                elif choice == "2":
                    sid = self._pick_skill()
                    if sid:
                        self._print_events(session.submit_action("skill", skill_id=sid))
                elif choice == "3":
                    iid = self._pick_consumable()
                    if iid:
                        self._print_events(session.submit_action("item", item_id=iid))
                elif choice == "4":
                    self._print_events(session.submit_action("defend"))
                elif choice == "5":
                    self._print_events(session.submit_action("flee"))
            except GameError as exc:
                print(Color.wrap(str(exc), Color.RED))

        return session.outcome

    def _display_combat_hud(self, session: CombatSession) -> None:
        p = session.player
        e = session.enemy
        print(divider("-"))
        print(f"Turn {session.turn}")
        print(
            f"  {Color.wrap(p.name, Color.CYAN, Color.BOLD)} (Lv.{p.level}) "
            f"HP {progress_bar(p.hp, p.max_hp, 16, Color.GREEN)} "
            f"MP {progress_bar(p.mp, p.max_mp, 12, Color.BLUE)}"
        )
        if p.statuses:
            st = ", ".join(f"{s.name}({s.duration})" for s in p.statuses)
            print(f"    Effects: {Color.wrap(st, Color.YELLOW)}")

        print(
            f"  {Color.wrap(e.name, Color.RED, Color.BOLD)} [{e.element.value}] "
            f"HP {progress_bar(e.hp, e.max_hp, 16, Color.RED)}"
        )
        intent = e.intent_summary()
        intent_color = Color.RED if intent["kind"] == "skill_attack" else (
            Color.MAGENTA if intent["kind"] == "skill_buff" else Color.YELLOW
        )
        print(f"    Intent : {Color.wrap(intent['label'], intent_color, Color.BOLD)}")
        if e.statuses:
            st = ", ".join(f"{s.name}({s.duration})" for s in e.statuses)
            print(f"    Effects: {Color.wrap(st, Color.MAGENTA)}")

    def _pick_skill(self) -> str:
        p = self.state.player
        print("\nSkills:")
        for idx, sid in enumerate(p.skill_ids, start=1):
            sk = self.state.data.skills[sid]
            cd = p.cooldowns.get(sid, 0)
            status = Color.wrap(f"[CD: {cd}]", Color.RED) if cd > 0 else Color.wrap(f"[{sk.mp_cost} MP]", Color.BLUE)
            print(f"  {idx}. {sk.name} {status} - {sk.description}")
        print("  0. Cancel")
        pick = prompt_int("Select skill: ", 0, len(p.skill_ids))
        return "" if pick == 0 else p.skill_ids[pick - 1]

    def _pick_consumable(self) -> str:
        consumables = self.state.player.inventory.filter_by_type(ItemType.CONSUMABLE)
        if not consumables:
            print(Color.wrap("You have no consumable items left!", Color.YELLOW))
            return ""
        print("\nConsumables:")
        for idx, slot in enumerate(consumables, start=1):
            print(f"  {idx}. {colored_item_name(slot.item)} x{slot.quantity} - {slot.item.description}")
        print("  0. Cancel")
        pick = prompt_int("Use item: ", 0, len(consumables))
        return "" if pick == 0 else consumables[pick - 1].item.item_id

    def _offer_boss_relic(self, choices: list) -> None:
        if not choices:
            return
        print(divider("="))
        print(Color.wrap("BOSS RELIC VAULT — Choose 1 Run-Defining Relic:", Color.YELLOW, Color.BOLD))
        for idx, relic in enumerate(choices, start=1):
            print(f"  {idx}. {Color.wrap(relic.name, Color.MAGENTA, Color.BOLD)} - {relic.description}")
        pick = prompt_int(f"Claim relic (1-{len(choices)}): ", 1, len(choices))
        chosen = self.state.claim_boss_relic(choices[pick - 1].relic_id)
        print(Color.wrap(f"Relic Claimed: {chosen.name}!", Color.GREEN, Color.BOLD))

    def _shrine_menu(self, room: Room) -> None:
        player = self.state.player
        print(Color.wrap("\nYou discover an Ancient Spire Shrine.", Color.BLUE, Color.BOLD))
        print(f"Offer 30 Gold (You have {player.gold} G) for a permanent blessing?")
        print("[1] +4 ATK  [2] +3 DEF  [3] +20 Max HP")
        valid_choices = ["1", "2", "3", "0"]
        if player.shrine_tithe_paid:
            print("Shrine Tithe: already paid this run.")
        else:
            print(f"[4] Pay 100 G Dawnbringer Tithe (you have {player.gold} G)")
            valid_choices.insert(3, "4")
        print("[0] Leave for later")
        choice = prompt_choice("> ", valid_choices)
        if choice == "0":
            print(Color.wrap("You step back. The shrine awaits your return.", Color.DIM))
            return
        if choice == "4":
            try:
                self._print_events(self.state.pay_dawnbringer_tithe(room))
            except GameError as exc:
                print(Color.wrap(str(exc), Color.RED))
            return
        mapping = {"1": "atk", "2": "def", "3": "hp"}
        try:
            self._print_events(self.state.use_shrine(room, mapping[choice]))
        except GameError as exc:
            print(Color.wrap(str(exc), Color.RED))

    def _prompt_ascend(self) -> None:
        assert self.state.floor is not None
        next_floor = self.state.floor.floor_number + 1
        next_biome = self.state.data.biomes[min(next_floor, MAX_FLOORS)]
        if prompt_choice(f"Ascend to Floor {next_floor} ({next_biome.name})? (y/n): ", ["y", "n"]) == "y":
            events = self.state.ascend_floor()
            for ev in events:
                if ev.kind == "ascend":
                    col = Color.from_name(ev.payload.get("color", "white"))
                    print(Color.wrap("\n" + ev.message, col, Color.BOLD))
                else:
                    self._print_events([ev])
        else:
            print(Color.wrap("You stay on this floor. Press [U] on '>' whenever you're ready to ascend.", Color.DIM))

    def _shop_menu(self, shop: ShopSystem) -> None:
        p = self.state.player
        print(divider("="))
        print(Color.wrap("TRAVELING MERCHANT: 'Rare wares for brave climbers!'", Color.YELLOW, Color.BOLD))
        while True:
            print(f"\nYour Gold: {Color.wrap(str(p.gold), Color.YELLOW)} G")
            print("[1] Buy Items  [2] Sell Items  [0] Leave Shop")
            action = prompt_choice("> ", ["1", "2", "0"])
            if action == "0":
                print("Merchant: 'Stay alive up there!'")
                return
            if action == "1":
                print("\nMerchant Stock:")
                for idx, (item, qty) in enumerate(shop.stock, start=1):
                    stock_label = Color.wrap("SOLD OUT", Color.DIM) if qty <= 0 else f"Stock: {qty}"
                    print(f"  {idx}. {colored_item_name(item)} ({item.item_type.value}) - {item.price} G | {stock_label}")
                    print(f"      {Color.wrap(item.description, Color.DIM)}")
                print("  0. Back")
                pick = prompt_int("Buy which item? ", 0, len(shop.stock))
                if pick == 0:
                    continue
                _, available = shop.stock[pick - 1]
                if available <= 0:
                    print(Color.wrap("That item is sold out!", Color.RED))
                    continue
                qty = prompt_int(f"How many (1-{available})? ", 1, available)
                try:
                    item, cost = shop.buy(p, pick - 1, qty)
                    print(Color.wrap(f"Purchased {qty}x {item.name} for {cost} G!", Color.GREEN))
                except GameError as exc:
                    print(Color.wrap(str(exc), Color.RED))
            else:
                slots = p.inventory.sorted_slots()
                if not slots:
                    print(Color.wrap("Your backpack is empty.", Color.YELLOW))
                    continue
                print("\nYour Items:")
                for idx, slot in enumerate(slots, start=1):
                    print(f"  {idx}. {colored_item_name(slot.item)} x{slot.quantity} -> Sell: {slot.item.sell_price()} G each")
                print("  0. Back")
                pick = prompt_int("Sell which item? ", 0, len(slots))
                if pick == 0:
                    continue
                slot = slots[pick - 1]
                qty = prompt_int(f"Sell how many (1-{slot.quantity})? ", 1, slot.quantity)
                try:
                    item, earned = shop.sell(p, slot.item.item_id, qty)
                    print(Color.wrap(f"Sold {qty}x {item.name} for +{earned} G.", Color.GREEN))
                except GameError as exc:
                    print(Color.wrap(str(exc), Color.RED))

    def _crafting_menu(self) -> None:
        p = self.state.player
        recipes = self.state.data.recipes
        while True:
            print(divider("="))
            print(Color.wrap("FIELD FORGE & ALCHEMY BENCH", Color.CYAN, Color.BOLD))
            print(f"Your Gold: {p.gold} G | Backpack: {len(p.inventory.slots)}/{p.inventory.capacity}")
            for idx, recipe in enumerate(recipes, start=1):
                result = self.state.data.items[recipe.result_item_id]
                ready = CraftingSystem.can_craft(p, recipe)
                badge = Color.wrap("[READY]", Color.GREEN) if ready else Color.wrap("[MISSING]", Color.DIM)
                reqs = ", ".join(
                    f"{self.state.data.items[iid].name} ({p.inventory.count(iid)}/{need})"
                    for iid, need in recipe.ingredients.items()
                )
                print(f"  {idx}. {colored_item_name(result)} {badge} | Cost: {recipe.gold_cost} G")
                print(f"      Needs: {reqs}")
            print("  0. Close Bench")

            pick = prompt_int("Craft which recipe? ", 0, len(recipes))
            if pick == 0:
                return
            try:
                result = CraftingSystem.craft(p, recipes[pick - 1], self.state.data)
                print(Color.wrap(f"Successfully forged {result.name}!", Color.YELLOW, Color.BOLD))
            except GameError as exc:
                print(Color.wrap(str(exc), Color.RED))

    def _inventory_menu(self) -> None:
        p = self.state.player
        while True:
            print(divider("="))
            print(Color.wrap(
                f"BUILD, RELICS & INVENTORY ({len(p.inventory.slots)}/{p.inventory.capacity} slots)",
                Color.CYAN, Color.BOLD,
            ))
            print(
                f"  Level {p.level} {self._class_label(p)} | XP {progress_bar(p.xp, p.xp_to_next_level(), 14, Color.YELLOW)} | "
                f"Crit {int(round(p.crit_chance * 100))}% | Attack Elem: {p.attack_element().value}"
            )
            for slot_type, gear in p.equipment.items():
                label = colored_item_name(gear) if gear else Color.wrap("None", Color.DIM)
                print(f"  {slot_type.value:<10}: {label}")
            if p.relics:
                relic_names = ", ".join(self.state.data.relics[r].name for r in p.relics if r in self.state.data.relics)
                print(f"  Relics    : {Color.wrap(relic_names, Color.MAGENTA, Color.BOLD)}")
            else:
                print(f"  Relics    : {Color.wrap('None (Defeat Floor Bosses to claim)', Color.DIM)}")
            print(divider("-"))

            slots = p.inventory.sorted_slots()
            if not slots:
                print("  Backpack is empty.")
                return
            for idx, slot in enumerate(slots, start=1):
                print(f"  {idx}. {colored_item_name(slot.item)} ({slot.item.item_type.value}) x{slot.quantity} - {slot.item.description}")
            print("  0. Close Inventory")

            pick = prompt_int("Select item to use/equip: ", 0, len(slots))
            if pick == 0:
                return
            item = slots[pick - 1].item
            if item.item_type == ItemType.CONSUMABLE:
                try:
                    _, healed_hp, healed_mp = p.use_consumable(item.item_id)
                    if healed_hp:
                        print(Color.wrap(f"Restored {healed_hp} HP.", Color.GREEN))
                    if healed_mp:
                        print(Color.wrap(f"Restored {healed_mp} MP.", Color.BLUE))
                except GameError as exc:
                    print(Color.wrap(str(exc), Color.RED))
            elif item.item_type in p.equipment:
                try:
                    prev = p.equip(item)
                    swapped = f" (unequipped {prev.name})" if prev else ""
                    print(Color.wrap(f"Equipped {item.name}{swapped}!", Color.GREEN))
                except GameError as exc:
                    print(Color.wrap(str(exc), Color.RED))
            else:
                print(Color.wrap("Materials are used at the Crafting Bench ([C]).", Color.YELLOW))

    def _quest_menu(self) -> None:
        p = self.state.player
        print(divider("="))
        print(Color.wrap("ACTIVE QUESTS", Color.YELLOW, Color.BOLD))
        for idx, q in enumerate(p.quests, start=1):
            if q.claimed:
                status = Color.wrap("[CLAIMED]", Color.DIM)
            elif q.completed:
                status = Color.wrap("[COMPLETE - CLAIMABLE]", Color.GREEN, Color.BOLD)
            else:
                status = f"[{q.progress}/{q.goal}]"
            print(f"  {idx}. {q.title} {status}")
            item_txt = ""
            if q.reward_item_id and q.reward_item_id in self.state.data.items:
                item_txt = f", {colored_item_name(self.state.data.items[q.reward_item_id])}"
            print(f"      {q.description} (Reward: {q.reward_gold}G, {q.reward_xp} XP{item_txt})")

        if any(q.completed and not q.claimed for q in p.quests):
            if prompt_choice("\nClaim all completed quest rewards? (y/n): ", ["y", "n"]) == "y":
                self._print_events(self.state.claim_completed_quests())

    def _show_log(self) -> None:
        print(divider("-"))
        print(Color.wrap("RECENT ADVENTURE LOG", Color.CYAN, Color.BOLD))
        for entry in self.state.logger.recent(12):
            print(" ", entry)

    def _victory_screen(self) -> None:
        p = self.state.player
        print(divider("=", 60, Color.YELLOW))
        print(Color.wrap("CONGRATULATIONS! YOU CONQUERED THE IRON SPIRE!", Color.YELLOW, Color.BOLD))
        print(f"Hero: {p.name} (Lv.{p.level} {p.role.title()}) | Seed: {self.state.seed}")
        print(f"Enemies Slain: {p.enemies_slain} | Bosses Slain: {p.bosses_slain} | Final Gold: {p.gold} G")
        if p.relics:
            relic_names = ", ".join(self.state.data.relics[r].name for r in p.relics if r in self.state.data.relics)
            print(f"Relics: {relic_names}")
        print(divider("=", 60, Color.YELLOW))

    def _game_over_screen(self) -> None:
        assert self.state.floor is not None
        p = self.state.player
        print(divider("=", 60, Color.RED))
        print(Color.wrap("YOU HAVE FALLEN IN THE IRON SPIRE...", Color.RED, Color.BOLD))
        print(
            f"Reached Floor {self.state.floor.floor_number} ({self.state.floor.biome.name}) | "
            f"Level {p.level} | Enemies Slain: {p.enemies_slain} | Seed: {self.state.seed}"
        )
        print(divider("=", 60, Color.RED))
