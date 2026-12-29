"""
Ada Standalone RL Game Trainer (Pure-Python Tabular Q-Learning · Optional Gymnasium)
Trains a real self-learning CartPole agent on CPU in seconds and saves its learned
Q-table to AdaData/rl_brain_cartpole.json so Ada keeps improving across runs.

Works two ways:
  - With Gymnasium installed (`pip install "gymnasium[classic-control]"`):
    uses real Gymnasium CartPole-v1 (and opens a live visual window with `--watch`).
  - Without Gymnasium installed:
    uses built-in CartPole-v1 physics with zero extra downloads!

Examples:
  python ada_rl_trainer.py                    # Train 800 episodes, save brain, evaluate
  python ada_rl_trainer.py --watch          # Train/load brain and watch it balance
  python ada_rl_trainer.py --test           # Evaluate saved brain (no exploration)
  python ada_rl_trainer.py --episodes 1200 --reset
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import time
from datetime import datetime, timezone

try:
    import gymnasium as gym  # type: ignore
except Exception:
    gym = None


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BRAIN_PATH = os.path.join(SCRIPT_DIR, "AdaData", "rl_brain_cartpole.json")


class MiniCartPoleEnv:
    """Exact pure-Python CartPole-v1 physics (zero dependencies)."""

    def __init__(self, max_steps: int = 500):
        self.gravity = 9.8
        self.masscart = 1.0
        self.masspole = 0.1
        self.total_mass = self.masscart + self.masspole
        self.length = 0.5  # half pole length
        self.polemass_length = self.masspole * self.length
        self.force_mag = 10.0
        self.tau = 0.02
        self.theta_threshold_radians = 12 * 2 * math.pi / 360
        self.x_threshold = 2.4
        self.max_steps = max_steps
        self.steps = 0
        self.state = (0.0, 0.0, 0.0, 0.0)

    def reset(self, seed: int | None = None):
        if seed is not None:
            random.seed(seed)
        self.steps = 0
        self.state = tuple(random.uniform(-0.05, 0.05) for _ in range(4))
        return self.state, {}

    def step(self, action: int):
        x, x_dot, theta, theta_dot = self.state
        force = self.force_mag if action == 1 else -self.force_mag
        costheta = math.cos(theta)
        sintheta = math.sin(theta)

        temp = (force + self.polemass_length * (theta_dot ** 2) * sintheta) / self.total_mass
        thetaacc = (self.gravity * sintheta - costheta * temp) / (
            self.length * (4.0 / 3.0 - self.masspole * (costheta ** 2) / self.total_mass)
        )
        xacc = temp - self.polemass_length * thetaacc * costheta / self.total_mass

        x = x + self.tau * x_dot
        x_dot = x_dot + self.tau * xacc
        theta = theta + self.tau * theta_dot
        theta_dot = theta_dot + self.tau * thetaacc
        self.state = (x, x_dot, theta, theta_dot)
        self.steps += 1

        terminated = bool(
            x < -self.x_threshold
            or x > self.x_threshold
            or theta < -self.theta_threshold_radians
            or theta > self.theta_threshold_radians
        )
        truncated = bool(self.steps >= self.max_steps)
        reward = 1.0
        return self.state, reward, terminated, truncated, {}

    def render_ascii(self) -> str:
        x, _, theta, _ = self.state
        width = 41
        center = max(0, min(width - 1, int(((x + self.x_threshold) / (2 * self.x_threshold)) * (width - 1))))
        lean = max(-4, min(4, int(round(theta / self.theta_threshold_radians * 4))))
        bar = ["-"] * width
        bar[center] = "O"
        tip_char = "|" if lean == 0 else ("/" if lean > 0 else "\\")
        pole_line = [" "] * width
        tip_pos = max(0, min(width - 1, center + lean))
        pole_line[tip_pos] = tip_char
        return f"  {''.join(pole_line)}\n  {''.join(bar)}  step={self.steps:3d} x={x:+.2f} ang={math.degrees(theta):+5.1f}deg"

    def close(self):
        pass


def make_env(render_human: bool = False):
    if gym is not None:
        try:
            mode = "human" if render_human else None
            env = gym.make("CartPole-v1", render_mode=mode)
            return env, "gymnasium"
        except Exception:
            pass
    return MiniCartPoleEnv(), "builtin-python"


def _bucket(val: float, low: float, high: float, bins: int) -> int:
    if bins <= 1:
        return 0
    if val <= low:
        return 0
    if val >= high:
        return bins - 1
    ratio = (val - low) / (high - low)
    return min(bins - 1, max(0, int(ratio * bins)))


def discretize(obs) -> str:
    # (x, x_dot, theta, theta_dot) -> compact state key tuned for tabular CartPole-v1
    x = float(obs[0])
    x_dot = float(obs[1])
    theta = float(obs[2])
    theta_dot = float(obs[3])
    bx = _bucket(x, -2.4, 2.4, 3)
    bxd = _bucket(x_dot, -2.5, 2.5, 3)
    bt = _bucket(theta, -0.21, 0.21, 10)
    btd = _bucket(theta_dot, -3.0, 3.0, 12)
    return f"{bx},{bxd},{bt},{btd}"


def load_brain(path: str) -> dict:
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("q"), dict):
                return data
        except Exception:
            pass
    return {
        "env": "CartPole-v1",
        "version": 1,
        "episodes": 0,
        "bestScore": 0,
        "lastAvg50": 0.0,
        "updatedAt": "",
        "q": {},
    }


def save_brain(path: str, brain: dict):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    brain["updatedAt"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(brain, f, indent=2)


def get_q(q_table: dict, state_key: str) -> list[float]:
    vals = q_table.get(state_key)
    if not isinstance(vals, list) or len(vals) != 2:
        vals = [0.0, 0.0]
        q_table[state_key] = vals
    return vals


def choose_action(q_table: dict, state_key: str, epsilon: float) -> int:
    if random.random() < epsilon:
        return random.randint(0, 1)
    q0, q1 = get_q(q_table, state_key)
    if q0 == q1:
        return random.randint(0, 1)
    return 0 if q0 > q1 else 1


def evaluate_brain(q_table: dict, runs: int = 10, watch: bool = False) -> float:
    env, backend = make_env(render_human=(watch and gym is not None))
    scores = []
    try:
        for ep in range(runs):
            obs, _ = env.reset()
            s = discretize(obs)
            total = 0
            while True:
                action = choose_action(q_table, s, epsilon=0.0)
                obs, _reward, terminated, truncated, _ = env.step(action)
                total += 1
                if watch and backend != "gymnasium" and total % 10 == 0:
                    print(env.render_ascii())
                    time.sleep(0.03)
                elif watch and backend == "gymnasium":
                    time.sleep(0.015)
                if terminated or truncated:
                    break
                s = discretize(obs)
            scores.append(total)
            if watch:
                print(f"  [Watch Run {ep + 1}/{runs}] balanced for {total} steps ({backend})")
        return sum(scores) / max(1, len(scores))
    finally:
        env.close()


def train(
    episodes: int = 800,
    brain_path: str = DEFAULT_BRAIN_PATH,
    reset: bool = False,
    watch: bool = False,
    test_only: bool = False,
    quiet: bool = False,
) -> dict:
    brain = load_brain(brain_path) if not reset else load_brain("__missing__")
    q_table: dict = brain["q"]
    env, backend = make_env(render_human=False)

    if not quiet:
        print(f"Ada RL Trainer · CartPole-v1 · backend={backend} · saved episodes={brain['episodes']}")

    if test_only:
        avg = evaluate_brain(q_table, runs=10 if not watch else 3, watch=watch)
        if not quiet:
            print(f"Evaluation average (no exploration): {avg:.1f} / 500 steps")
        return {"backend": backend, "evalAvg": avg, "episodes": brain["episodes"], "bestScore": brain["bestScore"]}

    start_ep = int(brain.get("episodes", 0))
    gamma = 0.99
    recent: list[int] = []
    best_score = int(brain.get("bestScore", 0))
    t0 = time.perf_counter()

    try:
        for i in range(episodes):
            ep_idx = start_ep + i
            progress = i / max(1, episodes - 1)
            epsilon = max(0.01, 1.0 - 0.99 * min(1.0, progress / 0.72))
            alpha = max(0.08, 0.55 * (1.0 - 0.8 * progress))

            obs, _ = env.reset()
            s = discretize(obs)
            steps = 0

            while True:
                action = choose_action(q_table, s, epsilon)
                next_obs, reward, terminated, truncated, _ = env.step(action)
                steps += 1
                ns = discretize(next_obs)

                q_vals = get_q(q_table, s)
                if terminated:
                    # Slight penalty for dropping pole early speeds up convergence
                    target = -1.0 if steps < 500 else reward
                elif truncated:
                    target = reward
                else:
                    next_best = max(get_q(q_table, ns))
                    target = reward + gamma * next_best
                q_vals[action] = q_vals[action] + alpha * (target - q_vals[action])

                if terminated or truncated:
                    break
                s = ns

            recent.append(steps)
            if len(recent) > 50:
                recent.pop(0)
            if steps > best_score:
                best_score = steps

            if not quiet and ((i + 1) % max(1, episodes // 8) == 0 or i == 0 or (i + 1) == episodes):
                avg50 = sum(recent) / len(recent)
                print(
                    f"  Ep {ep_idx + 1:5d} | last={steps:3d} | avg50={avg50:5.1f} | best={best_score:3d} | eps={epsilon:.2f} | states={len(q_table)}"
                )
    finally:
        env.close()

    elapsed = time.perf_counter() - t0
    brain["episodes"] = start_ep + episodes
    brain["bestScore"] = best_score
    brain["lastAvg50"] = round(sum(recent) / max(1, len(recent)), 1)
    brain["q"] = q_table
    save_brain(brain_path, brain)

    eval_avg = evaluate_brain(q_table, runs=15, watch=False)
    if not quiet:
        print(f"Saved learned brain to {brain_path} ({len(q_table)} states, {elapsed:.2f}s)")
        print(f"Greedy evaluation (15 runs, zero random moves): {eval_avg:.1f} / 500 steps")
        if watch:
            print("Launching watch run...")
            evaluate_brain(q_table, runs=2, watch=True)

    return {
        "backend": backend,
        "episodes": brain["episodes"],
        "bestScore": best_score,
        "lastAvg50": brain["lastAvg50"],
        "evalAvg": round(eval_avg, 1),
        "states": len(q_table),
        "brainPath": brain_path,
    }


def main():
    parser = argparse.ArgumentParser(description="Ada Standalone RL Trainer (CartPole-v1)")
    parser.add_argument("--episodes", type=int, default=800, help="Training episodes to run")
    parser.add_argument("--brain", type=str, default=DEFAULT_BRAIN_PATH, help="Path to save/load learned Q-table JSON")
    parser.add_argument("--reset", action="store_true", help="Reset saved brain and train from scratch")
    parser.add_argument("--watch", action="store_true", help="Watch the trained agent balance the pole")
    parser.add_argument("--test", action="store_true", help="Evaluate saved brain without training")
    args = parser.parse_args()
    train(
        episodes=max(1, args.episodes),
        brain_path=args.brain,
        reset=args.reset,
        watch=args.watch,
        test_only=args.test,
    )


if __name__ == "__main__":
    main()
