"""
Pure-Python Full-Rules Chess Engine + Alpha-Beta AI (with Quiescence & Piece-Square Tables).
Zero GPU VRAM, zero external C dependencies, instant CPU play online or offline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import Optional

PIECE_VALUES: dict[str, int] = {
    "p": 100,
    "n": 320,
    "b": 330,
    "r": 500,
    "q": 900,
    "k": 20000,
}

PAWN_PST = [
     0,  0,  0,  0,  0,  0,  0,  0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
     5,  5, 10, 27, 27, 10,  5,  5,
     0,  0,  0, 24, 24,  0,  0,  0,
     5, -5,-10,  0,  0,-10, -5,  5,
     5, 10, 10,-22,-22, 10, 10,  5,
     0,  0,  0,  0,  0,  0,  0,  0,
]

KNIGHT_PST = [
    -50,-40,-30,-30,-30,-30,-40,-50,
    -40,-20,  0,  0,  0,  0,-20,-40,
    -30,  0, 10, 15, 15, 10,  0,-30,
    -30,  5, 15, 20, 20, 15,  5,-30,
    -30,  0, 15, 20, 20, 15,  0,-30,
    -30,  5, 10, 15, 15, 10,  5,-30,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -50,-40,-30,-30,-30,-30,-40,-50,
]

BISHOP_PST = [
    -20,-10,-10,-10,-10,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5, 10, 10,  5,  0,-10,
    -10,  5,  5, 10, 10,  5,  5,-10,
    -10,  0, 10, 10, 10, 10,  0,-10,
    -10, 10, 10, 10, 10, 10, 10,-10,
    -10,  5,  0,  0,  0,  0,  5,-10,
    -20,-10,-10,-10,-10,-10,-10,-20,
]

ROOK_PST = [
     0,  0,  0,  0,  0,  0,  0,  0,
     5, 10, 10, 10, 10, 10, 10,  5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
     0,  0,  0,  5,  5,  0,  0,  0,
]

QUEEN_PST = [
    -20,-10,-10, -5, -5,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5,  5,  5,  5,  0,-10,
     -5,  0,  5,  5,  5,  5,  0, -5,
      0,  0,  5,  5,  5,  5,  0, -5,
    -10,  5,  5,  5,  5,  5,  0,-10,
    -10,  0,  5,  0,  0,  0,  0,-10,
    -20,-10,-10, -5, -5,-10,-10,-20,
]

KING_MID_PST = [
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -20,-30,-30,-40,-40,-30,-30,-20,
    -10,-20,-20,-20,-20,-20,-20,-10,
     20, 20,  0,  0,  0,  0, 20, 20,
     20, 30, 10,  0,  0, 10, 30, 20,
]

PST_BY_TYPE: dict[str, list[int]] = {
    "p": PAWN_PST,
    "n": KNIGHT_PST,
    "b": BISHOP_PST,
    "r": ROOK_PST,
    "q": QUEEN_PST,
    "k": KING_MID_PST,
}


@dataclass(frozen=True)
class Piece:
    color: str  # "w" | "b"
    type: str   # "p" | "n" | "b" | "r" | "q" | "k"


@dataclass
class CastlingRights:
    wK: bool = True
    wQ: bool = True
    bK: bool = True
    bQ: bool = True

    def clone(self) -> "CastlingRights":
        return CastlingRights(self.wK, self.wQ, self.bK, self.bQ)


@dataclass
class ChessMove:
    from_sq: int
    to_sq: int
    piece: Piece
    captured: Optional[Piece] = None
    promotion: Optional[str] = None
    is_castle: Optional[str] = None  # "K" | "Q"
    is_en_passant: bool = False


@dataclass
class GameState:
    board: list[Optional[Piece]]
    turn: str = "w"
    castling: CastlingRights = field(default_factory=CastlingRights)
    ep_square: Optional[int] = None
    half_move_clock: int = 0
    full_move_number: int = 1
    position_history: list[str] = field(default_factory=list)


@dataclass
class GameStatus:
    over: bool
    result: str  # "ongoing" | "checkmate" | "stalemate" | "draw"
    winner: Optional[str] = None
    reason: str = ""
    in_check: bool = False


def rc_to_idx(r: int, c: int) -> int:
    return r * 8 + c


def idx_to_rc(idx: int) -> tuple[int, int]:
    return idx // 8, idx % 8


def idx_to_coord(idx: int) -> str:
    r, c = idx_to_rc(idx)
    return f"{'abcdefgh'[c]}{8 - r}"


def serialize_position(state: GameState) -> str:
    chars = []
    for p in state.board:
        if p is None:
            chars.append(".")
        else:
            chars.append(p.type.upper() if p.color == "w" else p.type)
    cast = (
        ("K" if state.castling.wK else "")
        + ("Q" if state.castling.wQ else "")
        + ("k" if state.castling.bK else "")
        + ("q" if state.castling.bQ else "")
    ) or "-"
    ep = "-" if state.ep_square is None else str(state.ep_square)
    return f"{''.join(chars)}:{state.turn}:{cast}:{ep}"


def create_initial_game_state() -> GameState:
    back_rank = ["r", "n", "b", "q", "k", "b", "n", "r"]
    board: list[Optional[Piece]] = [None] * 64
    for c in range(8):
        board[rc_to_idx(0, c)] = Piece("b", back_rank[c])
        board[rc_to_idx(1, c)] = Piece("b", "p")
        board[rc_to_idx(6, c)] = Piece("w", "p")
        board[rc_to_idx(7, c)] = Piece("w", back_rank[c])
    state = GameState(
        board=board,
        turn="w",
        castling=CastlingRights(True, True, True, True),
        ep_square=None,
        half_move_clock=0,
        full_move_number=1,
        position_history=[],
    )
    state.position_history = [serialize_position(state)]
    return state


def is_square_attacked(board: list[Optional[Piece]], square: int, by_color: str) -> bool:
    tr, tc = idx_to_rc(square)

    # Pawns
    pawn_dir = 1 if by_color == "w" else -1
    pr = tr + pawn_dir
    if 0 <= pr < 8:
        for dc in (-1, 1):
            pc = tc + dc
            if 0 <= pc < 8:
                p = board[rc_to_idx(pr, pc)]
                if p and p.color == by_color and p.type == "p":
                    return True

    # Knights
    for dr, dc in ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)):
        r, c = tr + dr, tc + dc
        if 0 <= r < 8 and 0 <= c < 8:
            p = board[rc_to_idx(r, c)]
            if p and p.color == by_color and p.type == "n":
                return True

    # Kings
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            r, c = tr + dr, tc + dc
            if 0 <= r < 8 and 0 <= c < 8:
                p = board[rc_to_idx(r, c)]
                if p and p.color == by_color and p.type == "k":
                    return True

    # Orthogonal (Rook / Queen)
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        r, c = tr + dr, tc + dc
        while 0 <= r < 8 and 0 <= c < 8:
            p = board[rc_to_idx(r, c)]
            if p is not None:
                if p.color == by_color and p.type in ("r", "q"):
                    return True
                break
            r += dr
            c += dc

    # Diagonal (Bishop / Queen)
    for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        r, c = tr + dr, tc + dc
        while 0 <= r < 8 and 0 <= c < 8:
            p = board[rc_to_idx(r, c)]
            if p is not None:
                if p.color == by_color and p.type in ("b", "q"):
                    return True
                break
            r += dr
            c += dc

    return False


def find_king_square(board: list[Optional[Piece]], color: str) -> int:
    for i, p in enumerate(board):
        if p and p.color == color and p.type == "k":
            return i
    return -1


def is_king_in_check(board: list[Optional[Piece]], color: str) -> bool:
    k_sq = find_king_square(board, color)
    if k_sq < 0:
        return False
    return is_square_attacked(board, k_sq, "b" if color == "w" else "w")


def _generate_pseudo_legal_moves(state: GameState) -> list[ChessMove]:
    moves: list[ChessMove] = []
    board = state.board
    turn = state.turn
    castling = state.castling
    ep_square = state.ep_square
    opp = "b" if turn == "w" else "w"

    for frm in range(64):
        piece = board[frm]
        if not piece or piece.color != turn:
            continue
        r, c = idx_to_rc(frm)

        if piece.type == "p":
            d = -1 if turn == "w" else 1
            start_row = 6 if turn == "w" else 1
            promo_row = 0 if turn == "w" else 7
            one_r = r + d
            if 0 <= one_r < 8:
                one_idx = rc_to_idx(one_r, c)
                if board[one_idx] is None:
                    if one_r == promo_row:
                        for promo in ("q", "r", "b", "n"):
                            moves.append(ChessMove(frm, one_idx, piece, promotion=promo))
                    else:
                        moves.append(ChessMove(frm, one_idx, piece))
                        if r == start_row:
                            two_idx = rc_to_idx(r + d * 2, c)
                            if board[two_idx] is None:
                                moves.append(ChessMove(frm, two_idx, piece))

                for dc in (-1, 1):
                    nc = c + dc
                    if nc < 0 or nc >= 8:
                        continue
                    cap_idx = rc_to_idx(one_r, nc)
                    target = board[cap_idx]
                    if target and target.color == opp:
                        if one_r == promo_row:
                            for promo in ("q", "r", "b", "n"):
                                moves.append(ChessMove(frm, cap_idx, piece, captured=target, promotion=promo))
                        else:
                            moves.append(ChessMove(frm, cap_idx, piece, captured=target))
                    elif ep_square == cap_idx:
                        ep_pawn = board[rc_to_idx(r, nc)]
                        if ep_pawn and ep_pawn.color == opp and ep_pawn.type == "p":
                            moves.append(
                                ChessMove(frm, cap_idx, piece, captured=ep_pawn, is_en_passant=True)
                            )

        elif piece.type == "n":
            for dr, dc in ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < 8 and 0 <= nc < 8:
                    to = rc_to_idx(nr, nc)
                    target = board[to]
                    if target is None or target.color == opp:
                        moves.append(ChessMove(frm, to, piece, captured=target))

        elif piece.type in ("b", "r", "q"):
            dirs: list[tuple[int, int]] = []
            if piece.type in ("b", "q"):
                dirs.extend([(-1, -1), (-1, 1), (1, -1), (1, 1)])
            if piece.type in ("r", "q"):
                dirs.extend([(-1, 0), (1, 0), (0, -1), (0, 1)])
            for dr, dc in dirs:
                nr, nc = r + dr, c + dc
                while 0 <= nr < 8 and 0 <= nc < 8:
                    to = rc_to_idx(nr, nc)
                    target = board[to]
                    if target is None:
                        moves.append(ChessMove(frm, to, piece))
                    else:
                        if target.color == opp:
                            moves.append(ChessMove(frm, to, piece, captured=target))
                        break
                    nr += dr
                    nc += dc

        elif piece.type == "k":
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        to = rc_to_idx(nr, nc)
                        target = board[to]
                        if target is None or target.color == opp:
                            moves.append(ChessMove(frm, to, piece, captured=target))

            home_row = 7 if turn == "w" else 0
            if r == home_row and c == 4 and not is_square_attacked(board, frm, opp):
                can_k = castling.wK if turn == "w" else castling.bK
                can_q = castling.wQ if turn == "w" else castling.bQ
                rook_k = board[rc_to_idx(home_row, 7)]
                if (
                    can_k
                    and board[rc_to_idx(home_row, 5)] is None
                    and board[rc_to_idx(home_row, 6)] is None
                    and rook_k
                    and rook_k.type == "r"
                    and rook_k.color == turn
                    and not is_square_attacked(board, rc_to_idx(home_row, 5), opp)
                    and not is_square_attacked(board, rc_to_idx(home_row, 6), opp)
                ):
                    moves.append(ChessMove(frm, rc_to_idx(home_row, 6), piece, is_castle="K"))

                rook_q = board[rc_to_idx(home_row, 0)]
                if (
                    can_q
                    and board[rc_to_idx(home_row, 3)] is None
                    and board[rc_to_idx(home_row, 2)] is None
                    and board[rc_to_idx(home_row, 1)] is None
                    and rook_q
                    and rook_q.type == "r"
                    and rook_q.color == turn
                    and not is_square_attacked(board, rc_to_idx(home_row, 3), opp)
                    and not is_square_attacked(board, rc_to_idx(home_row, 2), opp)
                ):
                    moves.append(ChessMove(frm, rc_to_idx(home_row, 2), piece, is_castle="Q"))

    return moves


def apply_move(state: GameState, move: ChessMove, track_history: bool = True) -> GameState:
    board = list(state.board)
    castling = state.castling.clone()
    fr, fc = idx_to_rc(move.from_sq)
    tr, tc = idx_to_rc(move.to_sq)

    board[move.from_sq] = None
    board[move.to_sq] = Piece(move.piece.color, move.promotion) if move.promotion else move.piece

    if move.is_en_passant:
        board[rc_to_idx(fr, tc)] = None

    if move.is_castle == "K":
        board[rc_to_idx(fr, 5)] = board[rc_to_idx(fr, 7)]
        board[rc_to_idx(fr, 7)] = None
    elif move.is_castle == "Q":
        board[rc_to_idx(fr, 3)] = board[rc_to_idx(fr, 0)]
        board[rc_to_idx(fr, 0)] = None

    if move.piece.type == "k":
        if move.piece.color == "w":
            castling.wK = False
            castling.wQ = False
        else:
            castling.bK = False
            castling.bQ = False
    if move.from_sq == rc_to_idx(7, 7) or move.to_sq == rc_to_idx(7, 7):
        castling.wK = False
    if move.from_sq == rc_to_idx(7, 0) or move.to_sq == rc_to_idx(7, 0):
        castling.wQ = False
    if move.from_sq == rc_to_idx(0, 7) or move.to_sq == rc_to_idx(0, 7):
        castling.bK = False
    if move.from_sq == rc_to_idx(0, 0) or move.to_sq == rc_to_idx(0, 0):
        castling.bQ = False

    ep_square = None
    if move.piece.type == "p" and abs(tr - fr) == 2:
        ep_square = rc_to_idx((fr + tr) // 2, fc)

    next_turn = "b" if state.turn == "w" else "w"
    next_half = 0 if (move.piece.type == "p" or move.captured is not None) else state.half_move_clock + 1
    next_full = state.full_move_number + 1 if state.turn == "b" else state.full_move_number

    next_state = GameState(
        board=board,
        turn=next_turn,
        castling=castling,
        ep_square=ep_square,
        half_move_clock=next_half,
        full_move_number=next_full,
        position_history=list(state.position_history) if track_history else state.position_history,
    )
    if track_history:
        next_state.position_history.append(serialize_position(next_state))
    return next_state


def generate_legal_moves(state: GameState) -> list[ChessMove]:
    legal: list[ChessMove] = []
    for m in _generate_pseudo_legal_moves(state):
        nxt = apply_move(state, m, track_history=False)
        if not is_king_in_check(nxt.board, state.turn):
            legal.append(m)
    return legal


def _has_insufficient_material(board: list[Optional[Piece]]) -> bool:
    w_minors: list[tuple[str, int]] = []
    b_minors: list[tuple[str, int]] = []
    for i, p in enumerate(board):
        if p is None or p.type == "k":
            continue
        if p.type in ("p", "r", "q"):
            return False
        r, c = idx_to_rc(i)
        sq_color = (r + c) % 2
        if p.color == "w":
            w_minors.append((p.type, sq_color))
        else:
            b_minors.append((p.type, sq_color))

    if not w_minors and not b_minors:
        return True
    if len(w_minors) == 1 and not b_minors:
        return True
    if len(b_minors) == 1 and not w_minors:
        return True
    if (
        len(w_minors) == 1
        and len(b_minors) == 1
        and w_minors[0][0] == "b"
        and b_minors[0][0] == "b"
        and w_minors[0][1] == b_minors[0][1]
    ):
        return True
    return False


def get_game_status(state: GameState) -> GameStatus:
    legal = generate_legal_moves(state)
    in_check = is_king_in_check(state.board, state.turn)

    if not legal:
        if in_check:
            return GameStatus(
                over=True,
                result="checkmate",
                winner="b" if state.turn == "w" else "w",
                reason="Checkmate",
                in_check=True,
            )
        return GameStatus(over=True, result="stalemate", reason="Stalemate", in_check=False)

    if state.half_move_clock >= 100:
        return GameStatus(over=True, result="draw", reason="50-move draw", in_check=in_check)

    if _has_insufficient_material(state.board):
        return GameStatus(over=True, result="draw", reason="Insufficient material", in_check=in_check)

    if state.position_history:
        current_pos = state.position_history[-1]
        if state.position_history.count(current_pos) >= 3:
            return GameStatus(over=True, result="draw", reason="Threefold repetition", in_check=in_check)

    return GameStatus(over=False, result="ongoing", in_check=in_check)


def move_to_san(state_before: GameState, move: ChessMove) -> str:
    after = apply_move(state_before, move, track_history=False)
    next_legal = generate_legal_moves(after)
    opp_in_check = is_king_in_check(after.board, after.turn)
    suffix = "#" if (not next_legal and opp_in_check) else ("+" if opp_in_check else "")

    if move.is_castle == "K":
        return f"O-O{suffix}"
    if move.is_castle == "Q":
        return f"O-O-O{suffix}"

    dest = idx_to_coord(move.to_sq)
    if move.piece.type == "p":
        _, fc = idx_to_rc(move.from_sq)
        cap_prefix = f"{'abcdefgh'[fc]}x" if move.captured else ""
        promo_part = f"={move.promotion.upper()}" if move.promotion else ""
        return f"{cap_prefix}{dest}{promo_part}{suffix}"

    piece_char = move.piece.type.upper()
    same_type = [
        m for m in generate_legal_moves(state_before)
        if m.piece.type == move.piece.type and m.to_sq == move.to_sq and m.from_sq != move.from_sq
    ]
    disambig = ""
    if same_type:
        fr, fc = idx_to_rc(move.from_sq)
        same_file = any(idx_to_rc(m.from_sq)[1] == fc for m in same_type)
        same_rank = any(idx_to_rc(m.from_sq)[0] == fr for m in same_type)
        if not same_file:
            disambig = "abcdefgh"[fc]
        elif not same_rank:
            disambig = str(8 - fr)
        else:
            disambig = f"{'abcdefgh'[fc]}{8 - fr}"

    cap = "x" if move.captured else ""
    return f"{piece_char}{disambig}{cap}{dest}{suffix}"


def _evaluate_board(board: list[Optional[Piece]], perspective: str) -> int:
    score = 0
    for i, p in enumerate(board):
        if p is None:
            continue
        r, c = idx_to_rc(i)
        table_idx = i if p.color == "w" else rc_to_idx(7 - r, c)
        val = PIECE_VALUES[p.type] + PST_BY_TYPE[p.type][table_idx]
        score += val if p.color == "w" else -val
    return score if perspective == "w" else -score


def _move_priority(m: ChessMove) -> int:
    score = 0
    if m.captured is not None:
        score += 10 * PIECE_VALUES[m.captured.type] - PIECE_VALUES[m.piece.type]
    if m.promotion is not None:
        score += PIECE_VALUES[m.promotion]
    if m.is_castle is not None:
        score += 60
    return score


def _order_moves(moves: list[ChessMove]) -> list[ChessMove]:
    moves.sort(key=_move_priority, reverse=True)
    return moves


def _quiescence(state: GameState, alpha: int, beta: int, depth_left: int) -> int:
    stand_pat = _evaluate_board(state.board, state.turn)
    if depth_left <= 0:
        return stand_pat
    if stand_pat >= beta:
        return beta
    if alpha < stand_pat:
        alpha = stand_pat

    captures = _order_moves(
        [m for m in generate_legal_moves(state) if m.captured is not None or m.promotion == "q"]
    )
    for m in captures:
        nxt = apply_move(state, m, track_history=False)
        score = -_quiescence(nxt, -beta, -alpha, depth_left - 1)
        if score >= beta:
            return beta
        if score > alpha:
            alpha = score
    return alpha


def _alpha_beta(state: GameState, depth: int, alpha: int, beta: int, use_quiescence: bool) -> int:
    legal = generate_legal_moves(state)
    if not legal:
        if is_king_in_check(state.board, state.turn):
            return -50000 - depth * 100
        return 0
    if depth <= 0:
        return _quiescence(state, alpha, beta, 3) if use_quiescence else _evaluate_board(state.board, state.turn)

    _order_moves(legal)
    for m in legal:
        nxt = apply_move(state, m, track_history=False)
        score = -_alpha_beta(nxt, depth - 1, -beta, -alpha, use_quiescence)
        if score >= beta:
            return beta
        if score > alpha:
            alpha = score
    return alpha


def pick_ada_chess_move(state: GameState, difficulty: str = "tactical") -> Optional[ChessMove]:
    legal = generate_legal_moves(state)
    if not legal:
        return None

    depth = 1 if difficulty == "casual" else (2 if difficulty == "tactical" else 3)
    use_quiescence = difficulty != "casual"

    _order_moves(legal)
    scored: list[tuple[float, ChessMove]] = []
    alpha = -10**9
    beta = 10**9

    for m in legal:
        nxt = apply_move(state, m, track_history=False)
        score = float(-_alpha_beta(nxt, depth - 1, -beta, -alpha, use_quiescence))
        if difficulty == "casual":
            score += (random.random() - 0.5) * 65.0
        scored.append((score, m))
        if score > alpha:
            alpha = int(score)

    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[0][1]


def perft(state: GameState, depth: int) -> int:
    if depth == 0:
        return 1
    moves = generate_legal_moves(state)
    if depth == 1:
        return len(moves)
    return sum(perft(apply_move(state, m, track_history=False), depth - 1) for m in moves)
