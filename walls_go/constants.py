BOARD_SIZES = [7, 20, 30, 40, 50, 60, 80, 100]
ALL_PLAYER_COLORS = ["red", "blue", "green", "yellow"]
PLAYER_COLORS = {
    "red": "#d62828",
    "blue": "#1d4ed8",
    "green": "#2f855a",
    "yellow": "#d69e2e",
}
PIECE_NAMES = ["Piece I", "Piece II", "Piece III", "Piece IV"]
PIECE_MARKS = ["I", "II", "III", "IV"]


def tokens_per_player(player_count):
    return 4 if player_count == 2 else 2


def default_wall_count(board_size):
    return board_size * 3
