"""Validate a CSV batch against a spec and a reference batch.

    python -m dqm infer reference.csv -o spec.json
    python -m dqm check new.csv --spec spec.json --reference reference.csv -o report.md

Exit code 1 when any error-level issue or significant drift is found, so the
command can gate a pipeline step.
"""

from __future__ import annotations

import argparse
import json
import sys

import pandas as pd

from .checks import infer_spec, validate
from .drift import drift_report
from .report import to_json, to_markdown


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="dqm")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("infer")
    i.add_argument("reference")
    i.add_argument("-o", "--output", required=True)
    c = sub.add_parser("check")
    c.add_argument("batch")
    c.add_argument("--spec", required=True)
    c.add_argument("--reference")
    c.add_argument("-o", "--output")
    c.add_argument("--json")
    args = ap.parse_args(argv)

    if args.cmd == "infer":
        spec = infer_spec(pd.read_csv(args.reference))
        with open(args.output, "w") as f:
            json.dump(spec, f, indent=2)
        print(f"wrote draft spec for {len(spec['columns'])} columns to {args.output}; review it before use")
        return 0

    batch = pd.read_csv(args.batch)
    with open(args.spec) as f:
        spec = json.load(f)
    issues = validate(batch, spec)
    drift = drift_report(pd.read_csv(args.reference), batch) if args.reference else None
    md = to_markdown(args.batch, len(batch), issues, drift)
    if args.output:
        with open(args.output, "w") as f:
            f.write(md + "\n")
    else:
        print(md)
    if args.json:
        with open(args.json, "w") as f:
            f.write(to_json(issues, drift))
    failed = any(x.severity == "error" for x in issues) or (drift is not None and (drift["level"] == "significant").any())
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
