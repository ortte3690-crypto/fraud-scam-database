#!/usr/bin/env python3
"""The Official Desk-Vault: command-line access to the trading-desk test database.

Usage:
  python3 vault.py init                         create vault.db from schema.sql and seed programs
  python3 vault.py import-docs FILE.csv         load a document inventory (see README for columns)
  python3 vault.py add-run CODE PROGRAM TYPE [--timeframe 4h] [--verdict pass] [--notes ...]
  python3 vault.py add-metric RUN_CODE METRIC VALUE
  python3 vault.py add-rule CODE CATEGORY "statement" [--origin old_proven] [--status proven]
                    [--program EDGE] [--supersedes R-OLD-001] [--rationale ...]
  python3 vault.py add-lesson PROGRAM "failure" [--root-cause ...] [--severity high]
  python3 vault.py docs [--program EDGE] [--kind log]
  python3 vault.py show provenance|scoreboard|lessons|programs
  python3 vault.py sql "SELECT ..."

The database file defaults to vault.db next to this script; override with DESK_VAULT_DB.
"""
import argparse
import csv
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DESK_VAULT_DB", os.path.join(HERE, "vault.db"))


def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def program_id(con, code):
    if not code:
        return None
    row = con.execute("SELECT id FROM programs WHERE code = ?", (code,)).fetchone()
    if row is None:
        sys.exit(f"unknown program code: {code}")
    return row["id"]


def print_rows(rows):
    rows = list(rows)
    if not rows:
        print("(no rows)")
        return
    cols = rows[0].keys()
    widths = {c: min(60, max(len(c), *(len(str(r[c] if r[c] is not None else "")) for r in rows))) for c in cols}
    print("  ".join(c.ljust(widths[c]) for c in cols))
    print("  ".join("-" * widths[c] for c in cols))
    for r in rows:
        print("  ".join(str(r[c] if r[c] is not None else "")[: widths[c]].ljust(widths[c]) for c in cols))


def cmd_init(_args):
    con = connect()
    with open(os.path.join(HERE, "schema.sql")) as f:
        con.executescript(f.read())
    with open(os.path.join(HERE, "seed", "programs.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:  # first pass: programs without lineage
        con.execute(
            "INSERT OR IGNORE INTO programs (code, name, status, started_on, ended_on, summary) "
            "VALUES (?,?,?,?,?,?)",
            (r["code"], r["name"], r["status"], r["started_on"] or None, r["ended_on"] or None, r["summary"]),
        )
    for r in rows:  # second pass: lineage
        if r["predecessor"]:
            con.execute(
                "UPDATE programs SET predecessor = (SELECT id FROM programs WHERE code = ?) WHERE code = ?",
                (r["predecessor"], r["code"]),
            )
    con.commit()
    print(f"initialised {DB_PATH} with {len(rows)} programs")


def cmd_import_docs(args):
    con = connect()
    n = 0
    with open(args.file, newline="") as f:
        for r in csv.DictReader(f):
            con.execute(
                """INSERT INTO documents (program_id, source, external_id, title, kind, mime_type, folder,
                                          url, created_at, modified_at, size_bytes)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(source, external_id) DO UPDATE SET
                     program_id=excluded.program_id, title=excluded.title, kind=excluded.kind,
                     mime_type=excluded.mime_type, folder=excluded.folder, url=excluded.url,
                     modified_at=excluded.modified_at, size_bytes=excluded.size_bytes""",
                (
                    program_id(con, r.get("program")),
                    r["source"], r["external_id"], r["title"], r.get("kind") or "other",
                    r.get("mime_type") or None, r.get("folder") or None, r.get("url") or None,
                    r.get("created_at") or None, r.get("modified_at") or None,
                    int(r["size_bytes"]) if r.get("size_bytes") else None,
                ),
            )
            n += 1
    con.commit()
    print(f"imported {n} documents")


def cmd_add_run(args):
    con = connect()
    con.execute(
        "INSERT INTO test_runs (program_id, run_code, run_type, timeframe, universe, period_start, period_end, "
        "verdict, notes) VALUES (?,?,?,?,?,?,?,?,?)",
        (program_id(con, args.program), args.code, args.type, args.timeframe, args.universe,
         args.start, args.end, args.verdict, args.notes),
    )
    con.commit()
    print(f"added run {args.code}")


def cmd_add_metric(args):
    con = connect()
    run = con.execute("SELECT id FROM test_runs WHERE run_code = ?", (args.run,)).fetchone()
    if run is None:
        sys.exit(f"unknown run: {args.run}")
    con.execute(
        "INSERT INTO run_metrics (test_run_id, metric, value) VALUES (?,?,?) "
        "ON CONFLICT(test_run_id, metric) DO UPDATE SET value = excluded.value",
        (run["id"], args.metric, args.value),
    )
    con.commit()
    print(f"{args.run}: {args.metric} = {args.value}")


def cmd_add_rule(args):
    con = connect()
    sup = None
    if args.supersedes:
        row = con.execute("SELECT id FROM rules WHERE code = ?", (args.supersedes,)).fetchone()
        if row is None:
            sys.exit(f"unknown rule: {args.supersedes}")
        sup = row["id"]
    con.execute(
        "INSERT INTO rules (code, category, statement, origin, status, origin_program, supersedes, rationale) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (args.code, args.category, args.statement, args.origin, args.status,
         program_id(con, args.program), sup, args.rationale),
    )
    con.commit()
    print(f"added rule {args.code}")


def cmd_add_lesson(args):
    con = connect()
    con.execute(
        "INSERT INTO lessons (program_id, severity, failure, root_cause) VALUES (?,?,?,?)",
        (program_id(con, args.program), args.severity, args.failure, args.root_cause),
    )
    con.commit()
    print("added lesson")


def cmd_docs(args):
    con = connect()
    q = ("SELECT p.code AS program, d.kind, d.title, d.folder, d.modified_at FROM documents d "
         "LEFT JOIN programs p ON p.id = d.program_id WHERE 1=1")
    params = []
    if args.program:
        q += " AND p.code = ?"
        params.append(args.program)
    if args.kind:
        q += " AND d.kind = ?"
        params.append(args.kind)
    q += " ORDER BY p.code, d.kind, d.title"
    print_rows(con.execute(q, params))


VIEWS = {
    "provenance": "SELECT * FROM v_rule_provenance",
    "scoreboard": "SELECT * FROM v_run_scoreboard",
    "lessons": "SELECT * FROM v_open_lessons",
    "programs": ("SELECT p.code, p.name, p.status, p.started_on, p.ended_on, pred.code AS grew_from, "
                 "(SELECT COUNT(*) FROM documents d WHERE d.program_id = p.id) AS docs "
                 "FROM programs p LEFT JOIN programs pred ON pred.id = p.predecessor ORDER BY p.started_on"),
}


def cmd_show(args):
    print_rows(connect().execute(VIEWS[args.view]))


def cmd_sql(args):
    con = connect()
    cur = con.execute(args.query)
    if cur.description:
        print_rows(cur)
    con.commit()


def main():
    ap = argparse.ArgumentParser(description="The Official Desk-Vault")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init").set_defaults(func=cmd_init)

    p = sub.add_parser("import-docs"); p.add_argument("file"); p.set_defaults(func=cmd_import_docs)

    p = sub.add_parser("add-run")
    p.add_argument("code"); p.add_argument("program")
    p.add_argument("type", choices=["backtest", "walk_forward", "paper", "live", "monte_carlo", "other"])
    p.add_argument("--timeframe"); p.add_argument("--universe")
    p.add_argument("--start"); p.add_argument("--end")
    p.add_argument("--verdict", choices=["pass", "fail", "inconclusive", "killed", "running"])
    p.add_argument("--notes"); p.set_defaults(func=cmd_add_run)

    p = sub.add_parser("add-metric")
    p.add_argument("run"); p.add_argument("metric"); p.add_argument("value", type=float)
    p.set_defaults(func=cmd_add_metric)

    p = sub.add_parser("add-rule")
    p.add_argument("code")
    p.add_argument("category", choices=["entry", "exit", "risk", "sizing", "filter", "universe",
                                        "regime", "execution", "process", "other"])
    p.add_argument("statement")
    p.add_argument("--origin", default="new",
                   choices=["old_proven", "old_adjusted", "new_research", "new_from_failure", "new"])
    p.add_argument("--status", default="candidate",
                   choices=["candidate", "testing", "proven", "adjusted", "killed"])
    p.add_argument("--program"); p.add_argument("--supersedes"); p.add_argument("--rationale")
    p.set_defaults(func=cmd_add_rule)

    p = sub.add_parser("add-lesson")
    p.add_argument("program"); p.add_argument("failure")
    p.add_argument("--root-cause", dest="root_cause")
    p.add_argument("--severity", default="medium", choices=["low", "medium", "high", "critical"])
    p.set_defaults(func=cmd_add_lesson)

    p = sub.add_parser("docs"); p.add_argument("--program"); p.add_argument("--kind")
    p.set_defaults(func=cmd_docs)

    p = sub.add_parser("show"); p.add_argument("view", choices=sorted(VIEWS)); p.set_defaults(func=cmd_show)

    p = sub.add_parser("sql"); p.add_argument("query"); p.set_defaults(func=cmd_sql)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
