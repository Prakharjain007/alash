"""Automatic hyper-parameter search (trial and error) for face fine-tuning, sized for a single small GPU.

Method: random search + successive halving
  round 1: many short trials with random settings
  round 2: the best third get a longer run
  round 3: the best two get an even longer run
  final  : full training with the winning settings (+ before/after report)
Each trial is scored on the VALIDATION events only (0.45 x TAR@1e-3 + 0.35 x TAR@1e-4 + 0.2 x accuracy);
the TEST events are never looked at until the final report, so the result stays honest.

Usage (same data arguments as train.py):
  python tune.py --data "<out>/dataset" --aligned --identity-depth 2 --split-mode group \
                 --lmdb ..\\data\\vec2face\\HSFaces\\hsface10k.lmdb --lmdb-classes 1000 --trials 12 --final-epochs 15

--space hybrid (round 3) keeps the settings rounds 1 and 2 proved (AdaFace m=0.5, lr 3e-5, head-lr 3e-3,
freeze 0.7, llrd 0.6) and searches the new hybrid options instead: sub-centres, PK pair loss, photo-mate
negatives, clean-teacher and relational distillation. Extra arguments (e.g. --hard-weight 1.0 --soup 3
--wise 0.5,0.6,0.7,0.8,0.9) are passed to every trial and to the final run.
"""
from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import time
from pathlib import Path

ML = Path(__file__).resolve().parents[1]
SRC = Path(__file__).resolve().parent

SPACE = {
    "lr": [1e-5, 2e-5, 3e-5, 5e-5, 1e-4],
    "head-lr": [5e-4, 1e-3, 3e-3],
    "kd": [0.25, 0.5, 1.0, 2.0],
    "freeze": [0.3, 0.5, 0.7],
    "head": ["adaface", "arcface"],
    "margin-m": [0.3, 0.4, 0.5],
    "aug": [0.5, 1.0, 1.3],
    "llrd": [0.4, 0.6, 0.8, 1.0],
    "balance": [True, False],
}


HYBRID_FIXED = {"lr": 3e-5, "head-lr": 3e-3, "freeze": 0.7, "head": "adaface", "margin-m": 0.5, "llrd": 0.6,
                "balance": False}
HYBRID_SPACE = {
    "kd": [0.5, 1.0],
    "aug": [1.0, 1.3],
    "subcenters": [1, 3],
    "pk": [0, 4],
    "pair-loss": [0.25, 0.5, 1.0],
    "cooccur-frac": [0.0, 0.5],
    "clean-kd": [True, False],
    "rkd": [0.0, 1.0, 3.0],
}


def hybrid_cfg(rng):
    c = {**HYBRID_FIXED, **{k: rng.choice(v) for k, v in HYBRID_SPACE.items()}}
    if c["pk"] == 0:            # the pair loss and photo-mates only work with PK batches
        c["pair-loss"], c["cooccur-frac"] = 0.0, 0.0
    return c


def log(m):
    print(time.strftime("[%H:%M:%S] ") + m, flush=True)


def cfg_args(cfg):
    out = []
    for k, v in cfg.items():
        if isinstance(v, bool):
            out += [f"--{k}"] if v else []
        else:
            out += [f"--{k}", str(v)]
    return out


def run_trial(name, cfg, data_args, epochs, steps, root):
    out = root / name
    cmd = [sys.executable, str(SRC / "train.py"), *data_args, *cfg_args(cfg), "--trial", "--auto",
           "--epochs", str(epochs), "--steps-per-epoch", str(steps), "--unfreeze-epoch", str(max(1, epochs // 2)),
           "--patience", "99", "--compare", "", "--eval-sets", "", "--out", str(out)]
    t0 = time.time()
    with open(root / f"{name}.log", "w", encoding="utf-8") as fh:
        rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, cwd=str(SRC),
                            env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"}).returncode
    res = json.loads((out / "trial.json").read_text()) if (out / "trial.json").exists() else {"best_score": -1}
    res.update({"name": name, "cfg": cfg, "rc": rc, "wall_min": (time.time() - t0) / 60})
    log(f"  {name}: score={res['best_score']:.4f}  ({res['wall_min']:.1f} min)  {cfg}")
    return res


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--trials", type=int, default=12)
    p.add_argument("--steps", type=int, default=150, help="optimizer steps per epoch in round 1")
    p.add_argument("--final-epochs", type=int, default=15)
    p.add_argument("--no-final", action="store_true")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--space", choices=["classic", "hybrid"], default="classic")
    p.add_argument("--out", default=str(ML / "runs" / ("tune-" + time.strftime("%Y%m%d-%H%M%S"))))
    a, data_args = p.parse_known_args()
    root = Path(a.out)
    root.mkdir(parents=True, exist_ok=True)
    rng = random.Random(a.seed)

    # round 1: the current defaults + random configurations
    default = {"lr": 3e-5, "head-lr": 1e-3, "kd": 1.0, "freeze": 0.6, "head": "adaface", "margin-m": 0.4,
               "aug": 1.0, "llrd": 0.6, "balance": False}
    if a.space == "hybrid":
        # anchors: the round 2 winner as it was, and the full hybrid recipe; the rest random
        r2 = {**HYBRID_FIXED, "kd": 1.0, "aug": 1.0, "subcenters": 1, "pk": 0, "pair-loss": 0.0,
              "cooccur-frac": 0.0, "clean-kd": False, "rkd": 0.0}
        full = {**HYBRID_FIXED, "kd": 1.0, "aug": 1.0, "subcenters": 3, "pk": 4, "pair-loss": 0.5,
                "cooccur-frac": 0.5, "clean-kd": True, "rkd": 1.0}
        cfgs = [r2, full] + [hybrid_cfg(rng) for _ in range(max(0, a.trials - 2))]
    else:
        cfgs = [default] + [{k: rng.choice(v) for k, v in SPACE.items()} for _ in range(a.trials - 1)]
    rounds = [(cfgs, 2, a.steps), (None, 3, a.steps * 2), (None, 4, a.steps * 3)]
    results, survivors = [], cfgs
    for r, (_, epochs, steps) in enumerate(rounds, 1):
        log(f"Round {r}: {len(survivors)} trials x {epochs} epochs x {steps} steps")
        rr = [run_trial(f"r{r}_t{i:02d}", c, data_args, epochs, steps, root) for i, c in enumerate(survivors)]
        results += [{**x, "round": r} for x in rr]
        rr.sort(key=lambda x: -x["best_score"])
        keep = max(2, len(rr) // 3) if r == 1 else 1 if r == 2 else 0
        survivors = [x["cfg"] for x in rr[:max(keep, 1)]] if r < len(rounds) else []
        (root / "leaderboard.json").write_text(json.dumps(sorted(results, key=lambda x: (-x["round"], -x["best_score"])),
                                                          indent=1), encoding="utf-8")
        if not survivors:
            break
    best = max((x for x in results if x["round"] == max(y["round"] for y in results)), key=lambda x: x["best_score"])
    lines = ["# Tuning results", "", f"Best settings: `{best['cfg']}` (score {best['best_score']:.4f})", "",
             "| Round | Trial | Score | Settings |", "|---|---|---|---|"]
    lines += [f"| {x['round']} | {x['name']} | {x['best_score']:.4f} | {x['cfg']} |"
              for x in sorted(results, key=lambda x: (x['round'], -x['best_score']))]
    (root / "tuning.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    log(f"Best settings: {best['cfg']}  -> {root / 'tuning.md'}")

    if a.no_final:
        return
    log(f"Final training with best settings for up to {a.final_epochs} epochs (early stopping on)...")
    cmd = [sys.executable, str(SRC / "train.py"), *data_args, *cfg_args(best["cfg"]), "--auto",
           "--epochs", str(a.final_epochs), "--unfreeze-epoch", str(max(2, a.final_epochs // 4)),
           "--patience", "4", "--out", str(root / "final")]
    subprocess.run(cmd, cwd=str(SRC), env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
    log(f"Final report: {root / 'final' / 'report.md'}")


if __name__ == "__main__":
    main()
