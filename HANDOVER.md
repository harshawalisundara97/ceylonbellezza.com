# Handover

Starting on a new computer or Claude account. Nothing from earlier conversations is needed.
This repository is public: never put secrets, live addresses of the database, or personal data in it.

1. Have the latest `main` from https://github.com/harshawalisundara97/ceylonbellezza.com, the only branch.
2. Set up the computer (below).
3. Open the folder in Claude Code and run `/continue`. It reads [CLAUDE.md](CLAUDE.md), [AUDIT_LOG.md](AUDIT_LOG.md), [PROGRESS.md](PROGRESS.md) and [TASK.md](TASK.md), checks the code and goes on.

Before leaving an account: let Claude write the state into PROGRESS.md, then commit and push. What isn't pushed stays on that computer.

## Setting up

Installing, settings and demo data: [README.md](README.md#running-locally). Names only: `DATABASE_URL`, `TEST_DATABASE_URL` and `JWT_SECRET_KEY` are needed to
work and test; the rest are optional. `.env` files are not in the repository, so a new computer needs its own.

```bash
git pull --ff-only origin main && git status
createdb ceylon_bellezza_test   # once
cd backend && TEST_DATABASE_URL=postgresql://localhost/ceylon_bellezza_test DATABASE_URL=postgresql://localhost/ceylon_bellezza .venv/bin/pytest -q
cd frontend && npm run lint && npm run build && npm test
```

- The tests delete every table in the test database. To run parts at the same time, give each its own, with `test` as a separate word in its name.
- Build the site **without** `NEXT_PUBLIC_API_URL` before `npm test`, or the home page test fails.
