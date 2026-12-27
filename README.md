# OnlineChess

[Play online](https://onlinechess-production-62a22e0a.up.railway.app) · Untimed standard chess for two browsers.

Enter a whole number from **300 to 3000** in the session field for a computer game.
The server chooses colors randomly and gives each opponent a fictional name.
Enter another rating to change the level. Rematch keeps the opponent and redraws colors.
The computer replies on the next browser poll, so a closed game resumes when reopened.
Strength is approximate. Stockfish's UCI Elo setting and a short search budget control
play. Below its rating floor, an increasing fraction of moves are random legal moves.
These are practice levels without measured tournament ratings. Existing numeric
reservations can still be opened via saved links.

Use **New/Join Game** to open an ID, create a name, or join a pasted link.
Leave the field blank for a new random invitation. A rating changes the button to **Begin**.
**Copy moves** exports White, Black and numbered moves as plain ASCII with line breaks.
Choose Text (SMS), Email, Discord, WhatsApp, Telegram or the device share menu.
Discord uses the mobile share menu where available. On desktop, paste the copied link in direct messages.
If clipboard access is blocked, select and copy the displayed URL. Submit the current human game ID again to reopen the card.
The server randomly assigns White when the second player joins.
During play, clearing the field and submitting creates a separate session. Use Back to return to the original game.
After a game ends, Rematch starts a rematch with freshly randomized colors in the same session.
Each move (including an automatic premove) and each rematch renews the seven-day deadline. Save the link and use the same browser profile to resume.
Use the session field for a permanent, case-insensitive ID (3–20 letters or digits).
After seven days without moves, the game expires and only its owner can reopen the name.
Use **Save private name key** and keep the file private. **Restore a saved name** loads
that key in another browser. Other seats are tied to local browser storage.
Anyone who knows or guesses an open ID can join as the opponent.

Use **Sound on** in the header to mute effects on this device. The browser remembers
the preference. After a click, tap or keypress, newly played moves sound for both
players. Castling, captures, forks, check and checkmate have distinctive cues.
A fork means the moved piece attacks at least two opposing pieces, including pawns.
Checkmate takes precedence over fork and check sounds.

While waiting, queue one or two moves by selecting pieces as usual. Blue squares
show a private preview. The server checks each move on the projected board without
assuming an opponent move, then checks again on the real board after each reply.
An illegal move cancels the remaining queue. Clear cancels it manually.
Submitted premoves remain active even when the browser is closed.
There are no accounts, spectators or clocks.

Click or tap a piece and a highlighted destination. Castle by moving the king two squares.
Promotion offers all four pieces. The server replays the game and verifies each move
against python-chess. Draws can be agreed, claimed for repetition or the fifty-move
rule, or adjudicated automatically by the library. Rare dead positions beyond
the library's insufficient-material detection may require an agreed draw.

## Run

For computer games install [Stockfish](https://stockfishchess.org/download/) and set
`STOCKFISH_PATH` to the executable or put it on PATH. Docker installs Debian's
[Stockfish package](https://packages.debian.org/trixie/stockfish) (GPL v3).
Use Python 3.14. From the project directory run

    python -m pip install -r requirements.txt
    python -m uvicorn main:app --no-access-log

Open http://localhost:8000 in two separate browser profiles.
SQLite defaults to chess.db. The Docker image uses /data/chess.db on a persistent volume.
Run one service instance with a writable volume. Games expire after seven days of inactivity. Name reservations retain the name and owner key hash.
Expired sessions are inaccessible immediately and deleted on startup and every minute.
The board previews server-listed moves immediately and rolls back rejected requests. Computer replies are requested immediately. While waiting for a move, the visible client checks for replies every 300 ms for 15 seconds, then every 1.5 seconds. This is intended for casual play with friends.

## Verify

    python -m pip install httpx playwright
    python -m unittest -v
    python smoke.py http://localhost:8000

The smoke test requires Microsoft Edge and creates one session that expires normally.
Add `--computer` to verify both lobby fields against Stockfish at 300 and 3000,
including a legal reply and reload for each game.
Use the optional `--test-name` flag only with a disposable localhost database.
It also tests private backup and restore by permanently reserving TeamBlue.

## License

GPL-3.0-or-later. See LICENSE.
The [Cburnett SVG pieces](https://github.com/lichess-org/lila/tree/master/public/piece/cburnett)
are by Colin M. L. Burnett, [GPL-2.0-or-later](https://github.com/lichess-org/lila/blob/master/COPYING.md).
Rules use [python-chess](https://github.com/niklasf/python-chess), GPL-3.0-or-later.
