"""Evaluate a trust using an existing versioned SQLite database."""
import argparse
import json
import sqlite3
from pathlib import Path
from contextlib import closing
from .published import evaluate_published

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--trust", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--scoring-as-of", required=True)
    parser.add_argument("--threshold", type=float, default=95)
    parser.add_argument("--alert-probability", type=float, default=.5)
    parser.add_argument("--minimum", type=int, default=30)
    parser.add_argument("--window", type=int, default=90)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Database does not exist")
    if args.db.resolve() == args.output.resolve():
        parser.error("Output must not replace the database")
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        if not db.execute("SELECT 1 FROM observation WHERE trust_code=? LIMIT 1", (args.trust,)).fetchone():
            parser.error("Trust not found in database")
        result = evaluate_published(db, args.trust, args.start, args.end,
                                    args.scoring_as_of, threshold=args.threshold,
                                    alert_probability=args.alert_probability,
                                    minimum=args.minimum, window=args.window)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    print(f"{result['actual_n']}/{result['target_n']} published outcomes; "
          f"{result['common_point_n']} common point predictions; "
          f"{result['common_calibrated_n']} common calibrated predictions")

if __name__ == "__main__":
    main()
