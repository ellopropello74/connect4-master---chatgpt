# Vier gewinnt

Ein pygame-Spiel für zwei Personen oder eine Person gegen den Computer. Die
Spielregeln sind von pygame getrennt und können unabhängig von der Oberfläche
verwendet werden.

## Starten

Benötigt Python 3.10 oder neuer. Im Projektordner:

~~~bash
python -m pip install -r requirements.txt
python main.py
~~~

Im Hauptmenü lassen sich „2 Spieler“ oder „Gegen Computer“ sowie Leicht, Mittel
oder Schwer auswählen. Im Computermodus beginnt immer der Mensch. Während der
Computer rechnet, verarbeitet das Fenster weiter Ereignisse. Nach jedem
Computerzug werden Stufe, Spalte, erreichte Suchtiefe, Knotenanzahl und
Rechenzeit in der Konsole ausgegeben.

## Aufbau

- `main.py`: Programmeinstieg.
- `game.py`: Menüs, pygame-Ereignisse und Spielzustände.
- `connect_game.py`: verbindet Oberfläche, Regeln und KI-Schnittstelle.
- `game_board.py`: Brettzustand, legale Züge, Simulation, Sieg und Remis.
- `ai_interface.py`: Protokoll und erlaubte Schwierigkeitswerte der KI.
- `ai/minimax_player.py`: Minimax, Alpha-Beta-Pruning, Bewertungsfunktion und
  Suchparameter der Stufen.
- `game_data.py`, `game_renderer.py`, `assets.py`, `config.py`: Laufzeitdaten,
  Darstellung und Ressourcen.

## Spielbrett und KI

Das Brett enthält standardmäßig sechs Zeilen und sieben Spalten. Zeile 0 ist
unten, Spalte 0 links. Die Zellen enthalten 0 (leer), 1 (rot) oder 2 (gelb).
Spalten werden in der Oberfläche von 1 bis 7 angezeigt; die Python-Schnittstelle
verwendet nullbasierte Indizes.

Die KI prüft zuerst sofortige Gewinnzüge und einzelne direkte Drohungen des
Gegners. Danach sucht sie mit iterativ vertieftem Minimax und Alpha-Beta-Pruning.
Die Bewertungsfunktion betrachtet offene Viererreihen, verbundene Steine,
spielbare Gewinnfelder und gegnerische Drohungen. Die Einstellungen für
Suchtiefe und Zeitbudget aller Stufen stehen gesammelt in
`DIFFICULTY_SETTINGS` in `ai/minimax_player.py`. Die Suche verwendet nur die
Python-Standardbibliothek und pygame.

Die vorbereitete Schnittstelle kann unabhängig von der Oberfläche benutzt
werden:

~~~python
from ai.minimax_player import MinimaxPlayer

column = MinimaxPlayer().choose_move(board, player=2, difficulty="medium")
~~~

`GameBoard` bietet unter anderem `get_valid_moves()`, `copy()`,
`simulate_move(column, player)`, `play_move(column, player)`,
`winning_move(player)`, `get_winner()` und `is_terminal()`. Ungültige Züge lösen
bei `play_move` und `simulate_move` einen `ValueError` aus.

## Tests

Die KI-Beispiele und Abbrüche bei kurzen Zeitbudgets lassen sich mit der
Python-Standardbibliothek prüfen:

~~~bash
python -m unittest discover -s tests -v
~~~
