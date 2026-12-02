"""Entry point for Chronicles of the Iron Spire (Modular Edition)."""

from core.data_loader import load_game_data
from core.game_state import GameState
from ui.cli import TerminalUI


def main() -> None:
    data = load_game_data()
    state = GameState(data)
    TerminalUI(state).start()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nInterrupted. Goodbye!")
