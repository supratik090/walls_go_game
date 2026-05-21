import copy
from collections import deque

from walls_go.constants import ALL_PLAYER_COLORS, default_wall_count, tokens_per_player


class GameState:
    def __init__(self, size=20, player_count=2, human_players=None):
        if human_players is None:
            human_players = ["red", "blue"]
        self.size = size
        self.player_count = max(2, min(4, player_count))
        self.active_players = ALL_PLAYER_COLORS[: self.player_count]
        self.human_players = [color for color in human_players if color in self.active_players]
        self.ai_players = [color for color in self.active_players if color not in self.human_players]
        self.tokens_per_player = tokens_per_player(self.player_count)
        self.walls_per_player = default_wall_count(size)
        self.reset()

    def reset(self):
        self.phase = "setup"
        self.current_player = self.active_players[0]
        self.tokens = {color: [] for color in self.active_players}
        self.wall_counts = {color: self.walls_per_player for color in self.active_players}
        self.h_walls = {}
        self.v_walls = {}
        self.winner = None
        self.game_over_reason = None
        self.last_hint = None

    def clone(self):
        return copy.deepcopy(self)

    def is_human_player(self, color):
        return color in self.human_players

    def movement_limit(self, color, token_index):
        if self.is_human_player(color):
            return token_index + 1
        return 2

    def place_start_token(self, row, col):
        if self.phase != "setup":
            return False, "Setup phase is already finished."
        if not self.is_inside(row, col):
            return False, "Position is outside the board."
        if self.is_occupied(row, col):
            return False, "That tile is already occupied."
        self.tokens[self.current_player].append((row, col))
        if self._setup_complete():
            self.phase = "play"
            self.current_player = self.active_players[0]
            self.current_player = self._find_next_player_with_turn(self.current_player, include_current=True) or self.current_player
            return True, f"All starting tokens placed. {self.current_player.title()} starts the match."
        self._advance_setup_turn()
        return True, f"{self.current_player.title()} places next token."

    def move_then_wall(self, token_index, destination, orientation, wall_position):
        if self.phase != "play":
            return False, "The match is not in the play phase."
        origin = self.tokens[self.current_player][token_index]
        legal_moves = self.get_legal_moves(self.current_player, token_index)
        if destination != origin and destination not in legal_moves:
            return False, "Illegal move for the selected token."
        if self.wall_counts[self.current_player] <= 0:
            return False, "No walls left for this player."
        if not self.can_place_wall(orientation, wall_position, anchor_cell=destination):
            return False, "Illegal wall placement."

        self.tokens[self.current_player][token_index] = destination
        self.place_wall(orientation, wall_position)
        self.wall_counts[self.current_player] -= 1
        self.last_hint = None
        self._finish_turn()
        return True, "Turn completed."

    def apply_turn_action(self, action):
        return self.move_then_wall(
            action.token_index,
            action.destination,
            action.wall_orientation,
            action.wall_position,
        )

    def skip_current_player_if_needed(self):
        if self.phase != "play":
            return None
        if self.has_any_turn(self.current_player):
            return None
        next_player = self._find_next_player_with_turn(self.current_player)
        if next_player is None:
            self._finish_game()
            return "No players can act. Game over."
        skipped = self.current_player
        self.current_player = next_player
        return f"{skipped.title()} had no legal turn and was skipped."

    def _finish_turn(self):
        if self.check_game_end():
            self._finish_game()
            return
        next_player = self._find_next_player_with_turn(self.current_player)
        if next_player is None:
            self._finish_game()
            return
        self.current_player = next_player

    def _finish_game(self):
        self.phase = "gameover"
        self.game_over_reason = self.game_over_reason or self.get_game_end_reason()
        scores = self.compute_scores()
        if not scores:
            self.winner = []
            return
        best_score = max(scores.values())
        self.winner = [color for color, score in scores.items() if score == best_score]

    def _setup_complete(self):
        return all(len(self.tokens[color]) >= self.tokens_per_player for color in self.active_players)

    def _advance_setup_turn(self):
        for offset in range(1, len(self.active_players) + 1):
            color = self.active_players[(self.active_players.index(self.current_player) + offset) % len(self.active_players)]
            if len(self.tokens[color]) < self.tokens_per_player:
                self.current_player = color
                return

    def _next_player(self, color):
        current_index = self.active_players.index(color)
        return self.active_players[(current_index + 1) % len(self.active_players)]

    def _find_next_player_with_turn(self, starting_from, include_current=False):
        color = starting_from
        if include_current and self.has_any_turn(color):
            return color
        for _ in range(len(self.active_players) - 1):
            color = self._next_player(color)
            if self.has_any_turn(color):
                return color
        return None

    def is_inside(self, row, col):
        return 0 <= row < self.size and 0 <= col < self.size

    def is_occupied(self, row, col):
        return any((row, col) in positions for positions in self.tokens.values())

    def occupied_map(self):
        mapping = {}
        for color, positions in self.tokens.items():
            for index, pos in enumerate(positions):
                mapping[pos] = (color, index)
        return mapping

    def iter_regions(self):
        occupied = self.occupied_map()
        visited = set()

        for row in range(self.size):
            for col in range(self.size):
                if (row, col) in visited:
                    continue
                queue = deque([(row, col)])
                cells = []
                colors = set()
                tokens = []
                visited.add((row, col))

                while queue:
                    current = queue.popleft()
                    cells.append(current)
                    occupant = occupied.get(current)
                    if occupant:
                        colors.add(occupant[0])
                        tokens.append((occupant[0], occupant[1], current))
                    for nxt in self.neighbors(*current):
                        if nxt not in visited:
                            visited.add(nxt)
                            queue.append(nxt)

                yield {
                    "cells": cells,
                    "colors": colors,
                    "tokens": tokens,
                    "size": len(cells),
                }

    def region_for_position(self, position):
        for region in self.iter_regions():
            if position in region["cells"]:
                return region
        return None

    def region_pressure(self, region, perspective):
        enemy_tokens = [token for token in region["tokens"] if token[0] != perspective]
        own_tokens = [token for token in region["tokens"] if token[0] == perspective]
        enemy_mobility = 0
        for color, index, _pos in enemy_tokens:
            enemy_mobility += len(self.get_legal_moves(color, index))
        own_mobility = 0
        for color, index, _pos in own_tokens:
            own_mobility += len(self.get_legal_moves(color, index))
        return enemy_mobility - own_mobility

    def most_dangerous_region(self, perspective):
        best_region = None
        best_score = None

        for region in self.iter_regions():
            if perspective not in region["colors"]:
                continue
            if len(region["colors"]) <= 1:
                continue
            enemy_count = len([token for token in region["tokens"] if token[0] != perspective])
            own_count = len([token for token in region["tokens"] if token[0] == perspective])
            pressure = self.region_pressure(region, perspective)
            score = region["size"] + pressure * 2 + enemy_count * 6 - own_count * 2
            if best_score is None or score > best_score:
                best_score = score
                best_region = region

        return best_region

    def adjacent_wall_slots(self, cell):
        row, col = cell
        slots = []
        candidates = [
            ("h", (row - 1, col)),
            ("h", (row, col)),
            ("v", (row, col - 1)),
            ("v", (row, col)),
        ]
        for orientation, pos in candidates:
            if self.can_place_wall(orientation, pos):
                slots.append((orientation, pos))
        return slots

    def can_place_wall(self, orientation, pos, anchor_cell=None):
        row, col = pos
        if orientation == "h":
            legal = 0 <= row < self.size - 1 and 0 <= col < self.size and pos not in self.h_walls
        elif orientation == "v":
            legal = 0 <= row < self.size and 0 <= col < self.size - 1 and pos not in self.v_walls
        else:
            return False
        if not legal:
            return False
        if anchor_cell is None:
            return True
        return (orientation, pos) in self.adjacent_wall_slots(anchor_cell)

    def place_wall(self, orientation, pos):
        if orientation == "h":
            self.h_walls[pos] = self.current_player
        else:
            self.v_walls[pos] = self.current_player

    def blocks_move(self, a, b):
        r1, c1 = a
        r2, c2 = b
        if abs(r1 - r2) + abs(c1 - c2) != 1:
            return True
        if r2 == r1 + 1:
            return (r1, c1) in self.h_walls
        if r2 == r1 - 1:
            return (r2, c1) in self.h_walls
        if c2 == c1 + 1:
            return (r1, c1) in self.v_walls
        if c2 == c1 - 1:
            return (r1, c2) in self.v_walls
        return True

    def neighbors(self, row, col):
        result = []
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = row + dr, col + dc
            if self.is_inside(nr, nc) and not self.blocks_move((row, col), (nr, nc)):
                result.append((nr, nc))
        return result

    def get_legal_moves(self, color, token_index):
        origin = self.tokens[color][token_index]
        occupied = self.occupied_map()
        legal = {origin}
        frontier = deque([(origin, 0)])
        seen = {origin}
        max_distance = self.movement_limit(color, token_index)

        while frontier:
            current, distance = frontier.popleft()
            if distance == max_distance:
                continue
            for nxt in self.neighbors(*current):
                if nxt in seen:
                    continue
                if nxt in occupied and nxt != origin:
                    continue
                seen.add(nxt)
                legal.add(nxt)
                frontier.append((nxt, distance + 1))

        if origin in legal and not self._can_return_to_origin(origin):
            legal.remove(origin)
        return sorted(legal)

    def _can_return_to_origin(self, origin):
        for neighbor in self.neighbors(*origin):
            if not self.is_occupied(*neighbor) and not self.blocks_move(neighbor, origin):
                return True
        return False

    def get_candidate_walls(self, center=None):
        if center is not None:
            return self.adjacent_wall_slots(center)

        candidates = []
        seen = set()
        radius = min(6, self.size)
        centers = [pos for positions in self.tokens.values() for pos in positions]

        for cr, cc in centers:
            for row in range(max(0, cr - radius), min(self.size, cr + radius + 1)):
                for col in range(max(0, cc - radius), min(self.size, cc + radius + 1)):
                    for orientation, pos in (("h", (row, col)), ("v", (row, col))):
                        if (orientation, pos) in seen:
                            continue
                        seen.add((orientation, pos))
                        if self.can_place_wall(orientation, pos):
                            candidates.append((orientation, pos))

        if not candidates:
            for row in range(self.size):
                for col in range(self.size):
                    for orientation, pos in (("h", (row, col)), ("v", (row, col))):
                        if self.can_place_wall(orientation, pos):
                            candidates.append((orientation, pos))
        return candidates

    def compute_scores(self):
        scores = {color: 0 for color in self.active_players}
        for region in self.iter_regions():
            if len(region["colors"]) == 1:
                owner = next(iter(region["colors"]))
                scores[owner] += region["size"]
        return scores

    def compute_mobility(self, color):
        total = 0
        for index in range(len(self.tokens[color])):
            total += len(self.get_legal_moves(color, index))
        return total

    def all_tokens_isolated(self):
        for region in self.iter_regions():
            if len(region["colors"]) > 1:
                return False
        return True

    def has_any_turn(self, color):
        if self.wall_counts[color] <= 0:
            return False
        for index in range(len(self.tokens[color])):
            origin = self.tokens[color][index]
            if self.get_candidate_walls(center=origin):
                return True
            moves = self.get_legal_moves(color, index)
            for move in moves:
                if self.get_candidate_walls(center=move):
                    return True
        return False

    def check_game_end(self):
        reason = self.get_game_end_reason()
        if reason is None:
            return False
        self.game_over_reason = reason
        return True

    def get_game_end_reason(self):
        if all(self.wall_counts[color] <= 0 for color in self.active_players):
            return "All players ran out of walls."
        if self.all_tokens_isolated():
            return "All remaining regions are isolated, so no contested territory is left."
        if not any(self.has_any_turn(color) for color in self.active_players):
            return "No player has a legal turn left."
        return None
