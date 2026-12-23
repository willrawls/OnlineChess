import asyncio
import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager, closing

import chess
from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

DB = os.getenv("DB", "chess.db")
WEEK = 7 * 86400


def cleanup():
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS rooms (id TEXT PRIMARY KEY, expires INTEGER, data TEXT)")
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


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


class Action(BaseModel):
    id: str = Field(default="", pattern="^[A-Z2-9]{8}$")
    action: str = "sync"
    version: int = -1
    move: str = Field(default="", max_length=5)


def assign_colors(room):
    if secrets.randbelow(2):
        room["white"], room["black"] = room["black"], room["white"]


def position(room):
    board = chess.Board()
    history = []
    for uci in room["moves"]:
        move = chess.Move.from_uci(uci)
        history.append(board.san(move))
        board.push(move)
    return board, history


def play(room, req, side):
    if room["result"] or not room["black"]:
        raise HTTPException(409, "Game is not active.")
    board, _ = position(room)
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
    board.push(legal[req.move])
    room["moves"].append(req.move)
    if room["offer"] != side:
        room["offer"] = None
    outcome = board.outcome()
    if outcome:
        reason = outcome.termination.name.lower().replace("_", " ")
        winner = "White" if outcome.winner else "Black"
        room["result"] = "Draw · " + reason if outcome.winner is None else winner + " wins by " + reason


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/game")
def game(req: Action, x_player: str = Header(pattern="^[a-f0-9]{64}$")):
    player = hashlib.sha256(x_player.encode()).hexdigest()
    code = req.id
    with closing(sqlite3.connect(DB)) as db, db:
        if req.action != "sync":
            db.execute("BEGIN IMMEDIATE")
        if req.action == "create":
            code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))
            expires = int(time.time()) + WEEK
            room = dict(white=player, black=None, moves=[], version=0, result=None, offer=None)
            db.execute("INSERT INTO rooms VALUES (?,?,?)", (code, expires, json.dumps(room)))
        else:
            row = db.execute("SELECT expires,data FROM rooms WHERE id=? AND expires>?",
                             (code, time.time())).fetchone()
            if not row:
                raise HTTPException(404, "Session not found or expired.")
            expires, data = row
            room = json.loads(data)
        side = "white" if player == room["white"] else "black"
        changed = False
        if room[side] != player:
            if room["black"] or req.action != "join":
                raise HTTPException(403, "This session is reserved for its two players.")
            room["black"] = player
            assign_colors(room)
            changed = True
        elif req.action == "sync" and room["version"] == req.version:
            return {"unchanged": True}
        elif req.action not in ("join", "sync", "create"):
            if req.version != room["version"]:
                raise HTTPException(409, "Position changed. Try again.")
            if req.action == "rematch" and room["result"]:
                room.update(moves=[], result=None, offer=None)
                assign_colors(room)
            else:
                play(room, req, side)
            changed = True
        if changed:
            room["version"] += 1
            db.execute("UPDATE rooms SET data=? WHERE id=?", (json.dumps(room), code))

    board, history = position(room)
    side = "white" if player == room["white"] else "black"
    active = bool(room["black"]) and not room["result"]
    turn = "white" if board.turn else "black"
    mine = active and side == turn
    return dict(id=code, side=side, expires=expires, version=room["version"],
                waiting=not room["black"], turn=turn, history=history,
                result=room["result"], offer=room["offer"], last=room["moves"][-1:] or [],
                check=chess.square_name(board.king(board.turn)) if board.is_check() else None,
                pieces={chess.square_name(i): p.symbol() for i,p in board.piece_map().items()},
                legal=[m.uci() for m in board.legal_moves] if mine else [],
                claim=mine and (board.can_claim_fifty_moves() or board.can_claim_threefold_repetition()))


app.mount("/", StaticFiles(directory="static", html=True))
