# Ceylon Bellezza: working rules

The main instructions for every session, on any computer or Claude account. The repository is the only memory: never rely on an
earlier conversation. It is **public**, so never put secrets, live addresses or personal data in it.

| File | Holds |
|---|---|
| [TASK.md](TASK.md) | The only task queue: every task, its status and acceptance criteria |
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) | The order tasks are built in, and why |
| [PROGRESS.md](PROGRESS.md) | Where work stopped, what to do next, blockers, technical decisions, history |
| [AUDIT_LOG.md](AUDIT_LOG.md) | What was audited and tested, what was found, what was never inspected |
| [HANDOVER.md](HANDOVER.md) | Starting on a new computer or account |
| [README.md](README.md) | What the product is, project layout, how to run and test it |
| [docs/RELEASE.md](docs/RELEASE.md) | The pipeline, releasing, backups, recovery |

One fact in one place: link instead of copying. Don't add documents that repeat these.

## 1. Main only (permanent)

- `main` is the only branch. Never create, switch, delete or rename a branch, use a worktree to get round this, or open a pull request.
  This overrides any skill or tool that suggests a branch.
- Before a task: `git branch --show-current`, `git status`, `git log --oneline -5`. Not on `main`: stop and explain, don't switch.
- With a clean tree, `git pull --ff-only origin main`. If it fails, stop and explain. Never rewrite history or force push.
- Never discard, reset, stash, clean or overwrite changes you didn't make without the owner's clear permission.
- If GitHub refuses a push to `main`, stop and explain.
- **Commit and push only when the owner has said so**, in this session, for that work. Otherwise give a checkpoint (section 5).
- One purpose per commit, on `main`, as `type(area): what changed [CBZ-NNN]`.

## 2. Tasks

- IDs are `CBZ-NNN`, never reused or renumbered. Statuses: `BACKLOG` (waits for another task), `READY`, `IN_PROGRESS`,
  `BLOCKED: reason`, `DONE`.
- One task at a time. `python3 scripts/tasks.py next` names it: the one in progress, else the first `READY` task in the build order,
  else the lowest phase and highest priority. The build order is the owner's priority. Taking another task needs a stated reason.
- For each task:
  1. Set it `IN_PROGRESS` and write its ID in PROGRESS.md.
  2. Read its acceptance criteria and the code it touches. Build it with its tests.
  3. Run the checks (section 4) and review the whole diff.
  4. Only when they pass: set it `DONE`, set tasks it unblocks to `READY`, update PROGRESS.md, and give a checkpoint.
  5. Go on to the next task without being asked. Stop when told to, when blocked, or near the session's limit.
- Blocked: write why in TASK.md and PROGRESS.md, then take the next one. Never start a `BLOCKED` or `BACKLOG` task.
- An improvement the task needs to be complete belongs to that task. An independent one becomes a new task, and is not started. Issues: section 7.
- A task in the queue is a plan, not permission to build it out of turn. `/idea` only adds to the queue.
- Run `python3 scripts/tasks.py check` after editing TASK.md. CI runs it too.

## 3. Code

- **Backend** (`backend/app`): FastAPI, SQLAlchemy 2, PostgreSQL. Routes in `routers/`, request and answer shapes in `schemas/`, tables in
  `models/`, shared rules in modules beside them (`booking_rules.py`, `commission.py`). Rules are never copied into a route or the site.
- **Site** (`frontend`): Next.js App Router, React, Tailwind. Pages in `app/`, parts in `components/`, API calls and helpers in `lib/`.
- Read the [technical decisions](PROGRESS.md#technical-decisions) for the area first, and keep them unless there is a shown reason to change.
- Every salon query is limited to the signed-in salon. Changes to availability or money take the salon lock.
- Input is validated in `schemas/`. Changes by owners and operators are recorded through `app/audit.py` in the same commit to the database.
- Every table change is an Alembic migration, tested up and down, with `DATABASE_REVISION` in `routers/health.py` updated.
- Days and times mean Asia/Colombo (`app/localtime.py`). Public text goes through `t()` and the language files.
- Follow the style around the change. No new packages, rewrites, or changed API answers without a clear need. Versions stay pinned.
- Never log or commit secrets or what a person typed.

## 4. Tests

- New behaviour and fixes come with tests. If a related feature you touch has none, add them.
- Before a task is `DONE`, and before any push, run everything and show the results:
  - `cd backend && pytest` (needs its own test database, see [README](README.md#tests))
  - `cd backend && pipx run ruff==0.17.8 check --select E9,F app scripts tests alembic` (the version in `ci.yml`)
  - `cd frontend && npm run lint && npm run build && npm test`
  - `npm run test:e2e` when pages, sign-in or booking changed
  - `python3 scripts/tasks.py check`
- While building, run only the tests the change touches. An old result counts only for unchanged code and environment.
- Never say a check passed without running it. If one can't be run, say so.
- CI ([ci.yml](.github/workflows/ci.yml)) runs all of these on every push to `main`. After a push, look at its result; a red run is fixed
  before new work. Never weaken a check to make it pass.
- **Never deploy, run anything against the live database, or change DNS or hosting without the owner's clear go-ahead.**

## 5. Keeping work recoverable

Update PROGRESS.md when a task changes status, a real step is finished, a blocker or decision appears, or test results change. A session
can end without warning, so it must always say what is done, what is left and the exact next action.

Near the session's limit: start nothing new, finish the safe step, and write into PROGRESS.md the changed files, finished and unfinished
parts, test results and next action. No decision may exist only in the conversation.

A **checkpoint** tells the owner: suggested commit message, files changed, task status, test results, whether it is safe to commit, and
remaining risks. Without permission to commit, list each finished task's files in PROGRESS.md so they can be committed apart.

## 6. Commands

- `/idea <text>` adds an idea to TASK.md without building it or disturbing the current task.
- `/continue` picks up the work from these files.

Both are in `.claude/commands/`. If a Claude app uses `/continue` for its own feature, write "Follow .claude/commands/continue.md".

## 7. Audits, tests and issues

[AUDIT_LOG.md](AUDIT_LOG.md) is the record for every session. The owner never has to turn a finding into a task.

- **Before any audit or review**, read its areas and findings and run `python3 scripts/tasks.py audit`. Inspect only what was never inspected, what changed
  since, and what those changes touch. A new session is no reason to repeat one.
- Repeat a passed area only for a reason, and write it down: a security problem, a critical fix, or a change to sign-in, permissions, the database,
  dependencies, API answers, deployment or architecture; a failed test; an incident.
- **Every issue found in any work** (tests, reviews, CI, browser, deployment, documents) is recorded at once, without asking:
  1. Confirm it with evidence. If that is not possible, make it a task to find out, and never call it a bug.
  2. Look for it in TASK.md and AUDIT_LOG.md. One cause is one task, however many symptoms.
  3. If the task in progress is wrong or unsafe without the fix, fix it there. Otherwise add a task as `/idea` does, and go on with the current one.
  4. Add the finding to AUDIT_LOG.md with its task, and the audit's ID to the task.
- A finding becomes `VERIFIED`, and its task `DONE`, only after the original case was tried again. Until then it is `FIXED_UNVERIFIED`.
- After an audit: a row under Audits, and the state, commit and scope of its areas. Write the scope that was really checked. If the code is not
  committed yet, say so and set the commit later.
- After a full run, or one that closes a finding: a row under Test runs, failures included.
- Keep it short, and never delete history.
