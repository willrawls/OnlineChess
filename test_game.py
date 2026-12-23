import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import main


class Games(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(main, "DB", str(Path(folder)/"test.db")))
        self.client = self.enterContext(TestClient(main.app))
        self.state = self.send("a", "create")
        self.code = self.state["id"]
        self.assertTrue(self.state["waiting"])
        self.state = self.send("b", "join")
        self.assertEqual("black", self.state["side"])

    def send(self, player, action, move="", status=200, **extra):
        data = dict(action=action, move=move)
        if hasattr(self, "code"):
            data.update(id=self.code, version=self.state["version"])
        r = self.client.post("/game", headers={"X-Player": player*64}, json=data | extra)
        self.assertEqual(status, r.status_code, r.text)
        return r.json()

    def moves(self, sequence):
        for m in sequence.split():
            self.state = self.send("a" if self.state["turn"]=="white" else "b", "move", m)

    def test_protection(self):
        self.send("c", "join", status=403)
        self.send("b", "move", "e7e5", 409)
        for m in ("e2e5","0000","e1g1","e2e4q"):
            self.send("a","move",m,422)
        self.moves("e2e4")
        self.send("b","move","e7e5",409,version=1)
        self.assertEqual("white",self.send("a","join")["side"])

    def test_mate(self):
        self.moves("f2f3 e7e5 g2g4 d8h4")
        self.assertEqual("Black wins by checkmate",self.state["result"])
        self.send("a","move","a2a3",409)

    def test_castle(self):
        self.moves("e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 e1g1")
        self.assertEqual("R",self.state["pieces"]["f1"])

    def test_en_passant(self):
        self.moves("e2e4 a7a6 e4e5 d7d5 e5d6")
        self.assertNotIn("d5",self.state["pieces"])

    def test_promotion(self):
        self.moves("a2a4 h7h5 a4a5 h5h4 a5a6 h4h3 a6b7 h3g2")
        self.send("a","move","b7a8",422)
        self.moves("b7a8n")
        self.assertEqual("N",self.state["pieces"]["a8"])

    def test_draw(self):
        self.moves("g1f3 g8f6 f3g1 f6g8 " * 2)
        self.assertTrue(self.send("a","claim")["result"])

    def test_expiry(self):
        with patch("main.time.time", return_value=self.state["expires"]):
            self.send("a","join",status=404)
            main.cleanup()
        with main.closing(sqlite3.connect(main.DB)) as db:
            self.assertEqual([], db.execute("SELECT * FROM rooms").fetchall())
