import math
import tkinter as tk
from tkinter import ttk
from typing import Optional, Tuple

from walls_go.ai import WallsGoAI
from walls_go.constants import ALL_PLAYER_COLORS, BOARD_SIZES, PIECE_MARKS, PIECE_NAMES, PLAYER_COLORS
from walls_go.game_state import GameState


APP_BG = "#eef7d6"
PANEL_BG = "#fffbe6"
PANEL_ALT_BG = "#f4f1b6"
SURFACE_BG = "#f9ffd9"
BOARD_BG = "#f7ffd0"
TEXT_FG = "#32411f"
MUTED_FG = "#667246"
TITLE_FG = "#2d3a1f"
ACCENT_BG = "#f1c94a"
ACCENT_ACTIVE_BG = "#ffd95e"
SOFT_BUTTON_BG = "#d9ec9a"
SOFT_BUTTON_ACTIVE = "#cce680"
BADGE_IDLE = "#dfeab0"
BADGE_ACTIVE = "#f2cf5b"
BADGE_DONE = "#b8de79"


GAME_TYPE_PRESETS = {
    2: [
        ("Player vs Player", 2),
        ("Player vs Computer", 1),
    ],
    3: [
        ("3 Humans", 3),
        ("2 Humans vs 1 Computer", 2),
        ("1 Human vs 2 Computers", 1),
    ],
    4: [
        ("4 Humans", 4),
        ("3 Humans vs 1 Computer", 3),
        ("2 Humans vs 2 Computers", 2),
        ("1 Human vs 3 Computers", 1),
    ],
}


class WallsGoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Walls Go Python")
        self.root.configure(bg=APP_BG)
        self.cell_size = 36
        self.padding = 36
        self.token_radius = 10
        self.ai = WallsGoAI()
        self.state = GameState()
        self.undo_stack = []
        self.redo_stack = []
        self.selected_token_index: Optional[int] = None
        self.pending_destination: Optional[Tuple[int, int]] = None
        self.pending_token_index: Optional[int] = None
        self.hovered_wall: Optional[Tuple[str, Tuple[int, int]]] = None
        self.hint_zone_cells = set()
        self.hint_wall = None
        self.hint_move = None
        self.hint_danger_score = 0
        self.replay_move = None
        self.replay_after_id = None
        self.replay_phase_id = None
        self.ai_after_id = None
        self.redraw_after_id = None
        self.in_redraw = False
        self.scrollbars_visible = (True, True)
        self.current_screen = "lobby"

        self.player_count_var = tk.StringVar(value="2")
        self.size_var = tk.StringVar(value="7 x 7")
        self.game_type_var = tk.StringVar()
        self.color_var = tk.StringVar(value="Red")
        self.status_var = tk.StringVar(value="Choose a game type, color, and board size to begin.")
        self.hint_var = tk.StringVar(value="Hint: none")
        self.lobby_note_var = tk.StringVar()
        self.commentary_var = tk.StringVar(value="Commentary: choose a match setup to begin.")
        self.rules_expanded = False

        self._configure_styles()
        self._build_ui()
        self.refresh_config_options()
        self.show_lobby()

    def _configure_styles(self):
        combo_style = ttk.Style()
        combo_style.theme_use(combo_style.theme_use())
        combo_style.configure(
            "WallsGo.TCombobox",
            fieldbackground="#fffef2",
            background="#fffef2",
            foreground=TITLE_FG,
            arrowcolor=TITLE_FG,
            borderwidth=1,
            relief="solid",
            padding=6,
        )
        combo_style.map(
            "WallsGo.TCombobox",
            fieldbackground=[("readonly", "#fffef2")],
            background=[("readonly", "#fffef2")],
            foreground=[("readonly", TITLE_FG)],
        )
        self.root.option_add("*TCombobox*Listbox.background", "#fffef2")
        self.root.option_add("*TCombobox*Listbox.foreground", TITLE_FG)
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#d9ec9a")
        self.root.option_add("*TCombobox*Listbox.selectForeground", TITLE_FG)

    def _build_ui(self):
        outer = tk.Frame(self.root, bg=APP_BG, padx=18, pady=18)
        outer.pack(fill="both", expand=True)

        header = tk.Frame(outer, bg=APP_BG)
        header.pack(fill="x", pady=(0, 14))

        title_group = tk.Frame(header, bg=APP_BG)
        title_group.pack(anchor="w")

        title_row = tk.Frame(title_group, bg=APP_BG)
        title_row.pack(anchor="w")
        tk.Label(
            title_row,
            text="Walls",
            font=("Georgia", 30, "bold"),
            fg="#7aa52a",
            bg=APP_BG,
        ).pack(side="left")
        tk.Label(
            title_row,
            text=" Go",
            font=("Georgia", 30, "bold italic"),
            fg="#d4aa19",
            bg=APP_BG,
        ).pack(side="left")
        tk.Label(
            title_group,
            text="",
            font=("Avenir Next", 4),
            bg=APP_BG,
        ).pack(anchor="w")

        stage_strip = tk.Frame(outer, bg=APP_BG)
        stage_strip.pack(fill="x", pady=(0, 14))
        self.stage_labels = {}
        for label in ("1. Match Setup", "2. Board Setup", "3. Play Battle"):
            badge = tk.Label(
                stage_strip,
                text=label,
                bg=BADGE_IDLE,
                fg=TEXT_FG,
                font=("Avenir Next", 10, "bold"),
                padx=14,
                pady=8,
            )
            badge.pack(side="left", padx=(0, 10))
            self.stage_labels[label] = badge

        self.content = tk.Frame(outer, bg=APP_BG)
        self.content.pack(fill="both", expand=True)
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(0, weight=1)

        self.lobby_frame = tk.Frame(self.content, bg=APP_BG)
        self.lobby_frame.grid(row=0, column=0, sticky="nsew")
        self._build_lobby()

        self.game_frame = tk.Frame(self.content, bg=APP_BG)
        self.game_frame.grid(row=0, column=0, sticky="nsew")
        self._build_game()

        commentary_card = tk.Frame(
            outer,
            bg=PANEL_BG,
            padx=18,
            pady=14,
            highlightbackground="#cadc8b",
            highlightthickness=1,
        )
        commentary_card.pack(fill="x", pady=(14, 0))
        tk.Label(
            commentary_card,
            text="Play Commentary",
            font=("Avenir Next", 12, "bold"),
            fg=TITLE_FG,
            bg=PANEL_BG,
        ).pack(anchor="w")
        tk.Label(
            commentary_card,
            textvariable=self.commentary_var,
            font=("Avenir Next", 11),
            fg=TEXT_FG,
            bg=PANEL_BG,
            wraplength=1040,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(6, 0))

    def _build_lobby(self):
        shell = tk.Frame(self.lobby_frame, bg=APP_BG)
        shell.pack(fill="both", expand=True)
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(0, weight=1)

        config_card = tk.Frame(
            shell,
            bg=PANEL_BG,
            padx=28,
            pady=28,
            highlightbackground="#cadc8b",
            highlightthickness=1,
        )
        config_card.grid(row=0, column=0, sticky="", padx=20, pady=20)

        tk.Label(
            config_card,
            text="Stage 1: Match Setup",
            font=("Avenir Next", 18, "bold"),
            fg=TITLE_FG,
            bg=PANEL_BG,
        ).pack(anchor="w")
        tk.Frame(config_card, bg=PANEL_BG, height=16).pack()

        self._labeled_combo(config_card, "Players", self.player_count_var, ["2", "3", "4"], self._on_player_count_change)
        self._labeled_combo(config_card, "Game Type", self.game_type_var, [], self._on_game_type_change, attr_name="game_type_combo")
        self._labeled_combo(config_card, "Your Color", self.color_var, [], None, attr_name="color_combo")
        self._labeled_combo(config_card, "Board Size", self.size_var, [f"{size} x {size}" for size in BOARD_SIZES], None)

        tk.Label(
            config_card,
            textvariable=self.lobby_note_var,
            font=("Avenir Next", 10),
            fg=MUTED_FG,
            bg=PANEL_BG,
            wraplength=420,
            justify="left",
        ).pack(anchor="w", pady=(14, 18))

        start_button = tk.Button(
            config_card,
            text="Start Match",
            command=self.start_new_game,
            font=("Avenir Next", 13, "bold"),
            bg=ACCENT_BG,
            fg="#1a2235",
            activebackground=ACCENT_ACTIVE_BG,
            activeforeground="#111827",
            relief="flat",
            bd=0,
            padx=18,
            pady=10,
            cursor="hand2",
        )
        start_button.pack(fill="x")
        self._bind_hover(start_button, ACCENT_ACTIVE_BG, ACCENT_BG)

    def _build_game(self):
        self.game_frame.columnconfigure(0, weight=0)
        self.game_frame.columnconfigure(1, weight=1)
        self.game_frame.rowconfigure(0, weight=1)

        sidebar = tk.Frame(
            self.game_frame,
            bg=PANEL_BG,
            padx=16,
            pady=16,
            highlightbackground="#cadc8b",
            highlightthickness=1,
        )
        sidebar.grid(row=0, column=0, sticky="ns", padx=(0, 16))

        tk.Label(
            sidebar,
            text="Match Control",
            font=("Avenir Next", 18, "bold"),
            fg=TITLE_FG,
            bg=PANEL_BG,
        ).pack(anchor="w")
        tk.Frame(sidebar, bg=PANEL_BG, height=10).pack()

        button_specs = [
            ("Back To Setup", self.show_lobby, SOFT_BUTTON_BG, SOFT_BUTTON_ACTIVE),
            ("New Match", self.start_new_game, SOFT_BUTTON_BG, SOFT_BUTTON_ACTIVE),
            ("Replay Last Move", self.replay_last_move, SOFT_BUTTON_BG, SOFT_BUTTON_ACTIVE),
            ("Undo", self.undo, SOFT_BUTTON_BG, SOFT_BUTTON_ACTIVE),
            ("Redo", self.redo, SOFT_BUTTON_BG, SOFT_BUTTON_ACTIVE),
            ("Wall Without Move", self.stage_wall_without_move, SOFT_BUTTON_BG, SOFT_BUTTON_ACTIVE),
            ("Hint", self.show_hint, ACCENT_BG, ACCENT_ACTIVE_BG),
            ("Rules", self.show_rules, SOFT_BUTTON_BG, SOFT_BUTTON_ACTIVE),
        ]
        for label, command, bg, active_bg in button_specs:
            button = tk.Button(
                sidebar,
                text=label,
                command=command,
                font=("Avenir Next", 11, "bold"),
                bg=bg,
                fg=TITLE_FG,
                activebackground=active_bg,
                activeforeground=TITLE_FG,
                relief="flat",
                bd=0,
                padx=12,
                pady=9,
                cursor="hand2",
            )
            button.pack(fill="x", pady=4)
            self._bind_hover(button, active_bg, bg)

        self.info_label = tk.Label(
            sidebar,
            text="",
            font=("Avenir Next", 10),
            fg=TEXT_FG,
            bg=PANEL_BG,
            wraplength=280,
            justify="left",
            anchor="w",
        )
        self.info_label.pack(anchor="w", fill="x", pady=(18, 8))

        tk.Label(
            sidebar,
            textvariable=self.hint_var,
            font=("Avenir Next", 10),
            fg=TEXT_FG,
            bg=PANEL_ALT_BG,
            wraplength=280,
            justify="left",
            padx=12,
            pady=10,
        ).pack(fill="x", pady=(0, 10))

        tk.Label(
            sidebar,
            textvariable=self.status_var,
            font=("Avenir Next", 10),
            fg=TEXT_FG,
            bg=PANEL_ALT_BG,
            wraplength=280,
            justify="left",
            padx=12,
            pady=12,
        ).pack(fill="x")

        self.rules_card = tk.Label(
            sidebar,
            text="Rules: click Rules to expand inline help.",
            font=("Avenir Next", 10),
            fg=TEXT_FG,
            bg=PANEL_BG,
            wraplength=280,
            justify="left",
            anchor="w",
            padx=2,
            pady=8,
        )
        self.rules_card.pack(anchor="w", fill="x", pady=(12, 0))

        board_shell = tk.Frame(
            self.game_frame,
            bg=PANEL_BG,
            padx=14,
            pady=14,
            highlightbackground="#cadc8b",
            highlightthickness=1,
        )
        board_shell.grid(row=0, column=1, sticky="nsew")
        board_shell.columnconfigure(0, weight=1)
        board_shell.rowconfigure(1, weight=1)

        self.board_title = tk.Label(
            board_shell,
            text="Stage 2: Board Setup",
            font=("Avenir Next", 18, "bold"),
            fg=TITLE_FG,
            bg=PANEL_BG,
        )
        self.board_title.grid(row=0, column=0, sticky="w", pady=(0, 10))

        board_frame = tk.Frame(
            board_shell,
            bg=SURFACE_BG,
            padx=14,
            pady=14,
            highlightbackground="#d8e8a6",
            highlightthickness=2,
        )
        board_frame.grid(row=1, column=0, sticky="nsew")
        board_frame.columnconfigure(0, weight=1)
        board_frame.rowconfigure(0, weight=1)
        self.board_frame = board_frame

        self.canvas = tk.Canvas(board_frame, background=BOARD_BG, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        self.y_scroll = ttk.Scrollbar(board_frame, orient="vertical", command=self.canvas.yview)
        self.y_scroll.grid(row=0, column=1, sticky="ns")
        self.x_scroll = ttk.Scrollbar(board_frame, orient="horizontal", command=self.canvas.xview)
        self.x_scroll.grid(row=1, column=0, sticky="ew")
        self.canvas.configure(xscrollcommand=self.x_scroll.set, yscrollcommand=self.y_scroll.set)

        self.canvas.bind("<Button-1>", self.on_left_click)
        self.canvas.bind("<Button-3>", self.on_right_click)
        self.canvas.bind("<Motion>", self.on_mouse_move)
        self.board_frame.bind("<Configure>", self.on_canvas_configure)

    def _labeled_combo(self, parent, label_text, variable, values, callback=None, attr_name=None):
        tk.Label(
            parent,
            text=label_text,
            font=("Avenir Next", 11, "bold"),
            fg=TEXT_FG,
            bg=PANEL_BG,
        ).pack(anchor="w", pady=(0, 6))
        combo = ttk.Combobox(
            parent,
            textvariable=variable,
            values=values,
            state="readonly",
            font=("Avenir Next", 11),
            style="WallsGo.TCombobox",
        )
        combo.pack(fill="x", pady=(0, 14))
        if callback:
            combo.bind("<<ComboboxSelected>>", lambda _event: callback())
        if attr_name:
            setattr(self, attr_name, combo)
        return combo

    def _bind_hover(self, widget, hover_bg, normal_bg):
        widget.bind("<Enter>", lambda _event: widget.configure(bg=hover_bg))
        widget.bind("<Leave>", lambda _event: widget.configure(bg=normal_bg))

    def on_canvas_configure(self, _event):
        self.request_redraw()

    def request_redraw(self):
        if self.redraw_after_id is not None:
            return
        self.redraw_after_id = self.root.after_idle(self._run_redraw)

    def _run_redraw(self):
        self.redraw_after_id = None
        self.redraw()

    def _on_player_count_change(self):
        self.refresh_config_options()

    def _on_game_type_change(self):
        self.update_lobby_note()

    def refresh_config_options(self):
        player_count = int(self.player_count_var.get())
        game_type_labels = [label for label, _count in GAME_TYPE_PRESETS[player_count]]
        self.game_type_combo.configure(values=game_type_labels)
        if self.game_type_var.get() not in game_type_labels:
            self.game_type_var.set(game_type_labels[0])

        colors = [color.title() for color in ALL_PLAYER_COLORS[:player_count]]
        self.color_combo.configure(values=colors)
        if self.color_var.get() not in colors:
            self.color_var.set(colors[0])
        self.update_lobby_note()

    def selected_human_count(self):
        player_count = int(self.player_count_var.get())
        for label, human_count in GAME_TYPE_PRESETS[player_count]:
            if label == self.game_type_var.get():
                return human_count
        return GAME_TYPE_PRESETS[player_count][0][1]

    def selected_human_players(self):
        player_count = int(self.player_count_var.get())
        active_players = ALL_PLAYER_COLORS[:player_count]
        human_count = self.selected_human_count()
        chosen_color = self.color_var.get().lower()
        if human_count >= player_count:
            return list(active_players)
        start_index = active_players.index(chosen_color)
        return [active_players[(start_index + offset) % player_count] for offset in range(human_count)]

    def update_lobby_note(self):
        human_players = self.selected_human_players()
        player_count = int(self.player_count_var.get())
        computer_players = [
            color for color in ALL_PLAYER_COLORS[:player_count] if color not in human_players
        ]
        self.lobby_note_var.set(
            "Human seats: "
            + ", ".join(color.title() for color in human_players)
            + "\nComputer seats: "
            + (", ".join(color.title() for color in computer_players) if computer_players else "None")
            + "\nPiece roles in match: "
            + ", ".join(PIECE_NAMES[: 4 if player_count == 2 else 2])
            + "\nHuman bonus: Roman numerals show movement range for human-controlled pieces."
        )

    def piece_name(self, token_index):
        return PIECE_NAMES[token_index]

    def piece_mark(self, token_index):
        return PIECE_MARKS[token_index]

    def show_lobby(self):
        self.current_screen = "lobby"
        self.lobby_frame.tkraise()
        self.update_stage_badges()

    def show_game(self):
        self.current_screen = "game"
        self.game_frame.tkraise()
        self.update_stage_badges()

    def update_stage_badges(self):
        if self.current_screen == "lobby":
            active_index = 1
        elif self.state.phase == "setup":
            active_index = 2
        else:
            active_index = 3

        for index, label in enumerate(("1. Match Setup", "2. Board Setup", "3. Play Battle"), start=1):
            if index < active_index:
                self.stage_labels[label].configure(bg=BADGE_DONE, fg="#ecfff6")
            elif index == active_index:
                self.stage_labels[label].configure(bg=BADGE_ACTIVE, fg="#1f2937")
            else:
                self.stage_labels[label].configure(bg=BADGE_IDLE, fg=TEXT_FG)

    def snapshot(self):
        return self.state.clone()

    def restore(self, state):
        self.cancel_ai_turn()
        self.cancel_replay_timers()
        self.state = state.clone()
        self.selected_token_index = None
        self.pending_destination = None
        self.pending_token_index = None
        self.hovered_wall = None
        self.replay_move = None
        self.clear_hint_overlay()
        self.show_game()
        self.redraw()
        self.refresh_commentary()
        self.process_forced_progress()

    def push_undo(self):
        self.undo_stack.append(self.snapshot())
        self.redo_stack.clear()

    def undo(self):
        if not self.undo_stack:
            return
        current = self.snapshot()
        target = self.undo_stack.pop()
        if (
            self.state.ai_players
            and self.state.phase == "play"
            and self.current_player_is_human()
        ):
            while (
                target.phase == "play"
                and not target.is_human_player(target.current_player)
                and self.undo_stack
            ):
                target = self.undo_stack.pop()
        self.redo_stack.append(current)
        self.restore(target)

    def redo(self):
        if not self.redo_stack:
            return
        self.cancel_ai_turn()
        self.undo_stack.append(self.snapshot())
        self.restore(self.redo_stack.pop())

    def start_new_game(self):
        self.cancel_ai_turn()
        size = int(self.size_var.get().split()[0])
        player_count = int(self.player_count_var.get())
        human_players = self.selected_human_players()
        self.state = GameState(size=size, player_count=player_count, human_players=human_players)
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.selected_token_index = None
        self.pending_destination = None
        self.pending_token_index = None
        self.hovered_wall = None
        self.clear_replay_overlay()
        self.clear_hint_overlay()
        self.hint_var.set("Hint: none")
        self.status_var.set(
            f"Stage 2: place opening pieces. {self.state.current_player.title()} places the first piece."
        )
        self.show_game()
        self.redraw()
        self.refresh_commentary()
        self.process_forced_progress()

    def show_rules(self):
        self.rules_expanded = not self.rules_expanded
        self.update_rules_card()

    def current_player_is_human(self):
        return self.state.is_human_player(self.state.current_player)

    def process_forced_progress(self):
        self.cancel_ai_turn()
        self.update_stage_badges()
        if self.state.phase == "gameover":
            reason = self.state.game_over_reason or "The match has ended."
            self.status_var.set(f"Game over. {reason}")
            self.redraw()
            self.refresh_commentary()
            return
        skip_message = self.state.skip_current_player_if_needed()
        if skip_message:
            self.status_var.set(skip_message)
            self.redraw()
            self.refresh_commentary()
            if self.state.phase == "gameover":
                return
        if not self.current_player_is_human():
            self.ai_after_id = self.root.after(180, self.perform_ai_turn)

    def perform_ai_turn(self):
        self.ai_after_id = None
        if self.state.phase == "setup":
            acting_color = self.state.current_player
            move = self.ai.pick_setup_position(self.state, acting_color)
            if move is None:
                return
            self.push_undo()
            before_state = self.snapshot()
            ok, _msg = self.state.place_start_token(*move)
            if not ok:
                self.undo_stack.pop()
                return
            if self.state.phase == "setup":
                self.status_var.set(f"{acting_color.title()} placed a piece. {self.state.current_player.title()} is up next.")
            else:
                self.status_var.set(f"Opening setup is complete. {self.state.current_player.title()} starts the battle.")
            self.redraw()
            self.refresh_commentary(last_actor=acting_color, before_state=before_state, action_summary="placed an opening piece")
            self.process_forced_progress()
            return

        if self.state.phase != "play":
            return
        action = self.ai.find_best_turn(self.state, self.state.current_player)
        if action is None:
            self.status_var.set(f"{self.state.current_player.title()} had no legal turn.")
            self.process_forced_progress()
            return
        self.push_undo()
        acting_color = self.state.current_player
        before_state = self.snapshot()
        origin = before_state.tokens[acting_color][action.token_index]
        self.state.apply_turn_action(action)
        self.record_last_move(acting_color, action.token_index, origin, action.destination, action.wall_orientation, action.wall_position)
        if origin == action.destination:
            verb = f"held the {self.piece_name(action.token_index)} in place"
        else:
            verb = f"moved the {self.piece_name(action.token_index)}"
        self.status_var.set(
            f"{acting_color.title()} {verb} and is "
            f"{action.plan or 'fortifying position'}."
        )
        self.redraw()
        self.refresh_commentary(last_actor=acting_color, before_state=before_state, action=action)
        self.process_forced_progress()

    def on_right_click(self, _event):
        self.selected_token_index = None
        self.pending_destination = None
        self.pending_token_index = None
        self.clear_hint_overlay(reset_text=False)
        self.redraw()

    def on_mouse_move(self, event):
        if self.state.phase != "play" or self.pending_destination is None:
            return
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        self.hovered_wall = self.pixel_to_wall(x, y)
        self.redraw()

    def stage_wall_without_move(self):
        if self.state.phase != "play":
            self.status_var.set("Wall without move is only available during play.")
            return
        if not self.current_player_is_human():
            self.status_var.set("Wait for a human turn to stage a wall-only move.")
            return
        if self.selected_token_index is None:
            self.status_var.set("Select a piece first, then choose wall without move.")
            return
        origin = self.state.tokens[self.state.current_player][self.selected_token_index]
        if not self.state.get_candidate_walls(center=origin):
            self.status_var.set("That piece has no adjacent wall slot available.")
            return
        self.pending_destination = origin
        self.pending_token_index = self.selected_token_index
        self.hovered_wall = None
        self.status_var.set(
            f"{self.piece_name(self.selected_token_index)} will hold position. Place an adjacent wall to finish the turn."
        )
        self.redraw()

    def on_left_click(self, event):
        if not self.current_player_is_human():
            return

        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        if self.hint_zone_cells or self.hint_wall or self.hint_move or self.state.last_hint:
            self.clear_hint_overlay(reset_text=False)
            self.hint_var.set("Hint: cleared. Continue your turn.")

        if self.state.phase == "setup":
            cell = self.pixel_to_cell(x, y)
            if cell is None:
                return
            self.push_undo()
            acting_color = self.state.current_player
            ok, msg = self.state.place_start_token(*cell)
            if not ok:
                self.undo_stack.pop()
            self.clear_hint_overlay()
            self.status_var.set(msg)
            self.redraw()
            self.refresh_commentary(last_actor=acting_color, action_summary="placed a piece")
            self.process_forced_progress()
            return

        if self.state.phase != "play":
            return

        occupied = self.state.occupied_map()
        cell = self.pixel_to_cell(x, y)
        token = occupied.get(cell) if cell is not None else None

        if (
            token
            and token[0] == self.state.current_player
            and self.selected_token_index == token[1]
        ):
            self.selected_token_index = None
            self.pending_destination = None
            self.pending_token_index = None
            self.hovered_wall = None
            self.status_var.set(f"{self.piece_name(token[1])} selection cancelled.")
            self.redraw()
            return

        if self.pending_destination is not None:
            wall = self.pixel_to_wall(x, y)
            if wall is None:
                self.status_var.set("Pick a valid wall position to finish the turn.")
                return
            orientation, pos = wall
            self.push_undo()
            before_state = self.snapshot()
            acting_color = before_state.current_player
            token_index = self.pending_token_index
            destination = self.pending_destination
            origin = before_state.tokens[acting_color][token_index]
            ok, msg = self.state.move_then_wall(
                token_index,
                destination,
                orientation,
                pos,
            )
            if not ok:
                self.undo_stack.pop()
            self.selected_token_index = None
            self.pending_destination = None
            self.pending_token_index = None
            self.hovered_wall = None
            self.clear_hint_overlay()
            self.record_last_move(acting_color, token_index, origin, destination, orientation, pos)
            self.status_var.set(msg)
            self.redraw()
            move_action = type("MoveAction", (), {
                "token_index": token_index,
                "destination": destination,
                "wall_orientation": orientation,
                "wall_position": pos,
                "plan": self.ai.describe_transition_plan(before_state, self.state, acting_color),
            })()
            self.refresh_commentary(last_actor=acting_color, before_state=before_state, action=move_action)
            self.process_forced_progress()
            return

        if cell is None:
            return

        if token and token[0] == self.state.current_player:
            self.selected_token_index = token[1]
            self.status_var.set(f"{self.state.current_player.title()} selected the {self.piece_name(token[1])}.")
            self.redraw()
            return

        if self.selected_token_index is not None:
            legal_moves = self.state.get_legal_moves(self.state.current_player, self.selected_token_index)
            if cell in legal_moves:
                self.pending_destination = cell
                self.pending_token_index = self.selected_token_index
                self.status_var.set(
                    f"{self.piece_name(self.selected_token_index)} ready to move. Place a wall to finish the turn."
                )
                self.redraw()
            else:
                self.status_var.set("That destination is not legal for the selected piece.")

    def pixel_to_cell(self, x, y):
        left = self.padding
        top = self.padding
        size = self.state.size
        width = self.cell_size * (size - 1)
        if not (left - self.cell_size / 2 <= x <= left + width + self.cell_size / 2):
            return None
        if not (top - self.cell_size / 2 <= y <= top + width + self.cell_size / 2):
            return None
        col = round((x - left) / self.cell_size)
        row = round((y - top) / self.cell_size)
        if self.state.is_inside(row, col):
            return row, col
        return None

    def pixel_to_wall(self, x, y):
        left = self.padding
        top = self.padding
        best = None
        best_dist = 10
        anchor_cell = self.pending_destination

        for row in range(self.state.size):
            for col in range(self.state.size):
                if row < self.state.size - 1:
                    wx = left + col * self.cell_size
                    wy = top + (row + 0.5) * self.cell_size
                    dist = math.hypot(x - wx, y - wy)
                    if dist < best_dist:
                        best = ("h", (row, col))
                        best_dist = dist
                if col < self.state.size - 1:
                    wx = left + (col + 0.5) * self.cell_size
                    wy = top + row * self.cell_size
                    dist = math.hypot(x - wx, y - wy)
                    if dist < best_dist:
                        best = ("v", (row, col))
                        best_dist = dist

        if best and self.state.can_place_wall(best[0], best[1], anchor_cell=anchor_cell):
            return best
        return None

    def show_hint(self):
        if not self.current_player_is_human():
            self.hint_var.set("Hint: only available on a human turn.")
            return
        if self.hint_zone_cells or self.hint_wall or self.hint_move or self.state.last_hint:
            self.clear_hint_overlay(reset_text=False)
            self.hint_var.set("Hint: cleared. Continue play.")
            self.redraw()
            return
        if self.state.phase == "setup":
            self.clear_hint_overlay(reset_text=False)
            hint = self.ai.pick_setup_position(self.state, self.state.current_player)
            if hint is None:
                self.hint_var.set("Hint: no valid setup move.")
            else:
                self.hint_var.set(f"Hint: place a piece at row {hint[0] + 1}, col {hint[1] + 1}.")
            return
        if self.state.phase != "play":
            self.clear_hint_overlay(reset_text=False)
            self.hint_var.set("Hint: the game is over.")
            return
        hint_data = self.ai.suggest_defensive_hint(self.state, self.state.current_player, sample_limit=14)
        action = hint_data["action"]
        danger_region = hint_data["danger_region"]
        if action is None:
            self.clear_hint_overlay(reset_text=False)
            self.hint_var.set("Hint: no legal turn found.")
            return
        self.state.last_hint = action
        self.hint_move = action.destination
        self.hint_wall = (action.wall_orientation, action.wall_position)
        self.hint_danger_score = hint_data["danger_score"]
        self.hint_zone_cells = self.focus_hint_zone(danger_region) if danger_region else set()
        danger_text = ""
        if danger_region:
            enemy_names = sorted(color.title() for color in danger_region["colors"] if color != self.state.current_player)
            danger_text = (
                " Danger zone: shared region with "
                + ", ".join(enemy_names)
                + f" across {danger_region['size']} cells."
            )
        self.hint_var.set(
            (
                f"Hint: keep the {self.piece_name(action.token_index)} in place, then place a "
                f"{'horizontal' if action.wall_orientation == 'h' else 'vertical'} wall "
                f"at ({action.wall_position[0] + 1}, {action.wall_position[1] + 1}) while "
                f"{action.plan or 'holding control'}.{danger_text}"
            )
            if self.state.tokens[self.state.current_player][action.token_index] == action.destination
            else
            (
                f"Hint: move the {self.piece_name(action.token_index)} to "
                f"({action.destination[0] + 1}, {action.destination[1] + 1}), then place a "
                f"{'horizontal' if action.wall_orientation == 'h' else 'vertical'} wall "
                f"at ({action.wall_position[0] + 1}, {action.wall_position[1] + 1}) while "
                f"{action.plan or 'holding control'}.{danger_text}"
            )
        )
        self.redraw()

    def focus_hint_zone(self, region, max_cells=144):
        if region is None:
            return set()
        token_positions = [position for _color, _index, position in region["tokens"]]
        if not token_positions:
            return set(region["cells"][:max_cells])
        focused = []
        for cell in region["cells"]:
            distance = min(abs(cell[0] - row) + abs(cell[1] - col) for row, col in token_positions)
            if distance <= 4:
                focused.append(cell)
        if len(focused) > max_cells:
            focused = focused[:max_cells]
        return set(focused or token_positions)

    def redraw(self):
        if self.in_redraw:
            return
        self.in_redraw = True
        self.update_stage_badges()
        self.update_rules_card()
        try:
            self.update_board_layout()
            if self.state.phase == "setup":
                self.board_title.configure(text="Stage 2: Board Setup")
            elif self.state.phase == "play":
                self.board_title.configure(text="Stage 3: Territory Battle")
            else:
                self.board_title.configure(text="Stage 3: Match Complete")

            self.canvas.delete("all")
            self.draw_grid()
            self.draw_captured_zones()
            self.draw_hint_zone()
            self.draw_replay_overlay()
            self.draw_walls()
            self.draw_tokens()
            self.draw_overlays()
            self.update_side_panel()

            board_extent = self.padding * 2 + self.cell_size * max(1, self.state.size - 1)
            self.canvas.configure(scrollregion=(0, 0, board_extent, board_extent))
        finally:
            self.in_redraw = False

    def update_board_layout(self):
        if not hasattr(self, "canvas"):
            return
        frame_width = max(self.board_frame.winfo_width(), 240)
        frame_height = max(self.board_frame.winfo_height(), 240)
        steps = max(1, self.state.size - 1)
        if self.state.size <= 12:
            self.x_scroll.grid_remove()
            self.y_scroll.grid_remove()
            self.scrollbars_visible = (False, False)
            available_width = max(180, frame_width - 28)
            available_height = max(180, frame_height - 28)
            self.padding = max(18, int(min(available_width, available_height) * 0.06))
            usable_width = max(140, available_width - self.padding * 2)
            usable_height = max(140, available_height - self.padding * 2)
            self.cell_size = max(40, int(min(usable_width / steps, usable_height / steps)))
            self.canvas.xview_moveto(0)
            self.canvas.yview_moveto(0)
            return
        else:
            self.cell_size = 36
            self.padding = 36

        if self.scrollbars_visible != (True, True):
            self.x_scroll.grid()
            self.y_scroll.grid()
            self.scrollbars_visible = (True, True)

        canvas_width = max(self.canvas.winfo_width(), 240)
        canvas_height = max(self.canvas.winfo_height(), 240)
        board_extent = self.padding * 2 + self.cell_size * steps
        show_x = board_extent > canvas_width + 2
        show_y = board_extent > canvas_height + 2

        if (show_x, show_y) != self.scrollbars_visible:
            if show_x:
                self.x_scroll.grid()
            else:
                self.x_scroll.grid_remove()
                self.canvas.xview_moveto(0)
            if show_y:
                self.y_scroll.grid()
            else:
                self.y_scroll.grid_remove()
                self.canvas.yview_moveto(0)
            self.scrollbars_visible = (show_x, show_y)

    def draw_grid(self):
        size = self.state.size
        left = self.padding
        top = self.padding
        width = self.cell_size * (size - 1)

        for row in range(size - 1):
            for col in range(size - 1):
                x1 = left + col * self.cell_size
                y1 = top + row * self.cell_size
                x2 = x1 + self.cell_size
                y2 = y1 + self.cell_size
                fill = "#eef6b6" if (row + col) % 2 == 0 else "#e3f0a1"
                self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline="")

        for index in range(size):
            offset = index * self.cell_size
            self.canvas.create_line(left, top + offset, left + width, top + offset, fill="#bbcb6f", width=1)
            self.canvas.create_line(left + offset, top, left + offset, top + width, fill="#bbcb6f", width=1)
            self.canvas.create_text(left - 16, top + offset, text=str(index + 1), fill="#6a733a", font=("Avenir Next", 8, "bold"))
            self.canvas.create_text(left + offset, top - 16, text=str(index + 1), fill="#6a733a", font=("Avenir Next", 8, "bold"))

        for row in range(size):
            for col in range(size):
                x = left + col * self.cell_size
                y = top + row * self.cell_size
                self.canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#dbe7a8", outline="")
                self.canvas.create_oval(x - 1.3, y - 1.3, x + 1.3, y + 1.3, fill="#b6cb6d", outline="")

    def draw_captured_zones(self):
        left = self.padding
        top = self.padding
        half = self.cell_size * 0.44

        for region in self.state.iter_regions():
            if len(region["colors"]) != 1:
                continue
            owner = next(iter(region["colors"]))
            fill = self.capture_fill(owner)
            outline = self.capture_outline(owner)
            for row, col in region["cells"]:
                x = left + col * self.cell_size
                y = top + row * self.cell_size
                self.canvas.create_rectangle(
                    x - half,
                    y - half,
                    x + half,
                    y + half,
                    fill=fill,
                    outline=outline,
                    width=1,
                )

    def draw_walls(self):
        left = self.padding
        top = self.padding
        for (row, col), owner in self.state.h_walls.items():
            x = left + col * self.cell_size
            y = top + (row + 0.5) * self.cell_size
            self.draw_fort_wall(x, y, "h", PLAYER_COLORS[owner])
        for (row, col), owner in self.state.v_walls.items():
            x = left + (col + 0.5) * self.cell_size
            y = top + row * self.cell_size
            self.draw_fort_wall(x, y, "v", PLAYER_COLORS[owner])

    def draw_tokens(self):
        left = self.padding
        top = self.padding
        for color in self.state.active_players:
            for index, (row, col) in enumerate(self.state.tokens[color]):
                x = left + col * self.cell_size
                y = top + row * self.cell_size
                fill = PLAYER_COLORS[color]
                outline = "#111111" if color == self.state.current_player else "#3b3b3b"
                width = 3 if color == self.state.current_player else 1
                if self.selected_token_index == index and color == self.state.current_player:
                    width = 4
                self.draw_piece_token(x, y, index, fill, outline, width)

    def draw_overlays(self):
        left = self.padding
        top = self.padding
        if self.selected_token_index is not None and self.state.phase == "play":
            for row, col in self.state.get_legal_moves(self.state.current_player, self.selected_token_index):
                x = left + col * self.cell_size
                y = top + row * self.cell_size
                self.canvas.create_oval(x - 6, y - 6, x + 6, y + 6, fill="#10b981", outline="")

        if self.pending_destination is not None:
            row, col = self.pending_destination
            x = left + col * self.cell_size
            y = top + row * self.cell_size
            self.canvas.create_oval(x - 14, y - 14, x + 14, y + 14, outline=ACCENT_BG, width=3)

        if self.hovered_wall and self.pending_destination is not None:
            orientation, pos = self.hovered_wall
            row, col = pos
            preview_color = PLAYER_COLORS[self.state.current_player]
            if orientation == "h":
                x = left + col * self.cell_size
                y = top + (row + 0.5) * self.cell_size
                self.draw_fort_wall(x, y, "h", preview_color, outline="#fff7ed")
            else:
                x = left + (col + 0.5) * self.cell_size
                y = top + row * self.cell_size
                self.draw_fort_wall(x, y, "v", preview_color, outline="#fff7ed")

        if self.state.last_hint and self.state.phase == "play":
            row, col = self.state.last_hint.destination
            x = left + col * self.cell_size
            y = top + row * self.cell_size
            self.canvas.create_oval(x - 15, y - 15, x + 15, y + 15, outline="#0f766e", width=2, dash=(4, 3))
        if self.hint_wall and self.state.phase == "play":
            orientation, pos = self.hint_wall
            row, col = pos
            if orientation == "h":
                x = left + col * self.cell_size
                y = top + (row + 0.5) * self.cell_size
                self.draw_fort_wall(x, y, "h", "#f97316", outline="#fff7ed")
            else:
                x = left + (col + 0.5) * self.cell_size
                y = top + row * self.cell_size
                self.draw_fort_wall(x, y, "v", "#f97316", outline="#fff7ed")

    def update_side_panel(self):
        scores = self.state.compute_scores()
        current = self.state.current_player.title() if self.state.phase != "gameover" else "None"
        lines = [
            f"Current player: {current}",
            f"Board size: {self.state.size} x {self.state.size}",
            f"Pieces per player: {self.state.tokens_per_player}",
            f"Humans: {', '.join(color.title() for color in self.state.human_players) or 'None'}",
            f"Computers: {', '.join(color.title() for color in self.state.ai_players) or 'None'}",
        ]
        if self.state.phase == "setup":
            lines.append("Instruction: left click empty cells to place opening pieces.")
        elif self.state.phase == "play":
            lines.append("Instruction: select a piece, move then place a wall, or use Wall Without Move.")
            lines.append("Human movement: Piece I/II/III/IV may move 1/2/3/4 spaces.")
        lines.append("Piece set: " + ", ".join(PIECE_NAMES[: self.state.tokens_per_player]))
        if self.hint_zone_cells:
            lines.append(f"Danger zone cells: {len(self.hint_zone_cells)}")
        for color in self.state.active_players:
            lines.append(
                f"{color.title()}: walls {self.state.wall_counts[color]}, score {scores[color]}"
            )
        if self.state.phase == "gameover":
            if self.state.game_over_reason:
                lines.append(f"Ended because: {self.state.game_over_reason}")
            if not self.state.winner:
                lines.append("Winner: Draw")
            elif len(self.state.winner) == 1:
                lines.append(f"Winner: {self.state.winner[0].title()}")
            else:
                lines.append(f"Winners: {', '.join(color.title() for color in self.state.winner)}")
        self.info_label.configure(text="\n".join(lines))

    def record_last_move(self, actor, token_index, origin, destination, wall_orientation, wall_position):
        self.replay_move = {
            "actor": actor,
            "token_index": token_index,
            "origin": origin,
            "destination": destination,
            "wall_orientation": wall_orientation,
            "wall_position": wall_position,
            "active": False,
            "phase": "move",
        }
        self.start_move_animation()

    def start_move_animation(self):
        if not self.replay_move:
            return
        self.cancel_replay_timers()
        self.replay_move["active"] = True
        self.replay_move["phase"] = "move"
        self.redraw()
        self.replay_phase_id = self.root.after(700, self.advance_replay_animation)
        self.replay_after_id = self.root.after(1700, self.clear_replay_overlay)

    def advance_replay_animation(self):
        if self.replay_move and self.replay_move.get("active"):
            self.replay_move["phase"] = "wall"
            self.redraw()
        self.replay_phase_id = None

    def replay_last_move(self):
        if not self.replay_move:
            self.status_var.set("No completed move to replay yet.")
            return
        actor = self.replay_move["actor"]
        piece = self.piece_name(self.replay_move["token_index"])
        self.status_var.set(f"Replaying {actor.title()}'s last move with {piece}.")
        self.start_move_animation()

    def cancel_replay_timers(self):
        if self.replay_phase_id is not None:
            try:
                self.root.after_cancel(self.replay_phase_id)
            except Exception:
                pass
            self.replay_phase_id = None
        if self.replay_after_id is not None:
            try:
                self.root.after_cancel(self.replay_after_id)
            except Exception:
                pass
            self.replay_after_id = None

    def cancel_ai_turn(self):
        if self.ai_after_id is not None:
            try:
                self.root.after_cancel(self.ai_after_id)
            except Exception:
                pass
            self.ai_after_id = None

    def clear_replay_overlay(self):
        self.cancel_replay_timers()
        if self.replay_move:
            self.replay_move["active"] = False
        if hasattr(self, "canvas"):
            self.redraw()

    def draw_replay_overlay(self):
        if not self.replay_move or not self.replay_move.get("active"):
            return
        left = self.padding
        top = self.padding
        origin_row, origin_col = self.replay_move["origin"]
        dest_row, dest_col = self.replay_move["destination"]
        ox = left + origin_col * self.cell_size
        oy = top + origin_row * self.cell_size
        dx = left + dest_col * self.cell_size
        dy = top + dest_row * self.cell_size
        phase = self.replay_move.get("phase", "move")
        self.canvas.create_oval(ox - 16, oy - 16, ox + 16, oy + 16, outline="#7c3aed", width=2, dash=(3, 2))
        if (origin_row, origin_col) != (dest_row, dest_col):
            self.canvas.create_line(ox, oy, dx, dy, fill="#7c3aed", width=3, dash=(5, 3), arrow=tk.LAST)
        else:
            self.canvas.create_oval(dx - 10, dy - 10, dx + 10, dy + 10, outline="#7c3aed", width=2, dash=(4, 2))
        self.canvas.create_oval(dx - 16, dy - 16, dx + 16, dy + 16, outline="#f59e0b", width=3)
        if phase == "wall":
            orientation, pos = self.replay_move["wall_orientation"], self.replay_move["wall_position"]
            row, col = pos
            if orientation == "h":
                x = left + col * self.cell_size
                y = top + (row + 0.5) * self.cell_size
                self.draw_fort_wall(x, y, "h", "#f97316", outline="#7c2d12")
            else:
                x = left + (col + 0.5) * self.cell_size
                y = top + row * self.cell_size
                self.draw_fort_wall(x, y, "v", "#f97316", outline="#7c2d12")

    def update_rules_card(self):
        if not hasattr(self, "rules_card"):
            return
        if self.rules_expanded:
            text = (
                "Rules:\n"
                "1. Stage 1: choose game type, color, and board size.\n"
                "2. Stage 2: in 2-player games each side places 4 pieces; in 3-player and 4-player games each side places 2 pieces.\n"
                "3. Human-controlled pieces use their Roman numeral as movement range: I=1, II=2, III=3, IV=4.\n"
                "4. Computer-controlled pieces move up to two spaces.\n"
                "5. A player may also stay in place and place one adjacent wall.\n"
                "6. After moving or holding position, place one adjacent wall.\n"
                "7. A region scores only if it contains pieces from exactly one player.\n"
                "8. Highest territory score wins."
            )
        else:
            text = "Rules: click Rules to expand inline help."
        self.rules_card.configure(text=text)

    def refresh_commentary(self, last_actor=None, before_state=None, action=None, action_summary=None):
        if self.current_screen == "lobby":
            self.commentary_var.set(
                "Commentary: set the player count, game type, color, and board size. "
                "The match summary will appear here once setup begins."
            )
            return

        if self.state.phase == "setup":
            next_move = self.ai.pick_setup_position(self.state, self.state.current_player)
            next_text = ""
            if next_move is not None:
                next_text = (
                    f" Likely next strong setup spot for {self.state.current_player.title()} is "
                    f"({next_move[0] + 1}, {next_move[1] + 1})."
                )
            intro = action_summary or "Opening placement is underway."
            if last_actor:
                intro = f"{last_actor.title()} {action_summary or 'placed a piece'}."
            self.commentary_var.set(
                f"Commentary: {intro} {self.state.current_player.title()} is next to place. "
                f"Board control is still neutral.{next_text}"
            )
            return

        scores = self.state.compute_scores()
        advantage_text = self.advantage_summary(scores)
        next_action = None
        if self.state.phase == "play":
            next_action = self.ai.find_best_turn(self.state, self.state.current_player, sample_limit=8)

        lead_text = f"{advantage_text} "
        move_text = ""
        if last_actor and action is not None:
            origin_text = None
            if before_state is not None:
                origin = before_state.tokens[last_actor][action.token_index]
                if origin == action.destination:
                    origin_text = "held position"
            move_text = (
                f"{last_actor.title()} {origin_text or f'moved {self.piece_name(action.token_index)}'} and was "
                f"{getattr(action, 'plan', None) or 'improving shape'}. "
            )
        elif action_summary:
            move_text = f"{action_summary}. "

        next_text = ""
        if self.state.phase == "gameover":
            reason_text = self.state.game_over_reason or "The match ended."
            if not self.state.winner:
                next_text = f"{reason_text} The match is tied."
            elif len(self.state.winner) == 1:
                next_text = f"{reason_text} {self.state.winner[0].title()} finishes ahead."
            else:
                next_text = f"{reason_text} Multiple players finish tied for the lead."
        elif next_action is not None:
            next_origin = self.state.tokens[self.state.current_player][next_action.token_index]
            if next_origin == next_action.destination:
                move_phrase = f"hold {self.piece_name(next_action.token_index)} in place"
            else:
                move_phrase = (
                    f"push {self.piece_name(next_action.token_index)} to "
                    f"({next_action.destination[0] + 1}, {next_action.destination[1] + 1})"
                )
            next_text = (
                f"Next likely move: {self.state.current_player.title()} may {move_phrase} "
                f"and build a {'horizontal' if next_action.wall_orientation == 'h' else 'vertical'} wall "
                f"at ({next_action.wall_position[0] + 1}, {next_action.wall_position[1] + 1}) while "
                f"{next_action.plan or 'holding shape'}."
            )
        else:
            next_text = f"{self.state.current_player.title()} has limited replies from here."

        self.commentary_var.set("Commentary: " + move_text + lead_text + next_text)

    def advantage_summary(self, scores):
        ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        leader, lead_score = ordered[0]
        if len(ordered) == 1:
            return f"{leader.title()} holds the advantage."
        runner_score = ordered[1][1]
        if lead_score > runner_score:
            return f"{leader.title()} has the advantage by {lead_score - runner_score} territory."
        mobility = {
            color: self.state.compute_mobility(color)
            for color in self.state.active_players
        }
        mobility_leader = max(mobility, key=mobility.get)
        if len(set(scores.values())) == 1:
            return f"Territory is level, but {mobility_leader.title()} has the easier movement."
        return f"{leader.title()} is fractionally ahead."

    def clear_hint_overlay(self, reset_text=True):
        self.hint_zone_cells = set()
        self.hint_wall = None
        self.hint_move = None
        self.hint_danger_score = 0
        self.state.last_hint = None
        if reset_text:
            self.hint_var.set("Hint: none")

    def draw_hint_zone(self):
        if not self.hint_zone_cells:
            return
        left = self.padding
        top = self.padding
        fill = "#f9c7d8" if self.hint_danger_score >= 20 else "#f6d365"
        outline = "#e58aa8" if self.hint_danger_score >= 20 else ""
        for row, col in self.hint_zone_cells:
            x = left + col * self.cell_size
            y = top + row * self.cell_size
            self.canvas.create_rectangle(
                x - self.cell_size * 0.42,
                y - self.cell_size * 0.42,
                x + self.cell_size * 0.42,
                y + self.cell_size * 0.42,
                fill=fill,
                outline=outline,
                width=1 if outline else 0,
                stipple="gray50",
            )

    def capture_fill(self, color):
        mapping = {
            "red": "#f6caca",
            "blue": "#cfe0ff",
            "green": "#d7efd6",
            "yellow": "#f7e9b7",
        }
        return mapping.get(color, "#e8e8e8")

    def capture_outline(self, color):
        mapping = {
            "red": "#e59f9f",
            "blue": "#9fb8ea",
            "green": "#9fcca0",
            "yellow": "#dfcb7d",
        }
        return mapping.get(color, "#d0d0d0")

    def draw_fort_wall(self, x, y, orientation, fill, outline="#1f2937"):
        if orientation == "h":
            left = x - self.cell_size * 0.42
            right = x + self.cell_size * 0.42
            top = y - 2
            bottom = y + 2
            self.canvas.create_rectangle(left, top, right, bottom, fill=fill, outline=outline, width=1)
        else:
            left = x - 2
            right = x + 2
            top = y - self.cell_size * 0.42
            bottom = y + self.cell_size * 0.42
            self.canvas.create_rectangle(left, top, right, bottom, fill=fill, outline=outline, width=1)

    def draw_piece_token(self, x, y, index, fill, outline, width):
        self.canvas.create_oval(
            x - 11,
            y - 11,
            x + 11,
            y + 11,
            fill=fill,
            outline=outline,
            width=max(1, width - 1),
        )
        self.canvas.create_oval(
            x - 6.5,
            y - 6.5,
            x + 6.5,
            y + 6.5,
            fill="#fffde8",
            outline="",
        )
        self.canvas.create_text(
            x,
            y,
            text=self.piece_mark(index),
            fill=fill,
            font=("Avenir Next", 8, "bold"),
        )


def run():
    root = tk.Tk()
    WallsGoApp(root)
    root.minsize(1160, 800)
    root.mainloop()
