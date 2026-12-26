"""A single, bounded Stockfish worker shared by the game sessions."""
import os
import secrets
import shutil
import threading

import chess.engine

FIRST = "Anya Basil Cleo Dorian Esme Felix Greta Hugo Inez Jasper Kira Lucian Mira Nico Opal Petra Remy Sora Theo Vera Yara Zane".split()
LAST = "Ashford Bellweather Calder Duskworth Emberly Finch Glass Hartwell Ivory Juniper Kingsley Lark Marlowe North Oakley Quill Rookwood Sterling Vale Winter Wren".split()
_lock = threading.Lock()
_engine = None


def profile(elo):
    return {"name": f"{secrets.choice(FIRST)} {secrets.choice(LAST)}", "elo": elo}


def close():
    global _engine
    if _engine is not None:
        _engine.close()
        _engine = None


def choose(board, elo, session):
    global _engine
    with _lock:
        if _engine is None:
            path = os.getenv("STOCKFISH_PATH") or shutil.which("stockfish") or "/usr/games/stockfish"
            _engine = chess.engine.SimpleEngine.popen_uci(path, timeout=5)
        try:
            rating = _engine.options["UCI_Elo"]
            # Below the engine floor, progressively substitute unassisted moves.
            if elo < rating.min and secrets.randbelow(rating.min - 200) < rating.min - elo:
                return secrets.choice(list(board.legal_moves))
            options = {"UCI_LimitStrength": True, "UCI_Elo": min(rating.max, max(elo, rating.min))}
            result = _engine.play(board, chess.engine.Limit(time=0.12 + 0.38 * (elo/3000)**2),
                                  game=session, options=options)
            if result.move not in board.legal_moves:
                raise chess.engine.EngineError("Invalid engine response")
            return result.move
        except (chess.engine.EngineError, TimeoutError, OSError):
            close()
            raise
