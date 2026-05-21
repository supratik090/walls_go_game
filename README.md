# Walls Go Python

Fresh Python/Tkinter implementation of a Walls Go style game with:

- `2`, `3`, or `4` total players
- Mixed seats such as `1 human vs 3 computers`
- Board sizes from `7x7` up to `100x100`
- A staged flow: match setup, board setup, then play
- Human color selection from the setup stage
- Roman numeral pieces: `I`, `II`, `III`, `IV`
- Fort-style player-colored walls
- Undo / Redo
- Hint suggestions with danger-zone highlighting

## Run

```bash
python3 main.py
```

Project structure:

- `walls_go/game_state.py`: rules, board state, scoring, game-over checks
- `walls_go/ai.py`: hint/computer move evaluation
- `walls_go/ui.py`: Tkinter app and rendering
- `walls_go/constants.py`: shared constants
- `walls_go/types.py`: shared value objects

## Controls

- Stage 1: choose player count, game type, color, and board size.
- During setup, left click empty cells to place starting pieces.
- During play, left click one of your pieces.
- Left click a highlighted destination to choose the move.
- Left click between cells to place a fort wall and finish the turn.
- Right click to cancel the current selection.

## Notes

- This version follows the commonly published Wall Go flow: place starting pieces, move one piece up to two steps, then place one wall.
- In 2-player games, each player gets 4 pieces. In 3-player and 4-player games, each player gets 2 pieces.
- Because the requested boards are much larger than the original 7x7 game, each player gets walls equal to the board size.
- Walls are rendered in the color of the player who placed them.
- The computer player uses phase-based heuristics: early expansion, mid-game pressure, and late territory sealing.
- The hint system can highlight a threatened mixed region and suggest a defensive wall placement.
- The app uses a scrollable board so large sizes remain playable.
