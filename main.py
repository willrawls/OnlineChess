import asyncio
import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager, closing

import chess
import opponent
from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

DB = os.getenv("DB", "chess.db")
WEEK = 7 * 86400


def cleanup():
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS rooms (id TEXT PRIMARY KEY, expires INTEGER, data TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS names (id TEXT PRIMARY KEY, label TEXT, owner TEXT)")
        db.execute("DELETE FROM rooms WHERE expires <= ?", (time.time(),))


async def sweep():
    while True:
        await asyncio.sleep(60)
        await asyncio.to_thread(cleanup)


@asynccontextmanager
async def lifespan(app):
    cleanup()
    task = asyncio.create_task(sweep())
    try:
        yield
    finally:
        task.cancel()
        opponent.close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


class Action(BaseModel):
    id: str = Field(default="", pattern="^[a-zA-Z0-9]{3,20}$")
    name: str = Field(default="", pattern="^[a-zA-Z0-9]{3,20}$")
    action: str = "sync"
    version: int = -1
    revision: int = 0
    display: str = Field(default="", max_length=32)
    elo: int | None = Field(default=None, ge=300, le=3000, strict=True)
    move: str = Field(default="", max_length=5)


def assign_colors(room):
    if secrets.randbelow(2):
        room["white"], room["black"] = room["black"], room["white"]


def move_sounds(board, move, san):
    # The board is already advanced. SAN identifies captures, including en passant.
    cues = []
    if san.startswith("O-O"):
        cues.append("castle")
    elif "x" in san:
        cues.append("capture")
    if san.endswith("#"):
        return cues + ["mate"]
    targets = board.attacks_mask(move.to_square) & board.occupied_co[board.turn]
    if targets.bit_count() >= 2:
        cues.append("fork")
    if san.endswith("+"):
        cues.append("check")
    return cues or ["move"]


def position(room, sounds=None):
    board = chess.Board()
    history = []
    for uci in room["moves"]:
        move = chess.Move.from_uci(uci)
        history.append(board.san(move))
        board.push(move)
        if sounds is not None:
            sounds.append(move_sounds(board, move, history[-1]))
    return board, history


def preview(board, side, queue):
    # Skip unknown opponent turns without inheriting an en passant right.
    future = board.copy(stack=False)
    for uci in [*queue, None]:
        future.turn = side == "white"
        future.ep_square = None
        legal = {m.uci(): m for m in future.legal_moves
                 if m.to_square != future.king(not future.turn)}
        if uci is None:
            return future, list(legal) if len(queue) < 2 else []
        if uci not in legal:
            return None, []
        future.push(legal[uci])


def apply_move(room, board, move):
    side = "white" if board.turn else "black"
    board.push(move)
    room["moves"].append(move.uci())
    if room["offer"] != side:
        room["offer"] = None
    outcome = board.outcome()
    if outcome:
        reason = outcome.termination.name.lower().replace("_", " ")
        winner = "White" if outcome.winner else "Black"
        room["result"] = "Draw · " + reason if outcome.winner is None else winner + " wins by " + reason


def play(room, req, side):
    if room["result"] or not room["black"]:
        raise HTTPException(409, "Game is not active.")
    board, _ = position(room)
    queues = room.setdefault("queues", {})
    if req.action in ("premove", "cancel"):
        if board.turn == (side == "white"):
            raise HTTPException(409, "It is your turn.")
        revisions = room.setdefault("revisions", {})
        if req.revision != revisions.get(side, 0):
            raise HTTPException(409, "Queue changed. Try again.")
        queue = queues.setdefault(side, [])
        if req.action == "cancel":
            queue.clear()
        else:
            _, choices = preview(board, side, queue)
            if req.move not in choices:
                raise HTTPException(422, "Invalid premove or queue full.")
            queue.append(req.move)
        revisions[side] = req.revision + 1
        room["cancelled"] = None
        return
    if req.action == "resign":
        room["result"] = ("Black" if side == "white" else "White") + " wins by resignation"
        return
    if req.action == "accept" and room["offer"] and room["offer"] != side:
        room["result"] = "Draw by agreement"
        return
    if board.turn != (side == "white"):
        raise HTTPException(409, "Wait for your turn.")
    if req.action == "offer" and not room["offer"]:
        room["offer"] = side
        return
    if req.action == "claim":
        if board.can_claim_fifty_moves() or board.can_claim_threefold_repetition():
            room["result"] = "Draw claimed"
            return
        raise HTTPException(409, "Draw unavailable.")
    legal = {m.uci(): m for m in board.legal_moves}
    if req.action != "move" or req.move not in legal:
        raise HTTPException(422, "Illegal move or action.")
    room["cancelled"] = None
    apply_move(room, board, legal[req.move])
    other = "black" if side == "white" else "white"
    queue = queues.get(other)
    if queue and not room["result"]:
        move = chess.Move.from_uci(queue.pop(0))
        if board.is_legal(move):
            apply_move(room, board, move)
            if not queue or preview(board, other, queue)[0] is not None:
                return
        queue.clear()
        room["cancelled"] = other


def open_room(db, req, player):
    if req.elo is not None and (req.action != "create" or req.name):
        raise HTTPException(422, "Computer games use a fresh session ID.")
    code = (req.name if req.action == "create" else req.id).upper()
    now = time.time()
    if req.action == "create" and not code:
        while True:
            code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))
            if not db.execute("SELECT id FROM names WHERE id=? UNION SELECT id FROM rooms WHERE id=?",
                              (code, code)).fetchone():
                break
    name = db.execute("SELECT label,owner FROM names WHERE id=?", (code,)).fetchone()
    if req.action == "restore" and (not name or name[1] != player):
        raise HTTPException(403, "This private key does not match the name.")
    row = db.execute("SELECT expires,data FROM rooms WHERE id=? AND expires>?", (code, now)).fetchone()
    if row:
        if req.action == "create" and not (name and name[1] == player):
            raise HTTPException(409, "ID in use. Join the existing session instead.")
        return code, row[0], json.loads(row[1])
    if req.action != "create" and not (req.action in ("join", "restore") and name and name[1] == player):
        raise HTTPException(404, "Session not found or expired.")
    if name and name[1] != player:
        raise HTTPException(409, "This name is reserved.")
    if req.name and not name:
        db.execute("INSERT INTO names VALUES (?,?,?)", (code, req.name, player))
    expires = int(now) + WEEK
    room = dict(white=player, black=None, moves=[], version=0, result=None, offer=None,
                label=name[0] if name else req.name or code, owner=player if name or req.name else None)
    if req.elo is not None:
        room.update(black="computer", bot=opponent.profile(req.elo))
        assign_colors(room)
    db.execute("DELETE FROM rooms WHERE id=?", (code,))
    db.execute("INSERT INTO rooms VALUES (?,?,?)", (code, expires, json.dumps(room)))
    return code, expires, room


def computer_turn(room):
    if not room.get("bot") or room["result"]:
        return False
    return room["white" if len(room["moves"]) % 2 == 0 else "black"] == "computer"


def computer_reply(db, code, room, player):
    # Think outside the write transaction so other games and premoves stay responsive.
    board, _ = position(room)
    try:
        move = opponent.choose(board, room["bot"]["elo"], code)
    except (OSError, TimeoutError, chess.engine.EngineError) as exc:
        raise HTTPException(503, "Computer unavailable. Retrying…") from exc
    db.execute("BEGIN IMMEDIATE")
    expires, data = db.execute("SELECT expires,data FROM rooms WHERE id=? AND expires>?",
                               (code, time.time())).fetchone() or (None, None)
    if not data:
        raise HTTPException(404, "Session expired.")
    latest = json.loads(data)
    if player not in (latest["white"], latest["black"]):
        raise HTTPException(403, "Session changed.")
    if latest["version"] != room["version"] or latest["moves"] != room["moves"] or not computer_turn(latest):
        return latest, expires, False
    side = "white" if board.turn else "black"
    play(latest, Action(action="move", move=move.uci()), side)
    return latest, int(time.time()) + WEEK, True


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/game")
def game(req: Action, x_player: str = Header(pattern="^[a-f0-9]{64}$")):
    player = hashlib.sha256(x_player.encode()).hexdigest()
    with closing(sqlite3.connect(DB)) as db, db:
        if req.action != "sync":
            db.execute("BEGIN IMMEDIATE")
        code, expires, room = open_room(db, req, player)
        side = "white" if player == room["white"] else "black"
        changed = False
        if room[side] != player:
            if room["black"] or req.action != "join":
                raise HTTPException(403, "This session is reserved for its two players.")
            room["black"] = player
            assign_colors(room)
            changed = True
        elif (req.action == "sync" and room["version"] == req.version
              and room.get("revisions", {}).get(side, 0) == req.revision):
            if not computer_turn(room):
                return {"unchanged": True}
            room, expires, changed = computer_reply(db, code, room, player)
        elif req.action not in ("join", "sync", "create", "restore"):
            if req.version != room["version"]:
                raise HTTPException(409, "Position changed. Try again.")
            if req.action == "rename":
                room.setdefault("players", {})[player] = " ".join(req.display.split())
            elif req.action == "rematch" and room["result"]:
                room["round"] = room.get("round", 0) + 1
                room.update(moves=[], result=None, offer=None, queues={}, revisions={}, cancelled=None)
                expires = int(time.time()) + WEEK
                assign_colors(room)
            else:
                play(room, req, side)
                if req.action == "move":
                    expires = int(time.time()) + WEEK
            changed = True
        if changed:
            if room["result"]:
                room.update(queues={}, cancelled=None)
            # Private queue edits must not invalidate the opponent's in-flight move.
            if req.action not in ("premove", "cancel"):
                room["version"] += 1
            db.execute("UPDATE rooms SET data=?,expires=? WHERE id=?", (json.dumps(room), expires, code))

    sounds = []
    board, history = position(room, sounds)
    side = "white" if player == room["white"] else "black"
    active = bool(room["black"]) and not room["result"]
    turn = "white" if board.turn else "black"
    mine = active and side == turn
    queue = room.get("queues", {}).get(side, [])
    future, choices = preview(board, side, queue) if active and not mine else (board, [])
    owner = room.get("owner") == player
    names = {color: room.get("players", {}).get(room[color], "") for color in ("white", "black")}
    if room.get("bot"):
        names["black" if side == "white" else "white"] = room["bot"]["name"]
    return dict(sounds=sounds, round=room.get("round", 0), players=names, id=room.get("label", code), owner=owner, bot=room.get("bot"),
                queue=queue, revision=room.get("revisions", {}).get(side, 0),
                cancelled=room.get("cancelled") == side, choices=choices,
                projected={chess.square_name(i): p.symbol() for i,p in future.piece_map().items()} if queue else {},
                side=side, expires=expires, version=room["version"],
                waiting=not room["black"], turn=turn, history=history,
                result=room["result"], offer=room["offer"], last=room["moves"][-1:] or [],
                check=chess.square_name(board.king(board.turn)) if board.is_check() else None,
                pieces={chess.square_name(i): p.symbol() for i,p in board.piece_map().items()},
                legal=[m.uci() for m in board.legal_moves] if mine else [],
                claim=mine and (board.can_claim_fifty_moves() or board.can_claim_threefold_repetition()))


app.mount("/", StaticFiles(directory="static", html=True))
