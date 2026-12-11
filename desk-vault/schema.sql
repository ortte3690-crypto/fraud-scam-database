-- The Official Desk-Vault
-- One SQLite database for every trading-desk test: past programs (Vanguard Pilot,
-- Jarvis, Jarvis 2, Edge Desk) and the new desk built from what they proved.
--
-- Core idea: every rule carries its provenance (which program/test proved or killed it),
-- every test run records the exact rule set and parameters it ran with, and every
-- failure is written down as a lesson that the next desk must answer.

PRAGMA foreign_keys = ON;

-- A desk / bot / test programme (Vanguard Pilot, Jarvis, Edge Desk, the new desk ...)
CREATE TABLE IF NOT EXISTS programs (
    id            INTEGER PRIMARY KEY,
    code          TEXT NOT NULL UNIQUE,          -- short key, e.g. EDGE, JARVIS2, NEWDESK
    name          TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'archived'
                  CHECK (status IN ('planned','active','paused','archived','killed')),
    started_on    TEXT,                          -- ISO date
    ended_on      TEXT,
    predecessor   INTEGER REFERENCES programs(id),  -- lineage: which desk this grew out of
    summary       TEXT
);

-- Source documents and data files, wherever they live (Drive, Dropbox, this repo)
CREATE TABLE IF NOT EXISTS documents (
    id            INTEGER PRIMARY KEY,
    program_id    INTEGER REFERENCES programs(id),
    source        TEXT NOT NULL CHECK (source IN ('gdrive','dropbox','repo','other')),
    external_id   TEXT,                          -- Drive file id / Dropbox id / repo path
    title         TEXT NOT NULL,
    kind          TEXT NOT NULL DEFAULT 'other'
                  CHECK (kind IN ('log','backtest','ledger','results','rules','code','prompt',
                                  'research','market_data','playbook','universe','index',
                                  'folder','other')),
    mime_type     TEXT,
    folder        TEXT,                          -- human-readable folder path
    url           TEXT,
    created_at    TEXT,
    modified_at   TEXT,
    size_bytes    INTEGER,
    notes         TEXT,
    UNIQUE (source, external_id)
);

-- A named, versioned bundle of rules (old desk rules, new desk rules ...)
CREATE TABLE IF NOT EXISTS rule_sets (
    id            INTEGER PRIMARY KEY,
    program_id    INTEGER REFERENCES programs(id),
    name          TEXT NOT NULL,
    version       TEXT NOT NULL DEFAULT 'v1',
    created_on    TEXT,
    notes         TEXT,
    UNIQUE (program_id, name, version)
);

-- Individual rules with provenance: where it came from and what evidence backs it
CREATE TABLE IF NOT EXISTS rules (
    id               INTEGER PRIMARY KEY,
    code             TEXT NOT NULL UNIQUE,       -- e.g. R-ENTRY-001
    category         TEXT NOT NULL
                     CHECK (category IN ('entry','exit','risk','sizing','filter','universe',
                                         'regime','execution','process','other')),
    statement        TEXT NOT NULL,              -- the rule in plain words
    origin           TEXT NOT NULL DEFAULT 'new'
                     CHECK (origin IN ('old_proven','old_adjusted','new_research','new_from_failure','new')),
    status           TEXT NOT NULL DEFAULT 'candidate'
                     CHECK (status IN ('candidate','testing','proven','adjusted','killed')),
    origin_program   INTEGER REFERENCES programs(id),
    supersedes       INTEGER REFERENCES rules(id),   -- the older rule this one replaces/adjusts
    evidence_doc     INTEGER REFERENCES documents(id),
    rationale        TEXT,                       -- why it exists / research behind it
    killed_reason    TEXT
);

CREATE TABLE IF NOT EXISTS rule_set_members (
    rule_set_id   INTEGER NOT NULL REFERENCES rule_sets(id) ON DELETE CASCADE,
    rule_id       INTEGER NOT NULL REFERENCES rules(id),
    PRIMARY KEY (rule_set_id, rule_id)
);

-- Parameters a rule set runs with; old vs adjusted values are kept side by side
CREATE TABLE IF NOT EXISTS parameters (
    id            INTEGER PRIMARY KEY,
    rule_set_id   INTEGER NOT NULL REFERENCES rule_sets(id) ON DELETE CASCADE,
    name          TEXT NOT NULL,                 -- e.g. atr_stop_mult
    value         TEXT NOT NULL,
    previous_value TEXT,                         -- value in the prior desk, if adjusted
    reason        TEXT,                          -- research / failure that drove the change
    UNIQUE (rule_set_id, name)
);

-- One test: a backtest, walk-forward, or paper-trading run
CREATE TABLE IF NOT EXISTS test_runs (
    id            INTEGER PRIMARY KEY,
    program_id    INTEGER NOT NULL REFERENCES programs(id),
    run_code      TEXT NOT NULL UNIQUE,          -- e.g. BT-20261202-002, T20261021-1703
    run_type      TEXT NOT NULL
                  CHECK (run_type IN ('backtest','walk_forward','paper','live','monte_carlo','other')),
    rule_set_id   INTEGER REFERENCES rule_sets(id),
    market        TEXT,                          -- e.g. Binance spot
    universe      TEXT,                          -- e.g. Universe 40
    timeframe     TEXT,                          -- e.g. 4h, 1d
    period_start  TEXT,
    period_end    TEXT,
    fees_bps      REAL,
    slippage_bps  REAL,
    starting_equity REAL,
    verdict       TEXT CHECK (verdict IN ('pass','fail','inconclusive','killed','running')),
    document_id   INTEGER REFERENCES documents(id),
    notes         TEXT
);

-- Headline metrics per run (one row per metric keeps it flexible)
CREATE TABLE IF NOT EXISTS run_metrics (
    test_run_id   INTEGER NOT NULL REFERENCES test_runs(id) ON DELETE CASCADE,
    metric        TEXT NOT NULL,                 -- trades, win_rate, cagr, max_dd, sharpe, pf, expectancy_r ...
    value         REAL NOT NULL,
    PRIMARY KEY (test_run_id, metric)
);

-- Individual trades (paper ledger, backtest trade list)
CREATE TABLE IF NOT EXISTS trades (
    id            INTEGER PRIMARY KEY,
    test_run_id   INTEGER NOT NULL REFERENCES test_runs(id) ON DELETE CASCADE,
    symbol        TEXT NOT NULL,
    side          TEXT NOT NULL CHECK (side IN ('long','short')),
    entry_time    TEXT NOT NULL,
    entry_price   REAL NOT NULL,
    exit_time     TEXT,
    exit_price    REAL,
    quantity      REAL,
    fees          REAL DEFAULT 0,
    pnl           REAL,
    r_multiple    REAL,
    exit_reason   TEXT,
    rule_id       INTEGER REFERENCES rules(id),  -- rule that triggered the entry
    notes         TEXT
);

-- Daily / session journal entries (Edge Desk logs etc.)
CREATE TABLE IF NOT EXISTS journal (
    id            INTEGER PRIMARY KEY,
    program_id    INTEGER REFERENCES programs(id),
    entry_date    TEXT NOT NULL,
    body          TEXT NOT NULL,
    document_id   INTEGER REFERENCES documents(id)
);

-- Lessons and failures: what went wrong, and how the next desk answers it
CREATE TABLE IF NOT EXISTS lessons (
    id            INTEGER PRIMARY KEY,
    program_id    INTEGER REFERENCES programs(id),
    test_run_id   INTEGER REFERENCES test_runs(id),
    severity      TEXT NOT NULL DEFAULT 'medium' CHECK (severity IN ('low','medium','high','critical')),
    failure       TEXT NOT NULL,                 -- what happened
    root_cause    TEXT,
    fix_rule_id   INTEGER REFERENCES rules(id),  -- rule introduced/adjusted because of it
    status        TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','addressed','wont_fix')),
    document_id   INTEGER REFERENCES documents(id)
);

-- Handy views ---------------------------------------------------------------

CREATE VIEW IF NOT EXISTS v_rule_provenance AS
SELECT r.code, r.category, r.status, r.origin, p.code AS from_program,
       old.code AS supersedes, r.statement, r.rationale
FROM rules r
LEFT JOIN programs p ON p.id = r.origin_program
LEFT JOIN rules old ON old.id = r.supersedes;

CREATE VIEW IF NOT EXISTS v_run_scoreboard AS
SELECT p.code AS program, t.run_code, t.run_type, t.timeframe, t.verdict,
       MAX(CASE WHEN m.metric='trades'   THEN m.value END) AS trades,
       MAX(CASE WHEN m.metric='win_rate' THEN m.value END) AS win_rate,
       MAX(CASE WHEN m.metric='cagr'     THEN m.value END) AS cagr,
       MAX(CASE WHEN m.metric='max_dd'   THEN m.value END) AS max_dd,
       MAX(CASE WHEN m.metric='pf'       THEN m.value END) AS profit_factor
FROM test_runs t
JOIN programs p ON p.id = t.program_id
LEFT JOIN run_metrics m ON m.test_run_id = t.id
GROUP BY t.id;

CREATE VIEW IF NOT EXISTS v_open_lessons AS
SELECT p.code AS program, l.severity, l.failure, l.root_cause
FROM lessons l LEFT JOIN programs p ON p.id = l.program_id
WHERE l.status = 'open';
