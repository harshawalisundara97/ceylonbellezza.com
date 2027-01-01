---
description: Pick up the work where the last session stopped
argument-hint: [optional note]
---

Continue this project from the repository alone. Assume you know nothing from earlier conversations or from account memory.
Note from the owner, if any: $ARGUMENTS

**Restore**

1. Read CLAUDE.md, PROGRESS.md and TASK.md completely, then the build order in IMPLEMENTATION_PLAN.md. Open other documents only if the
   task needs them. On a new computer, see HANDOVER.md.
2. Run `git branch --show-current`, `git status`, `git log --oneline -10`, `git fetch origin` and `git status -sb`.
   - Not on `main`: stop and explain. Don't switch.
   - Uncommitted changes: read them (`git diff`, new files) before anything else. They may be unfinished work. Never discard them.
   - Behind `origin/main` with a clean tree: `git pull --ff-only origin main`. Behind with changes, or diverged: stop and explain.
3. Run `python3 scripts/tasks.py check` and `python3 scripts/tasks.py next`. Look at the last CI run (`gh run list -L 1`) if `gh` works.

**Verify**

4. Compare the notes with the real code and tests of the task in progress. The code decides, not the notes. Work out what is finished,
   what is missing and what is broken. Run the task's own tests.
   - Finished, but not recorded: run every check in CLAUDE.md, then mark it `DONE`.
   - Marked `DONE`, but visibly unfinished: say so and set it right first.
   - Nothing in progress: take the task that `next` names.

**Report**, briefly: previous task, its status, what is done, what is left, next step.

**Work**

5. Go straight on, without asking for instructions again. Don't restart, repeat or rewrite finished work. Keep the task's scope and the
   technical decisions unless there is a shown reason to change them, and record that reason.
6. Follow the task steps in CLAUDE.md, and go on to the next task when one is done. Commit, push and deploy only with the owner's permission.
