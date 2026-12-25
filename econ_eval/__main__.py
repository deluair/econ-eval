"""CLI: python -m econ_eval {eval,report,probe}"""
from __future__ import annotations

import argparse
import sys

from econ_eval import config
from econ_eval.models import Task


def _load_tasks() -> list[Task]:
    return [Task.from_yaml(p) for p in sorted(config.TASKS_DIR.glob("*.yaml"))]


def _parse_shard(spec: str) -> tuple[int, int]:
    parts = spec.split("/")
    if len(parts) != 2:
        raise ValueError(f"invalid --shard {spec!r}: expected i/k")
    i, k = int(parts[0]), int(parts[1])
    if k < 1 or not (0 <= i < k):
        raise ValueError(f"invalid --shard {spec!r}: require k >= 1 and 0 <= i < k")
    return i, k


def _split_csv(val: str | None) -> list[str] | None:
    if not val:
        return None
    items = [part.strip() for part in val.split(",") if part.strip()]
    return items or None


def cmd_eval(args):
    from econ_eval.runner import run

    if args.n < 1:
        raise ValueError(f"-n/--samples must be >= 1, got {args.n}")
    tasks = _load_tasks()
    if not tasks:
        print("no tasks in tasks/ - add some first", file=sys.stderr)
        return 1
    only_list = _split_csv(args.models)
    only = set(only_list) if only_list else None
    models = config.build_models(only)
    judge = config.build_judge() if any(t.grader["type"] == "judge" for t in tasks) else None
    suffix = f"-{'-'.join(sorted(only))}" if only else ""
    if args.shard:
        i, k = _parse_shard(args.shard)
        tasks = [t for j, t in enumerate(tasks) if j % k == i]
        suffix += f"-shard{i}of{k}"
    ts = config.RESULTS_DIR / f"transcripts-{args.date}{suffix}.jsonl"
    run(tasks, models, judge, n=args.n, transcripts_path=ts, db_path=config.DB_PATH,
        dry_run=args.dry_run, only_task=args.task)
    return 0


def cmd_report(args):
    from econ_eval.report import build_report

    tracks = _split_csv(args.tracks)
    only_models = _split_csv(args.models)
    suffix = f"-{'-'.join(tracks)}" if tracks else ""
    md = config.RESULTS_DIR / f"report-{args.date}{suffix}.md"
    png = config.RESULTS_DIR / f"plot-{args.date}{suffix}.png"
    build_report(config.DB_PATH, md, png, tracks, only_models)
    print(f"wrote {md} and {png}")
    return 0


def cmd_probe(args):
    """Confirm both contestants and the judge are reachable with a trivial prompt."""
    models = config.build_models()
    judge = config.build_judge()
    for name, a in {**models, "judge": judge}.items():
        try:
            c = a.run("Reply with the single word: ok")
            print(f"{name} ({a.model}): OK -> {c.text.strip()[:40]!r}")
        except Exception as e:  # noqa: BLE001 - surface endpoint rejection per adapter
            print(f"{name} ({a.model}): FAIL -> {type(e).__name__}: {e}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="econ_eval")
    p.add_argument("--date", default="run")
    sub = p.add_subparsers(dest="cmd", required=True)

    pe = sub.add_parser("eval")
    pe.add_argument("-n", type=int, default=config.DEFAULT_SAMPLES)
    pe.add_argument("--task", default=None)
    pe.add_argument("--models", default=None,
                    help="comma-separated adapter names (e.g. grok,luna); default all")
    pe.add_argument("--dry-run", action="store_true")
    pe.add_argument("--shard", default=None,
                    help="i/k: run only tasks with index %% k == i, for k parallel workers "
                         "(the sqlite cache is shared; transcripts get a shard suffix)")
    pe.set_defaults(func=cmd_eval)

    pr = sub.add_parser("report")
    pr.add_argument("--tracks", default=None,
                    help="comma-separated tracks (e.g. quantitative,coding); default all")
    pr.add_argument("--models", default=None,
                    help="comma-separated model ids as stored in the DB (e.g. "
                         "claude-fable-5-1,gpt-6-astra); default all")
    pr.set_defaults(func=cmd_report)

    pp = sub.add_parser("probe")
    pp.set_defaults(func=cmd_probe)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
