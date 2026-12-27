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
        with patch("main.secrets.randbelow", return_value=0):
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

    def test_guest_white(self):
        self.state = self.send("a", "create")
        self.code = self.state["id"]
        with patch("main.secrets.randbelow", return_value=1):
            self.state = self.send("b", "join")
        self.assertEqual("white", self.state["side"])
        self.assertEqual("black", self.send("a", "join")["side"])
        self.send("a", "move", "e2e4", 409)
        self.state = self.send("b", "move", "e2e4")
        self.assertEqual("white", self.send("b", "join")["side"])

    def test_rematch(self):
        self.moves("e2e4")
        self.send("b", "rematch", status=422)
        self.state = self.send("b", "resign")
        with patch("main.secrets.randbelow", return_value=1):
            new = self.send("a", "rematch")
        self.assertEqual("black", new["side"])
        self.assertEqual([], new["history"])
        self.assertIsNone(new["result"])
        self.assertEqual(self.state["expires"], new["expires"])
        self.assertEqual("white", self.send("b", "sync")["side"])
        self.send("b", "rematch", status=409)

    def test_protection(self):
        self.send("c", "join", status=403)
        self.send("b", "move", "e7e5", 409)
        for m in ("e2e5","0000","e1g1","e2e4q"):
            self.send("a","move",m,422)
        self.moves("e2e4")
        self.send("b","move","e7e5",409,version=1)
        self.assertEqual("white",self.send("a","join")["side"])

    def test_sound_events(self):
        self.moves("e2e4 d7d5 e4d5 g8f6 f1b5")
        self.assertEqual(["move"], self.state["sounds"][0])
        self.assertIn("capture", self.state["sounds"][2])
        self.assertIn("check", self.state["sounds"][-1])
        self.assertEqual(self.state["sounds"], self.send("b","join")["sounds"])

    def test_fork_sound(self):
        self.moves("e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 f3g5")
        self.assertEqual(["fork"], self.state["sounds"][-1])  # f7 and h7
        self.moves("d7d5 e4d5 f6d5 g5f7")
        self.assertEqual(["capture","fork"], self.state["sounds"][-1])

    def test_mate(self):
        self.moves("f2f3 e7e5 g2g4 d8h4")
        self.assertEqual(["mate"], self.state["sounds"][-1])
        self.assertEqual("Black wins by checkmate",self.state["result"])
        self.send("a","move","a2a3",409)

    def test_castle(self):
        self.moves("e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 e1g1")
        self.assertEqual(["castle"], self.state["sounds"][-1])
        self.assertEqual("R",self.state["pieces"]["f1"])

    def test_en_passant(self):
        self.moves("e2e4 a7a6 e4e5 d7d5 e5d6")
        self.assertIn("capture", self.state["sounds"][-1])
        self.assertNotIn("d5",self.state["pieces"])

    def test_promotion(self):
        self.moves("a2a4 h7h5 a4a5 h5h4 a5a6 h4h3 a6b7 h3g2")
        self.send("a","move","b7a8",422)
        self.moves("b7a8n")
        self.assertEqual("N",self.state["pieces"]["a8"])

    def test_draw(self):
        self.moves("g1f3 g8f6 f3g1 f6g8 " * 2)
        self.assertTrue(self.send("a","claim")["result"])

    def test_private_queue(self):
        self.send("a", "premove", "e2e4", 409)
        self.send("b", "premove", "e7e4", 422)
        first = self.send("b", "premove", "e7e5")
        self.assertIn("e5e4", first["choices"])
        self.assertEqual("p", first["projected"]["e5"])
        self.send("b", "premove", "e5e4", 409)
        second = self.send("b", "premove", "e5e4", revision=1)
        self.assertEqual([], second["choices"])
        self.send("b", "premove", "b7b6", 422, revision=2)
        self.assertEqual({"unchanged": True}, self.send("a", "sync"))
        self.assertEqual([], self.send("a", "join")["queue"])
        self.assertEqual(["e7e5", "e5e4"], self.send("b", "join")["queue"])
        self.moves("a2a3 b2b3")
        self.assertEqual(["a3", "e5", "b3", "e4"], self.state["history"])

    def test_independent_premoves(self):
        self.send("b", "premove", "e7e5")
        self.send("b", "premove", "g8f6", revision=1)
        self.moves("a2a3")
        self.assertEqual(["e5"], self.state["history"][1:])
        self.moves("b2b3")
        self.assertEqual("Nf6", self.state["history"][-1])

    def test_check_cancels_both(self):
        self.moves("e2e4 d7d6")
        self.send("b", "premove", "e7e5")
        self.send("b", "premove", "g8f6", revision=1)
        self.moves("f1b5")
        black = self.send("b", "join")
        self.assertTrue(black["cancelled"])
        self.assertEqual([], black["queue"])
        self.assertEqual("Bb5+", black["history"][-1])
        self.assertNotIn("e7e5", black["legal"])

    def test_second_blocked(self):
        self.send("b", "premove", "e7e5")
        self.send("b", "premove", "e5e4", revision=1)
        self.moves("a2a3 e2e4")
        black = self.send("b", "join")
        self.assertTrue(black["cancelled"])
        self.assertEqual(["a3","e5","e4"], black["history"])
        self.assertEqual([], black["queue"])

    def test_manual_cancel(self):
        self.send("b", "premove", "e7e5")
        self.send("b", "cancel", revision=1)
        self.moves("a2a3")
        self.assertEqual(["a3"], self.state["history"])

    def test_sliding_expiry(self):
        old = self.state["expires"]
        with patch("main.time.time", return_value=old-1):
            self.assertEqual(old, self.send("b", "premove", "e7e5")["expires"])
            self.send("a","move","e2e5",422)
            self.assertEqual(old, self.send("a", "join")["expires"])
            self.moves("a2a3")
            self.assertEqual(old-1+main.WEEK, self.state["expires"])
        with patch("main.time.time", return_value=old+1):
            main.cleanup()
            self.assertEqual(old-1+main.WEEK, self.send("a", "join")["expires"])
            self.moves("a3a4")
            self.assertEqual(old+1+main.WEEK, self.state["expires"])

    def test_name_survives_expiry(self):
        self.send("a","create",name="a!",status=422)
        room = self.send("a","create",name="TeamBlue")
        self.assertTrue(room["owner"])
        self.code = "teamblue"
        self.send("b","restore",status=403)
        self.send("b","create",name="TEAMBLUE",status=409)
        self.assertFalse(self.send("b","join")["owner"])
        self.assertTrue(self.send("a","restore")["owner"])
        with patch("main.time.time", return_value=room["expires"]):
            main.cleanup()
            self.send("b","create",name="TeamBlue",status=409)
            self.send("b","join",status=404)
            new = self.send("a","join")
            self.assertTrue(new["waiting"])
            self.assertEqual("TeamBlue", new["id"])
            self.assertEqual([], new["history"])

    def computer(self, rating, swap):
        with patch("main.secrets.randbelow", return_value=swap):
            self.state = self.send("a", "create", elo=rating)
        self.code = self.state["id"]
        self.assertFalse(self.state["waiting"])
        self.assertEqual(rating, self.state["bot"]["elo"])
        self.assertEqual(2, len(self.state["bot"]["name"].split()))

    def test_computer_white_and_premove(self):
        self.computer(3000, 1)
        self.assertEqual("black", self.state["side"])
        self.send("b", "join", status=403)
        self.state = self.send("a", "premove", "e7e5")
        with patch("opponent.choose", return_value=main.chess.Move.from_uci("e2e4")):
            self.state = self.send("a", "sync", revision=1)
        self.assertEqual(["e4", "e5"], self.state["history"])
        self.assertEqual("white", self.state["turn"])
        self.assertEqual(self.state["bot"], self.send("a","join")["bot"])

    def test_computer_black(self):
        self.computer(300, 0)
        self.assertEqual("white", self.state["side"])
        self.moves("e2e4")
        with patch("opponent.choose", return_value=main.chess.Move.from_uci("c7c5")):
            self.state = self.send("a", "sync")
        self.assertEqual(["e4", "c5"], self.state["history"])
        self.assertEqual({"unchanged": True}, self.send("a","sync"))
        bot = self.state["bot"]
        self.state = self.send("a","resign")
        self.assertEqual({"unchanged": True}, self.send("a","sync"))
        self.assertEqual(bot,self.send("a","rematch")["bot"])

    def test_computer_validation(self):
        for value in (299, 3001, 1400.5):
            self.send("a","create",elo=value,status=422)
        self.send("a","create",elo=1200,name="Reserved",status=422)
        self.computer(1500, 1)
        with patch("opponent.choose", side_effect=TimeoutError):
            self.send("a","sync",status=503)
        self.assertEqual([],self.send("a","join")["history"])

    def test_player_names_follow_seats(self):
        self.state = self.send("a","rename",display="Alex\nVale")
        self.state = self.send("b","rename",display="Sam Reed")
        self.assertEqual({"white":"Alex Vale","black":"Sam Reed"},self.state["players"])
        self.send("c","rename",display="Third",status=403)
        self.send("a","rename",display="x"*33,status=422)
        self.state = self.send("a","resign")
        with patch("main.secrets.randbelow", return_value=1):
            new = self.send("b","rematch")
        self.assertEqual({"white":"Sam Reed","black":"Alex Vale"},new["players"])

    def test_expiry(self):
        with patch("main.time.time", return_value=self.state["expires"]):
            self.send("a","join",status=404)
            main.cleanup()
        with main.closing(sqlite3.connect(main.DB)) as db:
            self.assertEqual([], db.execute("SELECT * FROM rooms").fetchall())
