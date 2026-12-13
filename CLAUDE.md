# CLAUDE.md

## Delegation
- Delegate every repo search and test run to the Haiku 5.5 subagents in `.claude/agents/` (`search` to map the repo, `grep` to find call sites, `audit` to check the diff and run tests) to keep the main context small.
