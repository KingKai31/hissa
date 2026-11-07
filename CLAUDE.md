# Rules for every Claude Code session

1. One session = one task from docs/PLAN.md. Read docs/STATE.md and docs/DECISIONS.md first. Do only your task.
2. Never delete, move or overwrite files outside your task's folder. Never delete anything on the owner's machine. Never force-push. Never rewrite git history.
3. Credit-efficient: plan briefly, write code directly, run only the tests for your task, no repeated reads, no long explanations, terse final report. Do not reduce quality, correctness or test coverage to save credits.
4. No UI/frontend work until the owner provides references.
5. No unplanned features, no experiments, no refactors of other sessions' code unless your task requires it, and then minimal.
6. If interrupted or out of credits: update docs/STATE.md (last completed step, next step) and stop. On resume: continue from "Next step" only.
7. Never commit secrets or files in data/raw/. Synthetic or redacted data only in tests.
8. LLM proposes, rules engine decides. LLM output is typed JSON validated by code. No Aadhaar/OTP handling.
9. End each session by: running your tests, appending to docs/STATE.md, committing to a branch named after the session (e.g. s2-rules), and opening a PR. Do not merge.

10. Commits and PRs contain no AI attribution: no Co-Authored-By, no 'Generated with', no tool names. Use the repo's configured git user. Conventional messages (feat:, fix:, test:, chore:, docs:).
