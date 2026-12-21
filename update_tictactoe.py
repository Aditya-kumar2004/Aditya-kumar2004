import json
import os
import re
from pathlib import Path
from urllib.parse import quote

GITHUB_USERNAME = "Aditya-kumar2004"
REPO = f"{GITHUB_USERNAME}/{GITHUB_USERNAME}"
STATE_PATH = Path("assets/ttt/state.json")
TTT_DIR = Path("assets/ttt")
README_PATH = Path("README.md")

WIN_LINES = [
    (0, 1, 2), (3, 4, 5), (6, 7, 8),
    (0, 3, 6), (1, 4, 7), (2, 5, 8),
    (0, 4, 8), (2, 4, 6),
]


def load_state():
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {
        "board": [""] * 9,
        "next_turn": "X",
        "winner": None,
        "winning_line": [],
        "last_move": None,
        "moves": [],
        "x_wins": 0,
        "o_wins": 0,
        "draws": 0,
    }


def save_state(state):
    TTT_DIR.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def check_winner(board):
    for a, b, c in WIN_LINES:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a], [a, b, c]
    if all(cell for cell in board):
        return "DRAW", []
    return None, []


def render_cell_svg(index, value, is_winning):
    if is_winning:
        bg = "#1f1910"
        border = "#f59e0b"
        sw = "2.6"
    else:
        bg = "#11151d"
        border = "#2a313e"
        sw = "1.5"

    if value == "X":
        glyph = (
            '<line x1="25" y1="25" x2="59" y2="59" stroke="#f59e0b" stroke-width="7.5" stroke-linecap="round"/>'
            '<line x1="59" y1="25" x2="25" y2="59" stroke="#fbbf24" stroke-width="7.5" stroke-linecap="round"/>'
        )
    elif value == "O":
        glyph = '<circle cx="42" cy="42" r="19" fill="none" stroke="#f0f6fc" stroke-width="7"/>'
    else:
        glyph = (
            f'<text x="42" y="47" text-anchor="middle" '
            f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" '
            f'font-size="14" font-weight="600" fill="#3a4354">{index + 1}</text>'
        )

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="84" height="84" viewBox="0 0 84 84">'
        f'<rect x="2" y="2" width="80" height="80" rx="14" fill="{bg}" stroke="{border}" stroke-width="{sw}"/>'
        f"{glyph}</svg>\n"
    )


def render_cells(state):
    TTT_DIR.mkdir(parents=True, exist_ok=True)
    winning = set(state.get("winning_line", []))
    for i, val in enumerate(state["board"]):
        svg = render_cell_svg(i, val, i in winning)
        (TTT_DIR / f"cell-{i}.svg").write_text(svg, encoding="utf-8")


def issue_url(title, body):
    return f"https://github.com/{REPO}/issues/new?title={quote(title)}&body={quote(body)}"


def build_readme_block(state):
    board = state["board"]
    winner = state.get("winner")
    next_turn = state.get("next_turn", "X")
    last_move = state.get("last_move")

    if winner == "DRAW":
        status = "🤝 <b>It's a Draw!</b> Click <b>New Game</b> below to play again."
    elif winner in ("X", "O"):
        who = f"@{last_move['user']}" if last_move else winner
        color_icon = "🟠" if winner == "X" else "⚪"
        status = f"🏆 {color_icon} <b>Player {winner} wins!</b> (Winning move by <b>{who}</b>)"
    else:
        color_icon = "🟠" if next_turn == "X" else "⚪"
        status = f"{color_icon} <b>Current turn: <code>{next_turn}</code></b> — Click any empty square below to make your move!"

    rows = []
    for r in range(3):
        cells = []
        for c in range(3):
            idx = r * 3 + c
            val = board[idx]
            img = f'<img src="assets/ttt/cell-{idx}.svg" width="78" height="78" alt="Cell {idx + 1}: {val or "empty"}" />'
            if not val and winner is None:
                url = issue_url(
                    f"ttt:move:{idx + 1}",
                    f"Just hit **Submit new issue** to place **{next_turn}** in square **{idx + 1}**! The board updates automatically in ~15 seconds.",
                )
                cells.append(f'<td align="center" valign="middle"><a href="{url}">{img}</a></td>')
            else:
                cells.append(f'<td align="center" valign="middle">{img}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")

    reset_url = issue_url(
        "ttt:reset",
        "Just hit **Submit new issue** to reset the Tic-Tac-Toe board and start a fresh game!",
    )

    last_line = ""
    if last_move:
        last_line = (
            f"<sub>Last move: <b>{last_move['player']}</b> on square <b>{last_move['cell']}</b> "
            f"by <a href=\"https://github.com/{last_move['user']}\">@{last_move['user']}</a></sub><br />"
        )

    scoreboard = (
        f"<sub><b>🟠 X Wins:</b> {state.get('x_wins', 0)} &nbsp;·&nbsp; "
        f"<b>⚪ O Wins:</b> {state.get('o_wins', 0)} &nbsp;·&nbsp; "
        f"<b>Draws:</b> {state.get('draws', 0)}</sub>"
    )

    return (
        '<div align="center">\n\n'
        f"<p>{status}</p>\n\n"
        f"<table>{''.join(rows)}</table>\n\n"
        f"{last_line}"
        f"{scoreboard}\n\n"
        f'<p><a href="{reset_url}"><img src="https://img.shields.io/badge/New_Game-161b22?style=for-the-badge&logo=githubactions&logoColor=f59e0b" height="28" alt="New Game / Reset" /></a></p>\n\n'
        "</div>"
    )


def update_readme(content):
    readme = README_PATH.read_text(encoding="utf-8")
    pattern = re.compile(r"<!-- TICTACTOE:START -->.*?<!-- TICTACTOE:END -->", re.DOTALL)
    if not pattern.search(readme):
        raise ValueError("README.md is missing TICTACTOE:START / TICTACTOE:END markers.")
    replacement = f"<!-- TICTACTOE:START -->\n{content}\n<!-- TICTACTOE:END -->"
    updated = pattern.sub(lambda _: replacement, readme, count=1)
    if updated != readme:
        README_PATH.write_text(updated, encoding="utf-8")
        print("README.md Tic-Tac-Toe board updated.")
    else:
        print("README.md Tic-Tac-Toe board already up to date.")


def process_action(state, title, user):
    t = title.strip().lower()
    if t == "ttt:reset":
        state["board"] = [""] * 9
        state["next_turn"] = "X"
        state["winner"] = None
        state["winning_line"] = []
        state["last_move"] = None
        state["moves"] = []
        return f"🔄 Board reset by **@{user}**! It's **X**'s turn — click any square on the profile README to start."

    m = re.fullmatch(r"ttt:move:([1-9])", t)
    if not m:
        return f"⚠️ Unrecognized command `{title}`. Click a square on the README or use `ttt:reset`."

    if state.get("winner") is not None:
        return "🏁 This game is already over! Click **New Game** on the README to reset the board."

    cell_num = int(m.group(1))
    idx = cell_num - 1
    if state["board"][idx]:
        return f"⚠️ Square **{cell_num}** is already taken by `{state['board'][idx]}`. Please pick an empty square!"

    player = state.get("next_turn", "X")
    state["board"][idx] = player
    state["last_move"] = {"player": player, "user": user, "cell": cell_num}
    state.setdefault("moves", []).insert(0, state["last_move"])
    state["moves"] = state["moves"][:5]

    winner, line = check_winner(state["board"])
    if winner == "DRAW":
        state["winner"] = "DRAW"
        state["winning_line"] = []
        state["draws"] = state.get("draws", 0) + 1
        return f"🤝 **@{user}** placed `{player}` on square **{cell_num}** — **It's a Draw!**"
    elif winner in ("X", "O"):
        state["winner"] = winner
        state["winning_line"] = line
        if winner == "X":
            state["x_wins"] = state.get("x_wins", 0) + 1
        else:
            state["o_wins"] = state.get("o_wins", 0) + 1
        return f"🏆 **@{user}** placed `{player}` on square **{cell_num}** and **won the game for `{winner}`!**"
    else:
        state["next_turn"] = "O" if player == "X" else "X"
        return f"✅ **@{user}** placed **`{player}`** on square **{cell_num}**! Next turn: **`{state['next_turn']}`**."


def main():
    state = load_state()
    title = os.environ.get("ISSUE_TITLE", "").strip()
    user = os.environ.get("ISSUE_USER", GITHUB_USERNAME).strip() or GITHUB_USERNAME
    reply_file = os.environ.get("REPLY_FILE", "")

    if title:
        msg = process_action(state, title, user)
        print(msg)
        if reply_file:
            Path(reply_file).write_text(msg, encoding="utf-8")

    save_state(state)
    render_cells(state)
    update_readme(build_readme_block(state))


if __name__ == "__main__":
    main()
