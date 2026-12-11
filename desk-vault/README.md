# The Official Desk-Vault

A single SQLite database for every trading-desk test: past programs and the new
desk built from what they proved.

| Program | What it was |
|---|---|
| `VPILOT` Vanguard Pilot | First pilot test (180 runs) |
| `JARVIS` Jarvis | Test 1 & 2 plus weekly paper-trading ledgers |
| `JARVIS2` Jarvis 2 - Aggressive Lab | Walk-forward plus aggressive batch with real costs, and a Dual-Trend paper log |
| `EDGE` Edge Desk | Paper-account desk: Universe 40, nightly backtests, daily logs, killed list, playbook |
| `NEWDESK` New Desk | Proven old rules plus adjusted parameters from research and past failures |

## What it tracks

- **programs**: each desk, with its lineage (which desk it grew out of)
- **documents**: every source file (Drive, Dropbox, repo) with id, kind and link
- **rules / rule_sets / parameters**: every rule records where it came from (`old_proven`,
  `old_adjusted`, `new_research`, `new_from_failure`) and its status (`proven`, `killed` ...).
  Adjusted parameters keep the `previous_value` and the reason for the change.
- **test_runs / run_metrics / trades**: backtests, walk-forwards and paper runs, with their
  results and trade lists
- **journal**: daily desk logs
- **lessons**: failures, their root causes, and the rule that fixes each one

Views: `v_rule_provenance`, `v_run_scoreboard`, `v_open_lessons`.

## Use

```sh
cd desk-vault
python3 vault.py init                              # creates vault.db
python3 vault.py import-docs private/inventory.csv # load the document inventory
python3 vault.py show programs
python3 vault.py docs --program EDGE --kind backtest
python3 vault.py add-rule R-RISK-001 risk "Max 1% equity at risk per trade" --origin old_proven --status proven --program JARVIS2
python3 vault.py add-run BT-20261202-002 EDGE backtest --timeframe 4h --verdict fail
python3 vault.py add-metric BT-20261202-002 max_dd 0.31
python3 vault.py add-lesson EDGE "Edge vanished after fees" --root-cause "Backtest ran with zero slippage" --severity high
python3 vault.py show provenance
```

Inventory CSV columns: `program,source,external_id,title,kind,mime_type,folder,url,created_at,modified_at,size_bytes`.

## Privacy

This repository is public. `vault.db` and `private/` are git-ignored, so the inventory
and the contents of your trading files stay on the machine that built them. Only the
schema, the tooling and the program list are committed.
