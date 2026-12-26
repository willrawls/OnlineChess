# OnlineChess

[Play online](https://onlinechess-production-62a22e0a.up.railway.app) · Untimed standard chess for two browsers.

Click **New game** to copy the full invitation URL and open the sharing card.
Choose Text (SMS), Email, Discord, WhatsApp, Telegram or the device share menu.
Discord uses the mobile share menu where available. On desktop, paste the copied link in direct messages.
If clipboard access is blocked, select and copy the displayed URL. **Share link** reopens the card.
The server randomly assigns White when the second player joins.
During play, New game creates a separate session. Use Back to return to the original game.
After a game ends, Rematch starts a rematch with freshly randomized colors in the same session.
Each move (including an automatic premove) and each rematch renews the seven-day deadline. Save the link and use the same browser profile to resume.
Use the optional name field for a permanent, case-insensitive ID (3–20 letters or digits).
After seven days without moves, the game expires and only its owner can reopen the name.
Use **Save private name key** and keep the file private. **Restore a saved name** loads
that key in another browser. Other seats are tied to local browser storage.
Anyone who knows or guesses an open ID can join as the opponent.

While waiting, queue one or two moves by selecting pieces as usual. Blue squares
show a private preview. The server checks each move on the projected board without
assuming an opponent move, then checks again on the real board after each reply.
An illegal move cancels the remaining queue. Clear cancels it manually.
Submitted premoves remain active even when the browser is closed.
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
Run one service instance with a writable volume. Games expire after seven days of inactivity. Name reservations retain the name and owner key hash.
Expired sessions are inaccessible immediately and deleted on startup and every minute.
The client polls every 1.5 seconds. This is intended for casual play with friends.

## Verify

    python -m pip install httpx playwright
    python -m unittest -v
    python smoke.py http://localhost:8000

The smoke test requires Microsoft Edge and creates one session that expires normally.
Use the optional `--test-name` flag only with a disposable localhost database.
It also tests private backup and restore by permanently reserving TeamBlue.

## License

GPL-3.0-or-later. See LICENSE.
The [Cburnett SVG pieces](https://github.com/lichess-org/lila/tree/master/public/piece/cburnett)
are by Colin M. L. Burnett, [GPL-2.0-or-later](https://github.com/lichess-org/lila/blob/master/COPYING.md).
Rules use [python-chess](https://github.com/niklasf/python-chess), GPL-3.0-or-later.
