# OnlineChess

[Play online](https://onlinechess-production-62a22e0a.up.railway.app) · Untimed standard chess for two browsers.

Click **New** beside the board and share the link or eight-character ID privately.
The server randomly assigns White when the second player joins.
During play, New creates a separate session. Use Back to return to the original game.
After a game ends, New starts a rematch with freshly randomized colors in the same session.
The original seven-day deadline still applies. Save the link and use the same browser profile to resume.
The browser holds a random player key in local storage. Clearing it forfeits access.
There are no accounts, spectators, clocks or computer opponents.

Click or tap a piece and a highlighted destination. Castle by moving the king two squares.
Promotion offers all four pieces. The server replays the game and verifies each move
against python-chess. Draws can be agreed, claimed for repetition or the fifty-move
rule, or adjudicated automatically by the library. Rare dead positions beyond
the library's insufficient-material detection may require an agreed draw.

## Run

Use Python 3.14. From the project directory run

    python -m pip install -r requirements.txt
    python -m uvicorn main:app --no-access-log

Open http://localhost:8000 in two separate browser profiles.
SQLite defaults to chess.db. The Docker image uses /data/chess.db on a persistent volume.
Run one service instance with a writable volume. Sessions expire seven days after creation.
Expired sessions are inaccessible immediately and deleted on startup and every minute.
The client polls every 1.5 seconds. This is intended for casual play with friends.

## Verify

    python -m pip install httpx playwright
    python -m unittest -v
    python smoke.py http://localhost:8000

The smoke test requires Microsoft Edge and creates one session that expires normally.

## License

GPL-3.0-or-later. See LICENSE.
The [Cburnett SVG pieces](https://github.com/lichess-org/lila/tree/master/public/piece/cburnett)
are by Colin M. L. Burnett, [GPL-2.0-or-later](https://github.com/lichess-org/lila/blob/master/COPYING.md).
Rules use [python-chess](https://github.com/niklasf/python-chess), GPL-3.0-or-later.
