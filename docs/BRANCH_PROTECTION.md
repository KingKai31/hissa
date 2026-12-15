# Branch protection

Required on `main` (GitHub: Settings, Branches, Branch protection rule):

- Require a pull request before merging; at least one approving review; dismiss stale approvals on new commits.
- Require status checks to pass, branch up to date: `secret-scan`, `dependency-audit`, `lint`,
  `schema-name-gates`, `banned-words`, `tests`, `image-build` (workflow `.github/workflows/ci.yml`).
- Require linear history; block force pushes; block deletion of the branch.
- Include administrators.

Status: not applied. `docs/STATE.md` records that GitHub does not allow branch protection on this private repository
under the current plan (setup_log: `branch_protection=SKIP`). Until the repository is public or the plan changes, the
rule is enforced by convention (CLAUDE.md: never push to main, never force-push, PR for every change) and
must be applied by the owner as soon as the plan allows.
