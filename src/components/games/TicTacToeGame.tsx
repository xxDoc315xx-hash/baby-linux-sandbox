import React, { useState, useEffect, useRef, useCallback } from "react";
import { RotateCcw, ArrowLeftRight } from "lucide-react";
import { playGameSound } from "./gameAudio";

type Mark = "X" | "O";
type Cell = Mark | null;
type Difficulty = "casual" | "tactical" | "core";

interface TicTacToeGameProps {
  muted: boolean;
  isFullscreen?: boolean;
}

const STATS_KEY = "doc_ada_game_ttt_stats";

const WIN_LINES: [number, number, number][] = [
  [0, 1, 2],
  [3, 4, 5],
  [6, 7, 8],
  [0, 3, 6],
  [1, 4, 7],
  [2, 5, 8],
  [0, 4, 8],
  [2, 4, 6],
];

function checkWinner(board: Cell[]): { winner: Mark | "draw" | null; line: [number, number, number] | null } {
  for (const line of WIN_LINES) {
    const [a, b, c] = line;
    if (board[a] && board[a] === board[b] && board[a] === board[c]) {
      return { winner: board[a], line };
    }
  }
  if (board.every((c) => c !== null)) {
    return { winner: "draw", line: null };
  }
  return { winner: null, line: null };
}

function minimax(board: Cell[], depth: number, isMax: boolean, aiMark: Mark, docMark: Mark): number {
  const { winner } = checkWinner(board);
  if (winner === aiMark) return 10 - depth;
  if (winner === docMark) return depth - 10;
  if (winner === "draw") return 0;

  if (isMax) {
    let best = -Infinity;
    for (let i = 0; i < 9; i++) {
      if (board[i] !== null) continue;
      board[i] = aiMark;
      best = Math.max(best, minimax(board, depth + 1, false, aiMark, docMark));
      board[i] = null;
    }
    return best;
  }
  let best = Infinity;
  for (let i = 0; i < 9; i++) {
    if (board[i] !== null) continue;
    board[i] = docMark;
    best = Math.min(best, minimax(board, depth + 1, true, aiMark, docMark));
    board[i] = null;
  }
  return best;
}

function findImmediateWin(board: Cell[], mark: Mark): number {
  for (let i = 0; i < 9; i++) {
    if (board[i] !== null) continue;
    board[i] = mark;
    const { winner } = checkWinner(board);
    board[i] = null;
    if (winner === mark) return i;
  }
  return -1;
}

function pickAiSquare(board: Cell[], aiMark: Mark, difficulty: Difficulty): number {
  const docMark: Mark = aiMark === "X" ? "O" : "X";
  const empties = board.map((v, i) => (v === null ? i : -1)).filter((i) => i >= 0);
  if (empties.length === 0) return -1;

  if (difficulty === "casual") {
    // Take immediate win if obvious, sometimes misses forks/blocks so Doc has fun openings
    const winIdx = findImmediateWin(board, aiMark);
    if (winIdx >= 0 && Math.random() < 0.75) return winIdx;
    const blockIdx = findImmediateWin(board, docMark);
    if (blockIdx >= 0 && Math.random() < 0.5) return blockIdx;
    return empties[Math.floor(Math.random() * empties.length)];
  }

  if (difficulty === "tactical") {
    const winIdx = findImmediateWin(board, aiMark);
    if (winIdx >= 0) return winIdx;
    const blockIdx = findImmediateWin(board, docMark);
    if (blockIdx >= 0) return blockIdx;
    if (Math.random() < 0.25) {
      return empties[Math.floor(Math.random() * empties.length)];
    }
  }

  // Optimal Minimax (Ship Core / Tactical fallback)
  let bestScore = -Infinity;
  let bestMoves: number[] = [];
  for (const idx of empties) {
    board[idx] = aiMark;
    const score = minimax(board, 0, false, aiMark, docMark);
    board[idx] = null;
    if (score > bestScore) {
      bestScore = score;
      bestMoves = [idx];
    } else if (score === bestScore) {
      bestMoves.push(idx);
    }
  }
  return bestMoves[Math.floor(Math.random() * bestMoves.length)];
}

export const TicTacToeGame: React.FC<TicTacToeGameProps> = ({ muted, isFullscreen = false }) => {
  const [board, setBoard] = useState<Cell[]>(() => Array<Cell>(9).fill(null));
  const [docMark, setDocMark] = useState<Mark>("X");
  const [turn, setTurn] = useState<Mark>("X");
  const [difficulty, setDifficulty] = useState<Difficulty>("tactical");
  const [winLine, setWinLine] = useState<[number, number, number] | null>(null);
  const [winner, setWinner] = useState<Mark | "draw" | null>(null);
  const [lastIdx, setLastIdx] = useState<number | null>(null);

  const [stats, setStats] = useState<{ wins: number; draws: number; losses: number }>(() => {
    try {
      const raw = localStorage.getItem(STATS_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        return {
          wins: Number(parsed.wins) || 0,
          draws: Number(parsed.draws) || 0,
          losses: Number(parsed.losses) || 0,
        };
      }
    } catch (_) {}
    return { wins: 0, draws: 0, losses: 0 };
  });

  const aiTimerRef = useRef<number | null>(null);
  const adaMark: Mark = docMark === "X" ? "O" : "X";

  const saveStats = useCallback((next: { wins: number; draws: number; losses: number }) => {
    setStats(next);
    try {
      localStorage.setItem(STATS_KEY, JSON.stringify(next));
    } catch (_) {}
  }, []);

  const resetMatch = useCallback((nextDocMark?: Mark) => {
    if (aiTimerRef.current) window.clearTimeout(aiTimerRef.current);
    if (nextDocMark) setDocMark(nextDocMark);
    setBoard(Array<Cell>(9).fill(null));
    setTurn("X");
    setWinLine(null);
    setWinner(null);
    setLastIdx(null);
  }, []);

  const commitMove = useCallback(
    (idx: number, mark: Mark, currentBoard: Cell[]) => {
      if (currentBoard[idx] !== null) return;
      const next = [...currentBoard];
      next[idx] = mark;
      setBoard(next);
      setLastIdx(idx);
      playGameSound(mark === docMark ? "chip" : "drop", muted);

      const res = checkWinner(next);
      if (res.winner === "X" || res.winner === "O") {
        setWinner(res.winner);
        setWinLine(res.line);
        if (res.winner === docMark) {
          saveStats({ ...stats, wins: stats.wins + 1 });
          playGameSound("win", muted);
        } else {
          saveStats({ ...stats, losses: stats.losses + 1 });
          playGameSound("lose", muted);
        }
        return;
      }

      if (res.winner === "draw") {
        setWinner("draw");
        saveStats({ ...stats, draws: stats.draws + 1 });
        return;
      }

      setTurn(mark === "X" ? "O" : "X");
    },
    [docMark, muted, saveStats, stats]
  );

  // Trigger Ada move
  useEffect(() => {
    if (winner !== null || turn !== adaMark) return;
    aiTimerRef.current = window.setTimeout(() => {
      const copy = [...board];
      const choice = pickAiSquare(copy, adaMark, difficulty);
      if (choice >= 0) {
        commitMove(choice, adaMark, board);
      }
    }, 340);
    return () => {
      if (aiTimerRef.current) window.clearTimeout(aiTimerRef.current);
    };
  }, [turn, winner, adaMark, board, difficulty, commitMove]);

  const handleCellClick = (idx: number) => {
    if (winner !== null || turn !== docMark || board[idx] !== null) return;
    commitMove(idx, docMark, board);
  };

  const handleSwapSides = () => {
    const next: Mark = docMark === "X" ? "O" : "X";
    resetMatch(next);
  };

  const statusText =
    winner === docMark
      ? "You won! Three in a row, Doc!"
      : winner === adaMark
      ? "Ada took this round!"
      : winner === "draw"
      ? "Cat's game — clean draw."
      : turn === docMark
      ? `Your turn (${docMark})`
      : `Ada is thinking (${adaMark})...`;

  return (
    <div className="space-y-3">
      {/* HUD & Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 rounded-xl bg-stone-900 border border-stone-800">
        <div className="flex flex-wrap items-center gap-4 text-sm">
          <span className="font-semibold text-white">{statusText}</span>
          <span className="text-xs text-stone-400 font-mono tabular-nums">
            Doc <span className="text-amber-400 font-bold">{stats.wins}</span> · Draws{" "}
            <span className="text-stone-200 font-bold">{stats.draws}</span> · Ada{" "}
            <span className="text-sky-400 font-bold">{stats.losses}</span>
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1 p-1 rounded-lg bg-stone-950 border border-stone-800">
            {(
              [
                { id: "casual", label: "Casual" },
                { id: "tactical", label: "Tactical" },
                { id: "core", label: "Ship Core" },
              ] as const
            ).map((d) => (
              <button
                key={d.id}
                type="button"
                onClick={() => {
                  setDifficulty(d.id);
                  resetMatch();
                }}
                className={`px-3 py-1.5 rounded-md text-xs font-medium cursor-pointer whitespace-nowrap shrink-0 transition-colors ${
                  difficulty === d.id
                    ? "bg-amber-600 text-white"
                    : "text-stone-400 hover:text-stone-200"
                }`}
              >
                {d.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={handleSwapSides}
            className="min-h-[38px] px-3 py-1.5 rounded-lg border border-stone-700 bg-stone-950 hover:bg-stone-800 text-stone-200 text-xs font-medium flex items-center gap-1.5 cursor-pointer whitespace-nowrap shrink-0"
          >
            <ArrowLeftRight className="w-3.5 h-3.5 text-amber-400" />
            <span>Play {docMark === "X" ? "O (2nd)" : "X (1st)"}</span>
          </button>

          <button
            type="button"
            onClick={() => resetMatch()}
            className="min-h-[38px] px-3.5 py-1.5 rounded-lg border border-stone-700 bg-stone-950 hover:bg-stone-800 text-stone-200 text-xs font-medium flex items-center gap-1.5 cursor-pointer whitespace-nowrap shrink-0"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>New Round</span>
          </button>
        </div>
      </div>

      {/* 3x3 Board Surface */}
      <div className="flex flex-col items-center justify-center rounded-xl border border-stone-800 bg-stone-900/70 p-4 sm:p-6">
        <div
          className={`w-full select-none ${
            isFullscreen ? "max-w-[420px]" : "max-w-[360px]"
          }`}
        >
          <div className="grid grid-cols-3 gap-3 p-3 rounded-2xl bg-stone-950 border-2 border-stone-800 shadow-2xl">
            {board.map((cell, idx) => {
              const isWinSq = winLine?.includes(idx) ?? false;
              const isLast = lastIdx === idx && cell !== null;
              const canPlay = winner === null && turn === docMark && cell === null;
              return (
                <button
                  key={idx}
                  type="button"
                  disabled={!canPlay && cell === null}
                  onClick={() => handleCellClick(idx)}
                  aria-label={`Square ${idx + 1}${cell ? `: ${cell}` : ""}`}
                  className={`aspect-square rounded-xl flex items-center justify-center border transition-all duration-150 ${
                    isWinSq
                      ? "bg-emerald-950/70 border-emerald-400 ring-2 ring-emerald-400/70 scale-[1.03]"
                      : isLast
                      ? "bg-stone-900 border-amber-500/50"
                      : canPlay
                      ? "bg-stone-900 border-stone-800 hover:border-amber-500/60 hover:bg-stone-800/80 cursor-pointer"
                      : "bg-stone-900/80 border-stone-800 cursor-default"
                  }`}
                >
                  {cell === "X" && (
                    <svg viewBox="0 0 64 64" className="w-[58%] h-[58%]" aria-hidden="true">
                      <path
                        d="M16 16 L48 48 M48 16 L16 48"
                        stroke="#fbbf24"
                        strokeWidth="8"
                        strokeLinecap="round"
                      />
                    </svg>
                  )}
                  {cell === "O" && (
                    <svg viewBox="0 0 64 64" className="w-[58%] h-[58%]" aria-hidden="true">
                      <circle
                        cx="32"
                        cy="32"
                        r="18"
                        fill="none"
                        stroke="#38bdf8"
                        strokeWidth="8"
                      />
                    </svg>
                  )}
                </button>
              );
            })}
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-xs text-stone-400">
            <div className="flex items-center gap-4">
              <span className="flex items-center gap-1.5">
                <span className="font-bold text-amber-400">{docMark}</span>
                <span>You</span>
              </span>
              <span className="flex items-center gap-1.5">
                <span className="font-bold text-sky-400">{adaMark}</span>
                <span>Ada</span>
              </span>
            </div>

            {winner !== null && (
              <button
                type="button"
                onClick={() => resetMatch()}
                className="min-h-[38px] px-5 py-1.5 rounded-xl bg-amber-600 hover:bg-amber-500 text-white text-xs font-semibold cursor-pointer"
              >
                Play Again
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
