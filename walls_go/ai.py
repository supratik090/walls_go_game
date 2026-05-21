import random

from walls_go.types import TurnAction


class WallsGoAI:
    def ai_sample_limit(self, board_size):
        if board_size >= 100:
            return 5
        if board_size >= 80:
            return 7
        if board_size >= 60:
            return 10
        if board_size >= 40:
            return 12
        return 16

    def pick_setup_position(self, state, color=None):
        size = state.size
        if color is None:
            color = state.current_player

        empties = []
        for row in range(size):
            for col in range(size):
                if not state.is_occupied(row, col):
                    empties.append((row, col))
        if not empties:
            return None

        scored = []
        for cell in empties:
            score = self.setup_position_score(state, color, cell)
            score += random.random() * 0.35
            scored.append((score, cell))

        scored.sort(key=lambda item: item[0], reverse=True)
        top_choices = [cell for _score, cell in scored[: min(4, len(scored))]]
        return random.choice(top_choices)

    def setup_position_score(self, state, color, cell):
        row, col = cell
        center = (state.size - 1) / 2.0
        center_distance = abs(row - center) + abs(col - center)
        center_bias = max(0.0, state.size * 0.55 - center_distance)

        own_positions = state.tokens.get(color, [])
        enemy_positions = [
            pos
            for other_color in state.active_players
            if other_color != color
            for pos in state.tokens.get(other_color, [])
        ]

        if own_positions:
            nearest_own = min(abs(row - r) + abs(col - c) for r, c in own_positions)
            own_spacing = min(nearest_own, max(4, state.size // 4))
        else:
            own_spacing = state.size * 0.18

        if enemy_positions:
            nearest_enemy = min(abs(row - r) + abs(col - c) for r, c in enemy_positions)
            contest_lane = max(0.0, 6.0 - abs(nearest_enemy - 5.0))
            close_danger = 0.0
            if nearest_enemy < 3:
                close_danger = (3 - nearest_enemy) * 2.2
        else:
            contest_lane = center_bias * 0.25
            close_danger = 0.0

        local_space = 0
        for dr in range(-2, 3):
            for dc in range(-2, 3):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = row + dr, col + dc
                if state.is_inside(nr, nc) and not state.is_occupied(nr, nc):
                    local_space += 1

        edge_penalty = 0.0
        edge_distance = min(row, col, state.size - 1 - row, state.size - 1 - col)
        if edge_distance == 0:
            edge_penalty = 4.0
        elif edge_distance == 1:
            edge_penalty = 1.5

        return (
            own_spacing * 2.6
            + contest_lane * 1.9
            + center_bias * 0.55
            + local_space * 0.18
            - close_danger
            - edge_penalty
        )

    def find_best_turn(self, state, color, sample_limit=None):
        if sample_limit is None:
            sample_limit = self.ai_sample_limit(state.size)
        actions = []
        baseline = self.describe_metrics(state, color)
        danger_region = state.most_dangerous_region(color)
        for token_index in range(len(state.tokens[color])):
            origin = state.tokens[color][token_index]
            legal_moves = state.get_legal_moves(color, token_index)
            if origin not in legal_moves:
                legal_moves = [origin] + legal_moves
            if len(legal_moves) > 8:
                legal_moves = [legal_moves[0]] + random.sample(legal_moves[1:], 7)
            for move in legal_moves:
                walls = state.get_candidate_walls(center=move)
                if len(walls) > sample_limit:
                    walls = random.sample(walls, sample_limit)
                for orientation, pos in walls:
                    trial = state.clone()
                    ok, _ = trial.move_then_wall(token_index, move, orientation, pos)
                    if ok:
                        score = self.evaluate_state(trial, color)
                        score += self.danger_response_bonus(trial, color, danger_region)
                        if trial.phase != "gameover" and not trial.has_any_turn(color):
                            score -= 7.5
                        if self.unresolved_space(trial) > 0 and trial.wall_counts[color] == 0:
                            score -= 6.0
                        plan = self.describe_action_plan(baseline, self.describe_metrics(trial, color))
                        actions.append(TurnAction(token_index, move, orientation, pos, score, plan))
        if not actions:
            return None
        actions.sort(key=lambda item: item.score, reverse=True)
        return actions[0]

    def suggest_defensive_hint(self, state, color, sample_limit=None):
        danger_region = state.most_dangerous_region(color)
        action = self.find_best_turn(state, color, sample_limit=sample_limit)
        if danger_region is None or action is None:
            return {
                "danger_region": danger_region,
                "action": action,
                "danger_score": 0,
            }

        enemy_tokens = [token for token in danger_region["tokens"] if token[0] != color]
        pressure = state.region_pressure(danger_region, color)
        danger_score = danger_region["size"] + pressure * 2 + len(enemy_tokens) * 6
        return {
            "danger_region": danger_region,
            "action": action,
            "danger_score": danger_score,
        }

    def evaluate_state(self, state, perspective):
        metrics = self.describe_metrics(state, perspective)
        progress = self.game_progress(state)
        continuity = self.continuity_score(state, perspective)
        wall_value = self.wall_economy_score(state, perspective, progress)
        if progress < 0.3:
            return (
                metrics["center_advantage"] * 2.0
                + metrics["mobility_delta"] * 3.3
                + metrics["pressure_delta"] * 1.8
                + metrics["score_delta"] * 6.0
                + metrics["wall_delta"] * 0.1
                + continuity * 3.8
                + wall_value * 4.2
            )
        if progress < 0.7:
            return (
                metrics["score_delta"] * 10.0
                + metrics["mobility_delta"] * 2.4
                + metrics["pressure_delta"] * 2.6
                + metrics["center_advantage"] * 0.8
                + metrics["wall_delta"] * 0.1
                + continuity * 4.8
                + wall_value * 3.2
            )
        return (
            metrics["score_delta"] * 15.0
            + metrics["pressure_delta"] * 2.0
            + metrics["mobility_delta"] * 1.2
            + metrics["center_advantage"] * 0.3
            + metrics["wall_delta"] * 0.1
            + continuity * 5.0
            + wall_value * 1.6
        )

    def game_progress(self, state):
        total_walls = state.walls_per_player * len(state.active_players)
        remaining_walls = sum(state.wall_counts[color] for color in state.active_players)
        return 1.0 - (remaining_walls / float(total_walls or 1))

    def describe_metrics(self, state, perspective):
        scores = state.compute_scores()
        my_score = scores.get(perspective, 0)
        other_scores = [score for color, score in scores.items() if color != perspective]
        score_delta = my_score - (sum(other_scores) / len(other_scores) if other_scores else 0)

        my_mobility = state.compute_mobility(perspective)
        other_mobility = [state.compute_mobility(color) for color in state.active_players if color != perspective]
        average_enemy_mobility = sum(other_mobility) / len(other_mobility) if other_mobility else 0
        mobility_delta = my_mobility - average_enemy_mobility
        pressure_delta = -average_enemy_mobility

        my_walls = state.wall_counts[perspective]
        other_walls = [state.wall_counts[color] for color in state.active_players if color != perspective]
        wall_delta = my_walls - (sum(other_walls) / len(other_walls) if other_walls else 0)

        center = (state.size - 1) / 2.0
        my_center = self.average_center_distance(state, perspective, center)
        other_center = [
            self.average_center_distance(state, color, center)
            for color in state.active_players
            if color != perspective
        ]
        average_enemy_center = sum(other_center) / len(other_center) if other_center else my_center
        center_advantage = average_enemy_center - my_center

        return {
            "score_delta": score_delta,
            "mobility_delta": mobility_delta,
            "pressure_delta": pressure_delta,
            "wall_delta": wall_delta,
            "center_advantage": center_advantage,
        }

    def average_center_distance(self, state, color, center):
        positions = state.tokens[color]
        if not positions:
            return 0.0
        total = 0.0
        for row, col in positions:
            total += abs(row - center) + abs(col - center)
        return total / len(positions)

    def continuity_score(self, state, perspective):
        if state.phase == "gameover":
            scores = state.compute_scores()
            my_score = scores.get(perspective, 0)
            best_other = max((score for color, score in scores.items() if color != perspective), default=my_score)
            if my_score >= best_other:
                return 2.5
            return -4.0

        my_turns = 1.0 if state.has_any_turn(perspective) else -3.5
        my_mobility = state.compute_mobility(perspective)
        neutral_space = self.unresolved_space(state)
        if neutral_space > 0 and my_mobility <= len(state.tokens[perspective]):
            my_turns -= 1.5

        enemy_no_turns = 0
        enemy_trapped = 0
        for color in state.active_players:
            if color == perspective:
                continue
            if not state.has_any_turn(color):
                enemy_no_turns += 1
            if state.compute_mobility(color) <= len(state.tokens[color]):
                enemy_trapped += 1

        return my_turns + enemy_no_turns * 1.4 + enemy_trapped * 0.45

    def wall_economy_score(self, state, perspective, progress):
        my_walls = state.wall_counts[perspective]
        average_enemy_walls = self.average_enemy_wall_count(state, perspective)
        unresolved_space = self.unresolved_space(state)

        if unresolved_space <= 0:
            return 0.6 if my_walls >= 0 else 0.0

        if my_walls <= 0:
            return -5.5 if progress < 0.9 else -2.0
        if my_walls == 1:
            return -2.8 if progress < 0.7 else -1.2

        reserve_bonus = min(my_walls, 4) * 0.35
        if my_walls < average_enemy_walls:
            reserve_bonus -= (average_enemy_walls - my_walls) * 0.4
        return reserve_bonus

    def average_enemy_wall_count(self, state, perspective):
        enemy_walls = [state.wall_counts[color] for color in state.active_players if color != perspective]
        return sum(enemy_walls) / len(enemy_walls) if enemy_walls else state.wall_counts[perspective]

    def unresolved_space(self, state):
        total = 0
        for region in state.iter_regions():
            if len(region["colors"]) != 1:
                total += region["size"]
        return total

    def describe_action_plan(self, before, after):
        score_gain = after["score_delta"] - before["score_delta"]
        pressure_gain = after["pressure_delta"] - before["pressure_delta"]
        mobility_gain = after["mobility_delta"] - before["mobility_delta"]
        center_gain = after["center_advantage"] - before["center_advantage"]

        if score_gain > 1.5:
            return "sealing territory"
        if pressure_gain > 1.5:
            return "pressuring enemy movement"
        if mobility_gain > 1.0 or center_gain > 0.6:
            return "expanding board control"
        return "fortifying position"

    def describe_transition_plan(self, before_state, after_state, color):
        before = self.describe_metrics(before_state, color)
        after = self.describe_metrics(after_state, color)
        return self.describe_action_plan(before, after)

    def danger_response_bonus(self, state, perspective, original_danger_region):
        if original_danger_region is None:
            return 0.0
        current_region = None
        for color, index, position in original_danger_region["tokens"]:
            if color == perspective:
                current_region = state.region_for_position(position)
                if current_region is not None:
                    break
        if current_region is None:
            return 4.0
        if len(current_region["colors"]) == 1:
            return 12.0
        original_pressure = original_danger_region["size"] + state.region_pressure(original_danger_region, perspective) * 2
        new_pressure = current_region["size"] + state.region_pressure(current_region, perspective) * 2
        return original_pressure - new_pressure
