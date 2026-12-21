from typing import Any, Optional, Union

import pygame
from pygame import mixer
from pygame.font import FontType
from pygame.ftfont import Font
from pygame.gfxdraw import aacircle, filled_circle

from assets import (black_coin, disc_drop_1, disc_drop_2, event_sound,
                    red_coin, yellow_coin)
from config import BLACK, BLUE, RED, WHITE, YELLOW
from events import GameOver, MouseHoverEvent, PieceDropEvent, bus
from game_data import GameData


@bus.on("piece:drop")
def on_piece_drop(event: PieceDropEvent):
    if event.side == 1:
        mixer.music.load(disc_drop_1)
        mixer.music.play(0)

    if event.side == 2:
        mixer.music.load(disc_drop_2)
        mixer.music.play(0)


class GameRenderer:

    game_data: GameData
    label: Optional[Any]
    myfont: Union[None, Font, FontType]

    def __init__(self, screen, game_data: GameData):
        self.myfont = pygame.font.SysFont("monospace", 75)
        self.label = self.myfont.render("4wins!!", 1, WHITE)
        screen.blit(self.label, (40, 10))
        self.screen = screen
        self.game_data = game_data

        pygame.display.set_caption("4wins | Joel Laux")
        pygame.display.update()

    @bus.on("mouse:hover")
    def on_mouse_move(self, event: MouseHoverEvent):
        posx = event.posx

        pygame.draw.rect(
            self.screen, BLACK, (0, 0, self.game_data.width, self.game_data.sq_size)
        )
        self.draw_coin(
            self.game_data,
            posx - (self.game_data.sq_size / 2),
            int(self.game_data.sq_size) - self.game_data.sq_size + 5,
        )

    def draw_red_coin(self, x, y):
        self.screen.blit(red_coin, (x, y))

    def draw_yellow_coin(self, x, y):
        self.screen.blit(yellow_coin, (x, y))

    def draw_black_coin(self, x, y):
        self.screen.blit(black_coin, (x, y))

    def draw_coin(self, game_data, x, y):
        if game_data.turn == 0:
            self.screen.blit(red_coin, (x, y))
        else:
            self.screen.blit(yellow_coin, (x, y))

    def draw(self, game_data: GameData):
        self.draw_board(game_data.game_board)

    def reset_status(self):
        """Setzt die Überschrift nach einem Neustart zurück."""
        self.myfont = pygame.font.SysFont("monospace", 75)
        self.label = self.myfont.render("4wins!!", 1, WHITE)
        pygame.draw.rect(
            self.screen,
            BLACK,
            (0, 0, self.game_data.width, self.game_data.sq_size),
        )
        self.screen.blit(self.label, (40, 10))

    @bus.on("game:over")
    def on_game_over(self, event: GameOver):
        color = None

        if event.winner == 1:
            color = RED
        if event.winner == 2:
            color = YELLOW

        if not event.was_tie:
            if self.game_data.game_mode == "computer" and event.winner == 2:
                winner_text = "Computer hat gewonnen"
            elif self.game_data.game_mode == "computer" and event.winner == 1:
                winner_text = "Spieler hat gewonnen"
            else:
                winner_text = f"Spieler {event.winner} hat gewonnen"
            self.myfont = pygame.font.SysFont("monospace", 36)
            self.label = self.myfont.render(winner_text, 1, color)
            self.screen.blit(self.label, (40, 24))

            # Draw the black line through the winning pieces
            if event.winning_pieces:
                # Determine the orientation of the winning pieces
                start_pos = event.winning_pieces[0]
                end_pos = event.winning_pieces[-1]
                
                # Calculate the center positions of the first and last winning pieces
                # Adjust the y-coordinate to match the actual board position
                start_x = int(start_pos[1] * self.game_data.sq_size + self.game_data.sq_size / 2)
                start_y = int(self.game_data.height - (start_pos[0] * self.game_data.sq_size + self.game_data.sq_size / 2))
                end_x = int(end_pos[1] * self.game_data.sq_size + self.game_data.sq_size / 2)
                end_y = int(self.game_data.height - (end_pos[0] * self.game_data.sq_size + self.game_data.sq_size / 2))
                
                # Draw the line with a thickness of 10 pixels
                pygame.draw.line(self.screen, BLACK, (start_x, start_y), (end_x, end_y), 10)

            mixer.music.load(event_sound)
            mixer.music.play(0)
        else:
            mixer.music.load(event_sound)
            mixer.music.play(0)
            self.myfont = pygame.font.SysFont("monospace", 36)
            self.label = self.myfont.render("Unentschieden", 1, WHITE)
            self.screen.blit(self.label, (40, 24))

    def draw_board(self, board):

        sq_size = 100
        height = self.game_data.height
        radius = int(sq_size / 2 - 5)

        for c in range(board.cols):
            for r in range(board.rows):
                pygame.draw.rect(
                    self.screen,
                    BLUE,
                    (c * sq_size, (r + 1) * sq_size, sq_size, sq_size),
                )
                aacircle(
                    self.screen,
                    int(c * sq_size + sq_size / 2),
                    int((r + 1) * sq_size + sq_size / 2),
                    radius,
                    BLACK,
                )
                filled_circle(
                    self.screen,
                    int(c * sq_size + sq_size / 2),
                    int((r + 1) * sq_size + sq_size / 2),
                    radius,
                    BLACK,
                )

        for c in range(board.cols):
            for r in range(board.rows):
                if board.board[r][c] == 1:
                    self.draw_red_coin(
                        int(c * sq_size) + 5, height - int(r * sq_size + sq_size - 5)
                    )

                elif board.board[r][c] == 2:
                    self.draw_yellow_coin(
                        int(c * sq_size) + 5, height - int(r * sq_size + sq_size - 5)
                    )

        pygame.display.update()
