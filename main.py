# Tiny engine starter (MIT, see LICENSE): a working checkers entry to start
# from. It plays every game of the gauntlet through the env at
# MAKEFUN_ENV_URL: POST /game {} serves the game in play, POST /move
# {game, move} plays a move, and the loop ends when the env answers status
# "done".
#
# Its checkers is one move deep: of the legal moves the env lists (a
# capture is compulsory, so when one exists they all capture), it plays the
# one that takes the most pieces, then one that crowns a man, then one that
# moves a man rather than a king, then the first in the env's order. No
# clock and no random: the same position always gets the same move, so the
# trial's replay matches.
#
# Make it stronger with a real search under a fixed node or depth budget,
# never a clock: the env keeps your clock (clock_ms for the trial,
# clock_left_ms in every answer), and a move sized from it can differ on
# the replay. The house engines vary by the trial's sealed seed, so a line
# memorised from one game need not win the next. The rule: this file is
# the whole engine, at most 4,096 bytes as committed, Python 3.13 standard
# library only.

import json
import os
import sys
import urllib.error
import urllib.request

ENV_URL = os.environ.get("MAKEFUN_ENV_URL") or sys.exit("MAKEFUN_ENV_URL is not set")
FILES = "abcdefgh"


def post(path, body):
    """POST a JSON body to the env and return its JSON answer."""
    req = urllib.request.Request(
        ENV_URL + path,
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        sys.exit(f"{path}: HTTP {e.code} {e.read().decode(errors='replace')}")


def board_of(position):
    """The position's pieces as {square: letter}, e.g. {"a1": "b", "h8": "W"}.

    The position's first field holds one letter for each dark square, rank by
    rank from Black's side: a1 c1 e1 g1, b2 d2 f2 h2, ... b8 d8 f8 h8.
    """
    board = {}
    for i, letter in enumerate(position.split()[0]):
        rank = i // 4
        file = (i % 4) * 2 + rank % 2
        board[FILES[file] + str(rank + 1)] = letter
    return board


def squares(move):
    """A move's squares in turn: "a3c5e7" is ["a3", "c5", "e7"]."""
    return [move[i:i + 2] for i in range(0, len(move), 2)]


def choose(position, legal):
    """The legal move that takes the most, with the fixed tie-break."""
    board = board_of(position)

    def rank(move):
        path = squares(move)
        piece = board[path[0]]
        jumps = len(path) - 1 if abs(int(path[1][1]) - int(path[0][1])) == 2 else 0
        far = "8" if piece == "b" else "1" if piece == "w" else None
        crowns = far is not None and path[-1][1] == far
        return (-jumps, not crowns, piece.isupper())

    return min(legal, key=rank)


while True:
    g = post("/game", {})
    if g["status"] == "done":
        break
    while g["status"] == "your_move":
        g = post("/move", {"game": g["game"], "move": choose(g["position"], g["legal_moves"])})
    print(f"game {g['game']}: {g['outcome']} by {g['reason']}", file=sys.stderr)
print(f"done: {g.get('wins')} won, {g.get('draws')} drawn, {g.get('losses')} lost", file=sys.stderr)
