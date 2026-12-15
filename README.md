# fraud-scam-database

Open-source database tracking online phishing and financial scams for research, education, and awareness.

**Status: early stage.** This repository is just getting started. It does not yet contain scam records, a dataset, or a working application.

## What is in this repo

- `supabase/migrations/20261211000000_create_list_rerank_log.sql` is the only database file. It defines one table, `public.list_rerank_log`, with these columns:
  - `id` (auto-numbered primary key)
  - `checked_at` (timestamp, defaults to now)
  - `list_name` (text, must be `raw` or `slab`)
  - `changed` (true/false)
  - `source` (optional text)
  - `note` (optional text)

  It also adds an index on `list_name` and `checked_at`, and turns on row-level security for the table.
- `.claude/` and `CLAUDE.md` are working notes and helper settings for the AI coding assistant used on this repo.
- `LICENSE` is the license for this repository.

## Known gaps

- The one table above is a log of list checks. It does not store phishing or scam data, so it does not yet match the goal described at the top of this README.
- There is no scam data, schema for scam records, or documentation beyond this file yet.
