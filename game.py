import sys
from queue import Empty, Queue
from threading import Thread

import pygame
from pygame.locals import KEYDOWN, K_ESCAPE

from ai.minimax_player import DIFFICULTY_LABELS, SearchStats
from config import BLACK, BLUE, WHITE
from connect_game import ConnectGame
from events import MouseClickEvent, MouseHoverEvent, bus
from game_board import GameBoard
from game_data import GameData
from game_renderer import GameRenderer

# Zustände der Hauptschleife
MENU = 0
PLAYING = 1
PAUSED = 2
GAME_OVER = 3

_MODE_BUTTONS = {
    "human": pygame.Rect(60, 260, 270, 58),
    "computer": pygame.Rect(370, 260, 270, 58),
}
_DIFFICULTY_BUTTONS = {
    "easy": pygame.Rect(75, 365, 165, 58),
    "medium": pygame.Rect(267, 365, 165, 58),
    "hard": pygame.Rect(459, 365, 165, 58),
}


def quit_game():
    pygame.quit()
    sys.exit()


def text_objects(text, font, color):
    return font.render(text, True, color)


def draw_text(screen, text, center, size, color=WHITE):
    font = pygame.font.SysFont("monospace", size)
    surface = text_objects(text, font, color)
    screen.blit(surface, surface.get_rect(center=center))


def draw_button(screen, rect, label, selected=False):
    mouse_over = rect.collidepoint(pygame.mouse.get_pos())
    fill = BLUE if selected else ((55, 55, 55) if mouse_over else BLACK)
    pygame.draw.rect(screen, fill, rect, border_radius=8)
    pygame.draw.rect(screen, WHITE, rect, 2, border_radius=8)
    draw_text(screen, label, rect.center, 23)


def main_menu(screen, settings):
    """Lässt Spielmodus und Schwierigkeit vor dem Start auswählen."""
    clock = pygame.time.Clock()

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                quit_game()
            if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
                continue

            for mode, rect in _MODE_BUTTONS.items():
                if rect.collidepoint(event.pos):
                    settings["mode"] = mode
            for difficulty, rect in _DIFFICULTY_BUTTONS.items():
                if rect.collidepoint(event.pos):
                    settings["difficulty"] = difficulty

            if pygame.Rect(245, 490, 210, 62).collidepoint(event.pos):
                return settings
            if pygame.Rect(275, 580, 150, 48).collidepoint(event.pos):
                quit_game()

        screen.fill(BLACK)
        draw_text(screen, "VIER GEWINNT", (350, 115), 55)
        draw_text(screen, "Spielmodus", (350, 220), 28)
        draw_button(screen, _MODE_BUTTONS["human"], "2 SPIELER", settings["mode"] == "human")
        draw_button(
            screen,
            _MODE_BUTTONS["computer"],
            "GEGEN COMPUTER",
            settings["mode"] == "computer",
        )
        draw_text(screen, "Schwierigkeit", (350, 330), 26)
        for difficulty, rect in _DIFFICULTY_BUTTONS.items():
            label = DIFFICULTY_LABELS[difficulty].upper()
            draw_button(screen, rect, label, settings["difficulty"] == difficulty)
        draw_button(screen, pygame.Rect(245, 490, 210, 62), "SPIEL STARTEN", True)
        draw_button(screen, pygame.Rect(275, 580, 150, 48), "BEENDEN")
        pygame.display.flip()
        clock.tick(60)


def reset_game(data, game=None):
    data.game_over = False
    data.paused = False
    data.turn = 0
    data.last_move_row = []
    data.last_move_col = []
    data.game_board = GameBoard()
    data.action = None
    if game is not None:
        game.renderer.reset_status()


def play_game(screen, game, data):
    """Verarbeitet Eingaben; die KI rechnet nebenbei in einem Hintergrundthread."""
    game.print_board()
    game.draw()
    pygame.display.flip()

    clock = pygame.time.Clock()
    ai_results = Queue()
    ai_thinking = False
    pause_after_ai = False

    while True:
        if data.game_over:
            return GAME_OVER
        if data.paused:
            return PAUSED

        computer_turn = data.game_mode == "computer" and data.current_player == 2
        if computer_turn and not ai_thinking:
            ai_thinking = True

            def calculate_ai_move():
                try:
                    column = game.choose_ai_move(game.ai_player, data.difficulty)
                    stats = getattr(game.ai_player, "last_stats", None)
                    ai_results.put((column, stats, None))
                except Exception as error:
                    ai_results.put((None, None, error))

            Thread(target=calculate_ai_move, name="connect-four-ai", daemon=True).start()

        if ai_thinking:
            try:
                column, stats, error = ai_results.get_nowait()
            except Empty:
                pass
            else:
                ai_thinking = False
                if error is not None:
                    raise error
                if not game.play_move(column):
                    raise RuntimeError(f"AI returned an unusable move: {column}")
                print_ai_move(stats, column, data.difficulty)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game.quit()

            if event.type == KEYDOWN:
                if event.key == K_ESCAPE and not data.game_over:
                    if ai_thinking:
                        # Die laufende Suche fertigstellen, bevor das Brett pausiert.
                        pause_after_ai = True
                    else:
                        data.paused = True
                        return PAUSED
                # Rückgängig bleibt im bestehenden Zwei-Spieler-Modus verfügbar.
                elif (
                    event.key == pygame.K_z
                    and data.game_mode == "human"
                    and pygame.key.get_mods() & pygame.KMOD_CTRL
                ):
                    bus.emit("game:undo", game)

            computer_turn = data.game_mode == "computer" and data.current_player == 2
            if not data.game_over and not data.paused and not computer_turn:
                if event.type == pygame.MOUSEMOTION:
                    bus.emit("mouse:hover", game.renderer, MouseHoverEvent(event.pos[0]))
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    bus.emit("mouse:click", game, MouseClickEvent(event.pos[0]))

            if data.game_over:
                return GAME_OVER

        if pause_after_ai and not ai_thinking:
            data.paused = True
            return PAUSED

        pygame.display.update()
        clock.tick(60)


def print_ai_move(stats: SearchStats | None, column: int, difficulty: str):
    """Gibt nach jedem Computerzug die geforderten Suchdaten aus."""
    label = DIFFICULTY_LABELS.get(difficulty, difficulty)
    if stats is None:
        print(
            f"Computerzug | Stufe: {label} | Spalte: {column + 1} "
            "| Suchtiefe: unbekannt | Untersuchte Knoten: unbekannt "
            "| Rechenzeit: unbekannt"
        )
        return

    print(
        f"Computerzug | Stufe: {label} | Spalte: {column + 1} "
        f"| Suchtiefe: {stats.depth} | Untersuchte Knoten: {stats.nodes} "
        f"| Rechenzeit: {stats.elapsed_seconds:.3f} s"
    )


def show_pause_menu(screen, game, data):
    clock = pygame.time.Clock()
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game.quit()
            if event.type == KEYDOWN and event.key == K_ESCAPE:
                data.paused = False
                return PLAYING
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if pygame.Rect(130, 410, 190, 58).collidepoint(event.pos):
                    reset_game(data, game)
                    return PLAYING
                if pygame.Rect(380, 410, 190, 58).collidepoint(event.pos):
                    data.paused = False
                    game.renderer.reset_status()
                    return PLAYING
                if pygame.Rect(275, 500, 150, 55).collidepoint(event.pos):
                    reset_game(data, game)
                    return MENU

        screen.fill(BLACK)
        draw_text(screen, "PAUSE", (350, 250), 55)
        draw_button(screen, pygame.Rect(130, 410, 190, 58), "NEUSTART")
        draw_button(screen, pygame.Rect(380, 410, 190, 58), "WEITER")
        draw_button(screen, pygame.Rect(275, 500, 150, 55), "MENÜ")
        pygame.display.flip()
        clock.tick(60)


def show_end_menu(screen, game, data):
    clock = pygame.time.Clock()
    # Das Hintergrundbild wird pro Frame neu gezeichnet, damit der Schleier
    # nicht immer dunkler wird und der Endstand sichtbar bleibt.
    background = screen.copy()
    overlay = pygame.Surface(data.size, pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 110))

    winner = data.game_board.get_winner()
    if winner is None:
        result_text = "Unentschieden"
    elif data.game_mode == "computer":
        result_text = "Spieler hat gewonnen" if winner == 1 else "Computer hat gewonnen"
    else:
        result_text = f"Spieler {winner} hat gewonnen"

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game.quit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if pygame.Rect(130, 450, 190, 58).collidepoint(event.pos):
                    reset_game(data, game)
                    return PLAYING
                if pygame.Rect(380, 450, 190, 58).collidepoint(event.pos):
                    reset_game(data, game)
                    return MENU

        screen.blit(background, (0, 0))
        screen.blit(overlay, (0, 0))
        draw_text(screen, result_text, (350, 330), 38)
        draw_button(screen, pygame.Rect(130, 450, 190, 58), "NEUSTART")
        draw_button(screen, pygame.Rect(380, 450, 190, 58), "MENÜ")
        pygame.display.flip()
        clock.tick(60)


def main():
    pygame.init()
    data = GameData()
    screen = pygame.display.set_mode(data.size)
    pygame.display.set_caption("Vier gewinnt")

    state = MENU
    game = None
    settings = {"mode": "human", "difficulty": "easy"}

    while True:
        if state == MENU:
            settings = main_menu(screen, settings)
            reset_game(data)
            data.game_mode = settings["mode"]
            data.difficulty = settings["difficulty"]
            mode_label = "Gegen Computer" if data.game_mode == "computer" else "2 Spieler"
            difficulty_label = DIFFICULTY_LABELS[data.difficulty]
            if data.game_mode == "computer":
                pygame.display.set_caption(
                    f"Vier gewinnt | {mode_label} | {difficulty_label}"
                )
            else:
                pygame.display.set_caption(f"Vier gewinnt | {mode_label}")
            screen.fill(BLACK)
            game = ConnectGame(data, GameRenderer(screen, data))
            state = PLAYING
        elif state == PLAYING:
            state = play_game(screen, game, data)
        elif state == PAUSED:
            state = show_pause_menu(screen, game, data)
        elif state == GAME_OVER:
            state = show_end_menu(screen, game, data)


if __name__ == "__main__":
    main()
