---
description: Add an idea to the task queue without building it
argument-hint: <the idea>
---

Add this idea to the queue in TASK.md: $ARGUMENTS

If no idea is written above, ask for it and stop. Otherwise follow the rules in CLAUDE.md and do only this. **Don't build the idea, change
code, change the task in progress, commit or push.** If you are in the middle of a task, go back to it afterwards.

1. Understand what is wanted and why. Look at the code when it matters: what exists already, what is missing.
2. Search TASK.md, `DONE` tasks included, and the findings in AUDIT_LOG.md for the same or a related task.
   - Already finished: say so with its ID and add nothing, unless something is really missing.
   - Needed to make an open task complete: extend that task's row. Keep its ID and status.
   - Extends the `IN_PROGRESS` task: only if that task is incomplete without it. Otherwise make a new task.
   - New: add one row. Split only if the parts are independent.
3. For a new row, take the ID from `python3 scripts/tasks.py next-id` and put it at the end of the phase that fits. Fill every column:
   - Task: a bold title, then the problem or benefit in a sentence
   - Priority: Critical (security, lost data or broken booking), High, Medium or Low, by what it gives salons, clients or the owner
   - Category, as used in that phase
   - Depends on: IDs, or `–`
   - Acceptance criteria that can be checked, with the related improvements it needs to work properly
   - Tests
   - Status: `READY` if everything it depends on is `DONE`, `BACKLOG` if not, `BLOCKED: reason` if it needs the owner or an outside service
   - Commit: empty
4. Change the build order in IMPLEMENTATION_PLAN.md only if it is Critical or the owner said when they want it. Say so if you do.
   If a phase's range of IDs there no longer fits, add the new ID to it.
5. Update the task counts in PROGRESS.md. Nothing else there.
6. Run `python3 scripts/tasks.py check`, then `python3 scripts/tasks.py position CBZ-NNN`.

Answer with: task ID, title, short description, priority, place in the queue, and whether it is new or was added to an existing task.
