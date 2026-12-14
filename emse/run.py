"""CLI entry point.

Usage (run from the project root):

    python -m emse.run --config configs/pilot_mock.json
    python -m emse.run --config configs/pilot_api.json
    python -m emse.run --config configs/pilot_api.json --episodes 20 --eval-size 10 --eval-every 10
"""

import argparse
import json

from .loop import Runner


def main():
    ap = argparse.ArgumentParser(description="Run an EMSE experiment.")
    ap.add_argument("--config", required=True)
    ap.add_argument("--episodes", type=int, default=None)
    ap.add_argument("--eval-size", type=int, default=None)
    ap.add_argument("--eval-every", type=int, default=None)
    ap.add_argument("--run-name", default=None)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--eval-seed", type=str, default=None,
                    help="seed key used to generate the held-out evaluation set")
    ap.add_argument("--provider", default=None,
                    help="override llm.provider (e.g. mock)")
    ap.add_argument("--no-memory", action="store_true",
                    help="baseline mode: disable memory and distillation")
    args = ap.parse_args()

    with open(args.config, encoding="utf-8") as f:
        cfg = json.load(f)
    if args.episodes is not None:
        cfg["episodes"] = args.episodes
    if args.eval_size is not None:
        cfg["eval_size"] = args.eval_size
    if args.eval_every is not None:
        cfg["eval_every"] = args.eval_every
    if args.run_name:
        cfg["run_name"] = args.run_name
    if args.seed is not None:
        cfg["seed"] = args.seed
    if args.eval_seed is not None:
        cfg["eval_seed"] = args.eval_seed
    if args.provider:
        cfg.setdefault("llm", {})["provider"] = args.provider
    if args.no_memory:
        cfg.setdefault("memory", {})["enabled"] = False
        if not args.run_name:
            cfg["run_name"] = cfg["run_name"] + "_nomem"

    Runner(cfg).run()


if __name__ == "__main__":
    main()
