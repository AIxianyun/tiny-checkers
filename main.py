# English draughts (OpenSpiel / make.fun). Fixed-node fail-soft alpha-beta.
# Men 100, kings 130, a small piece-square table, capture-only quiescence.
# Iterative deepening stops at a fixed node budget. No clock, no randomness.
# A position with one legal move is played immediately.

import json
import os
import sys
import http.client
from urllib.parse import urlparse

MAN_VALUE = 100
KING_VALUE = 130
MATE = 100000
INF = 10**9
CAP = 9000

# Step and jump tables, direction order NW NE SW SE.
DR = (1, 1, -1, -1)
DF = (-1, 1, -1, 1)
ST = [-1] * 128
JP = [-1] * 128
for _sq in range(32):
    _r = _sq >> 2
    _f = ((_sq & 3) << 1) | (_r & 1)
    for _d in range(4):
        r1, f1 = _r + DR[_d], _f + DF[_d]
        if 0 <= r1 < 8 and 0 <= f1 < 8:
            ST[_sq * 4 + _d] = (r1 << 2) + (f1 >> 1)
            r2, f2 = r1 + DR[_d], f1 + DF[_d]
            if 0 <= r2 < 8 and 0 <= f2 < 8:
                JP[_sq * 4 + _d] = (r2 << 2) + (f2 >> 1)

# Black-oriented man table. White reads it through a half-turn (31 - sq).
ADV = (0, 1, 3, 6, 10, 16, 24, 0)
MAN = [0] * 32
KNG = [0] * 32
for _sq in range(32):
    _r = _sq >> 2
    _f = ((_sq & 3) << 1) | (_r & 1)
    v = ADV[_r]
    if 1 <= _r <= 6 and 2 <= _f <= 5:
        v += 3
    if _f in (0, 7):
        v -= 2
    if _r == 0 and _f in (2, 6):
        v += 8
    elif _r == 0 and _f == 4:
        v += 4
    MAN[_sq] = v
    KNG[_sq] = 3 * (min(_f, 7 - _f) + min(_r, 7 - _r)) - 4

NM = [""] * 32
SQ = {}
for _sq in range(32):
    _r = _sq >> 2
    _f = ((_sq & 3) << 1) | (_r & 1)
    name = "abcdefgh"[_f] + str(_r + 1)
    NM[_sq] = name
    SQ[name] = _sq

CROWN = (0xF0000000, 0xF)
# S: black, white, kings, side (0 black), quiet plies, game ply.
S = [0, 0, 0, 0, 0, 0]
U = []
TT = {}
HIST = [[0] * 1024, [0] * 1024]
KILL = [[-1, -1, -1, -1] for _ in range(64)]
NODES = 0
ABORT = False


def load(position, gply):
    squares, side, quiet = position.split()
    b = w = k = 0
    for i, c in enumerate(squares):
        bit = 1 << i
        if c in "bB":
            b |= bit
        elif c in "wW":
            w |= bit
        if c in "BW":
            k |= bit
    S[0], S[1], S[2] = b, w, k
    S[3] = 0 if side == "b" else 1
    S[4] = int(quiet)
    S[5] = gply
    U.clear()


def add_move(path, caps, crown, out):
    start, end = path[0], path[-1]
    for i in range(len(out) - 1, -1, -1):
        prev = out[i][0]
        if prev[0] != start:
            break
        if prev[-1] == end and out[i][1] == caps:
            return
    out.append((path, caps, crown))


def jumps(sq, king, first, last, occ, them, taken, path, out, side):
    found = False
    crown_mask = CROWN[side]
    base = sq * 4
    for d in range(first, last + 1):
        land = JP[base + d]
        if land < 0 or occ & (1 << land):
            continue
        mid_bit = 1 << ST[base + d]
        if (them & mid_bit) == 0:
            continue
        found = True
        taken2 = taken | mid_bit
        path2 = path + (land,)
        if (not king) and (crown_mask & (1 << land)):
            add_move(path2, taken2, True, out)
        else:
            jumps(land, king, first, last, occ & ~mid_bit, them & ~mid_bit, taken2, path2, out, side)
    if not found and taken:
        add_move(path, taken, False, out)


def generate():
    """Legal moves of the side to move: captures if any exist, otherwise steps."""
    b, w, k, side = S[0], S[1], S[2], S[3]
    us = b if side == 0 else w
    them = w if side == 0 else b
    occ = us | them
    out = []
    pcs = us
    while pcs:
        bit = pcs & -pcs
        sq = bit.bit_length() - 1
        pcs ^= bit
        king = (k & bit) != 0
        first = 0 if king or side == 0 else 2
        last = 3 if king else first + 1
        jumps(sq, king, first, last, occ ^ bit, them, 0, (sq,), out, side)
    if out:
        return out
    crown_mask = CROWN[side]
    pcs = us
    while pcs:
        bit = pcs & -pcs
        sq = bit.bit_length() - 1
        pcs ^= bit
        king = (k & bit) != 0
        first = 0 if king or side == 0 else 2
        last = 3 if king else first + 1
        base = sq * 4
        for d in range(first, last + 1):
            to = ST[base + d]
            if to < 0 or occ & (1 << to):
                continue
            crown = (not king) and (crown_mask & (1 << to)) != 0
            out.append(((sq, to), 0, crown))
    return out


def move_text(move):
    return "".join(NM[sq] for sq in move[0])


def make(move):
    path, caps, crown = move
    fr, to = path[0], path[-1]
    b, w, k, side, quiet, gply = S
    U.append((b, w, k, side, quiet, gply))
    bf, bt = 1 << fr, 1 << to
    if side == 0:
        b = (b & ~bf & ~caps) | bt
        w &= ~caps
    else:
        w = (w & ~bf & ~caps) | bt
        b &= ~caps
    was_king = k & bf
    k = (k & ~caps & ~bf) | (bt if crown or was_king else 0)
    S[0], S[1], S[2] = b, w, k
    S[3] = side ^ 1
    S[4] = 0 if caps else quiet + 1
    S[5] = gply + 1


def unmake():
    b, w, k, side, quiet, gply = U.pop()
    S[0], S[1], S[2], S[3], S[4], S[5] = b, w, k, side, quiet, gply


def evaluate():
    b, w, k, side = S[0], S[1], S[2], S[3]
    mat = pos = 0
    pcs = b
    while pcs:
        bit = pcs & -pcs
        sq = bit.bit_length() - 1
        pcs ^= bit
        if k & bit:
            mat += KING_VALUE
            pos += KNG[sq]
        else:
            mat += MAN_VALUE
            pos += MAN[sq]
    pcs = w
    while pcs:
        bit = pcs & -pcs
        sq = bit.bit_length() - 1
        pcs ^= bit
        if k & bit:
            mat -= KING_VALUE
            pos -= KNG[31 - sq]
        else:
            mat -= MAN_VALUE
            pos -= MAN[31 - sq]
    n = b.bit_count() + w.bit_count()
    # The side ahead gains a little more as pieces come off.
    score = mat + pos + mat * (24 - n) // 80
    return score if side == 0 else -score


def tt_key():
    return (S[0], S[1], S[2], S[3], S[4])


def to_tt(score, ply):
    if score > 90000:
        return score + ply
    if score < -90000:
        return score - ply
    return score


def from_tt(score, ply):
    if score > 90000:
        return score - ply
    if score < -90000:
        return score + ply
    return score


def move_score(move, tt_move, ply):
    path, caps, crown = move
    fr, to = path[0], path[-1]
    if tt_move is not None and fr == tt_move[0] and to == tt_move[1] and caps == tt_move[2]:
        return 1000000
    if caps:
        score = 10000 + (80 if crown else 0)
        kings = S[2]
        left = caps
        while left:
            bit = left & -left
            left ^= bit
            score += KING_VALUE if kings & bit else MAN_VALUE
        return score
    score = HIST[S[3]][fr * 32 + to]
    killer = KILL[ply]
    if killer[0] == fr and killer[1] == to:
        score += 4000
    elif killer[2] == fr and killer[3] == to:
        score += 3000
    if (S[2] & (1 << fr)) == 0:
        rank = to >> 2
        score += (rank if S[3] == 0 else 7 - rank) * 5
    else:
        score += KNG[to if S[3] == 0 else 31 - to]
    return score


def order(moves, ply):
    entry = TT.get(tt_key())
    tt_move = None if entry is None else (entry[3], entry[4], entry[5])
    ranked = [(-move_score(m, tt_move, ply), i, m) for i, m in enumerate(moves)]
    ranked.sort()
    return [m for _, _, m in ranked]


def remember_cutoff(move, ply, depth):
    path, caps, _crown = move
    if caps:
        return
    fr, to = path[0], path[-1]
    HIST[S[3]][fr * 32 + to] += depth * depth
    killer = KILL[ply]
    if killer[0] == fr and killer[1] == to:
        return
    killer[2], killer[3] = killer[0], killer[1]
    killer[0], killer[1] = fr, to


def negamax(depth, alpha, beta, ply):
    global NODES, ABORT
    NODES += 1
    if NODES > CAP or ply > 64:
        ABORT = True
        return 0
    if S[4] >= 40:
        return 0
    moves = generate()
    if not moves:
        return -MATE + S[5]
    if S[5] >= 400:
        return 0
    capturing = moves[0][1] != 0
    if depth <= 0 and not capturing:
        return evaluate()
    alpha0 = alpha
    best = -INF
    best_move = moves[0]
    key = None
    if depth > 0:
        key = tt_key()
        entry = TT.get(key)
        if entry is not None and entry[0] >= depth:
            flag, stored = entry[1], from_tt(entry[2], ply)
            if flag == 0 or (flag == 1 and stored >= beta) or (flag == 2 and stored <= alpha):
                return stored
    moves = order(moves, ply if ply < 64 else 63)
    child = depth - 1
    for i, move in enumerate(moves):
        make(move)
        if i == 0 or depth <= 1:
            score = -negamax(child, -beta, -alpha, ply + 1)
        else:
            score = -negamax(child, -alpha - 1, -alpha, ply + 1)
            if not ABORT and alpha < score < beta:
                score = -negamax(child, -beta, -alpha, ply + 1)
        unmake()
        if ABORT:
            return 0
        if score > best:
            best = score
            best_move = move
        if score > alpha:
            alpha = score
            if alpha >= beta:
                remember_cutoff(move, ply if ply < 64 else 63, depth)
                break
    if depth > 0 and key is not None:
        path, caps, _crown = best_move
        flag = 0 if best > alpha0 else 2
        if best >= beta:
            flag = 1
        TT[key] = (depth, flag, to_tt(best, ply), path[0], path[-1], caps)
    return best


def parse_legal(text):
    path = tuple(SQ[text[i : i + 2]] for i in range(0, len(text), 2))
    caps = 0
    for a, b in zip(path, path[1:]):
        ra, rb = a >> 2, b >> 2
        if abs(ra - rb) == 2:
            fa = ((a & 3) << 1) | (ra & 1)
            fb = ((b & 3) << 1) | (rb & 1)
            rm, fm = (ra + rb) >> 1, (fa + fb) >> 1
            caps |= 1 << ((rm << 2) + (fm >> 1))
    fr = path[0]
    king = (S[2] & (1 << fr)) != 0
    crown = (not king) and ((CROWN[S[3]] & (1 << path[-1])) != 0)
    return (path, caps, crown)


def choose(position, legal, gply):
    """Search to a fixed node budget. One legal move is returned at once."""
    global NODES, ABORT
    if len(legal) <= 1:
        return legal[0]
    load(position, gply)
    root_moves = [parse_legal(text) for text in legal]
    # Sanity: if our generator disagrees, still play only an env move.
    ours = {move_text(m) for m in generate()}
    if ours != set(legal):
        root_moves = [m for m in root_moves if move_text(m) in legal]
    for hist in HIST:
        for i in range(1024):
            hist[i] >>= 1
    for killer in KILL:
        killer[:] = [-1, -1, -1, -1]
    best_text = legal[0]
    NODES = 0
    for depth in range(1, 24):
        ABORT = False
        before = NODES
        alpha, beta = -INF, INF
        moves = order(list(root_moves), 0)
        best = -INF
        best_move = moves[0]
        for i, move in enumerate(moves):
            make(move)
            if i == 0:
                score = -negamax(depth - 1, -beta, -alpha, 1)
            else:
                score = -negamax(depth - 1, -alpha - 1, -alpha, 1)
                if not ABORT and alpha < score < beta:
                    score = -negamax(depth - 1, -beta, -alpha, 1)
            unmake()
            if ABORT:
                break
            if score > best:
                best = score
                best_move = move
            if score > alpha:
                alpha = score
        if ABORT:
            break
        best_text = move_text(best_move)
        TT[tt_key()] = (depth, 0, to_tt(best, 0), best_move[0][0], best_move[0][-1], best_move[1])
        if abs(best) > MATE - 500 or NODES >= CAP:
            break
        if NODES == before:
            break
    return best_text


def connect(url):
    parsed = urlparse(url)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    if parsed.scheme == "https":
        conn = http.client.HTTPSConnection(parsed.hostname, port, timeout=30)
    else:
        conn = http.client.HTTPConnection(parsed.hostname, port, timeout=30)
    return conn, (parsed.path or "").rstrip("/")


def main():
    url = os.environ.get("MAKEFUN_ENV_URL")
    if not url:
        sys.exit("MAKEFUN_ENV_URL is not set")
    conn, base = connect(url)

    def post(path, body):
        nonlocal conn
        data = json.dumps(body, separators=(",", ":")).encode()
        target = base + path
        for _try in range(2):
            try:
                conn.request("POST", target, data, {"content-type": "application/json"})
                res = conn.getresponse()
                raw = res.read()
            except Exception:
                conn.close()
                conn, _base = connect(url)
                continue
            if res.status == 400:
                return {"_http": 400}
            if res.status != 200:
                sys.exit(f"{path}: HTTP {res.status} {raw.decode(errors='replace')}")
            return json.loads(raw)
        sys.exit(f"{path}: connection failed")

    while True:
        game = post("/game", {})
        if game["status"] == "done":
            break
        while game["status"] == "your_move":
            legal = game["legal_moves"]
            pick = choose(game["position"], legal, game["plies"])
            order_try = [pick] + [m for m in legal if m != pick]
            for move in order_try:
                game = post("/move", {"game": game["game"], "move": move})
                if game.get("_http") == 400:
                    continue
                break
            else:
                sys.exit("no legal move accepted")
        print(f"game {game['game']}: {game['outcome']} by {game['reason']}", file=sys.stderr)
    print(
        f"done: {game.get('wins')} won, {game.get('draws')} drawn, {game.get('losses')} lost",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
