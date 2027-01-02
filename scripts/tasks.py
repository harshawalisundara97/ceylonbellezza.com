"""Checks the task queue in TASK.md and the findings in AUDIT_LOG.md, and finds the next task. Needs only Python 3.9 or newer.

    python3 scripts/tasks.py check              problems in both files, used by CI
    python3 scripts/tasks.py next               the task to work on now
    python3 scripts/tasks.py next-id            the first unused ID
    python3 scripts/tasks.py position CBZ-129   place among the unfinished tasks
    python3 scripts/tasks.py audit              audited areas, and what changed in them since
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COLUMNS = ["id", "task", "priority", "category", "needs", "criteria", "tests", "status", "commit"]
PRIORITIES = ["Critical", "High", "Medium", "Low"]
STATUSES = ["BACKLOG", "READY", "IN_PROGRESS", "BLOCKED", "DONE"]
AREA_STATES = ["PASSED", "PARTIAL", "ISSUES", "NOT_INSPECTED"]
FINDING_STATES = ["OPEN", "FIXED_UNVERIFIED", "VERIFIED"]


def read_tasks(text):
    tasks = []
    for number, line in enumerate(text.splitlines(), 1):
        if not re.match(r"\|\s*CBZ-\d+\s*\|", line):
            continue
        cells = [cell.strip() for cell in line.strip()[1:].removesuffix("|").split("|")]
        if len(cells) != len(COLUMNS):
            raise SystemExit(f"TASK.md line {number}: {len(cells)} columns instead of {len(COLUMNS)}")
        task = dict(zip(COLUMNS, cells))
        task["needs"] = re.findall(r"CBZ-\d+", task["needs"])
        task["status"], _, task["reason"] = (part.strip() for part in task["status"].partition(":"))
        tasks.append(task)
    return tasks


def problems(tasks, progress):
    found = []
    ids = [task["id"] for task in tasks]
    done = {task["id"] for task in tasks if task["status"] == "DONE"}
    if not tasks:
        found.append("no tasks found")
    found += [f"{name} is used more than once" for name in sorted(set(ids)) if ids.count(name) > 1]
    for task in tasks:
        name, status = task["id"], task["status"]
        if status not in STATUSES:
            found.append(f"{name}: unknown status '{status}'")
        if task["priority"] not in PRIORITIES:
            found.append(f"{name}: unknown priority '{task['priority']}'")
        if not task["criteria"]:
            found.append(f"{name}: no acceptance criteria")
        if status == "BLOCKED" and not task["reason"]:
            found.append(f"{name}: BLOCKED needs a reason")
        found += [f"{name} depends on {other}, which does not exist" for other in task["needs"] if other not in ids]
        waiting = [other for other in task["needs"] if other not in done]
        if status in ("READY", "IN_PROGRESS") and waiting:
            found.append(f"{name} is {status} but waits for {', '.join(waiting)}")
        if status == "BACKLOG" and not waiting:
            found.append(f"{name} is BACKLOG but waits for nothing: set it to READY")
    current = [task["id"] for task in tasks if task["status"] == "IN_PROGRESS"]
    if len(current) > 1:
        found.append(f"more than one task is IN_PROGRESS: {', '.join(current)}")
    noted = re.search(r"^\| Current task \|(.*)\|$", progress, re.MULTILINE)
    named = re.findall(r"CBZ-\d+", noted.group(1)) if noted else []
    if named != current:
        found.append(f"PROGRESS.md names {named or 'no'} current task, TASK.md has {current or 'none'}")
    return found


def audit_rows(log, heading):
    section = log.partition(f"\n## {heading}\n")[2].partition("\n## ")[0]
    rows = [line.strip().strip("|").split("|") for line in section.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in row] for row in rows[2:]]


def audit_problems(log, tasks, text):
    found = []
    status = {task["id"]: task["status"] for task in tasks}
    audits = {row[0] for row in audit_rows(log, "Audits")}
    findings = audit_rows(log, "Findings")
    names = [row[0] for row in findings]
    if not audits or not findings or not audit_rows(log, "Areas"):
        found.append("AUDIT_LOG.md: a table is missing or empty")
    found += [f"{name} is used more than once" for name in sorted(set(names)) if names.count(name) > 1]
    for name, _, task, state, *proof in findings:
        if name.rpartition("-F")[0] not in audits:
            found.append(f"{name}: no such audit")
        if task not in status:
            found.append(f"{name}: needs the ID of its task")
        if state not in FINDING_STATES:
            found.append(f"{name}: unknown state '{state}'")
        if state != "VERIFIED" and status.get(task) == "DONE":
            found.append(f"{name} is {state}, but {task} is DONE")
        if state == "VERIFIED" and not "".join(proof):
            found.append(f"{name}: how was it verified?")
    found += [f"AUDIT_LOG.md, {row[0]}: unknown state '{row[1]}'" for row in audit_rows(log, "Areas") if row[1] not in AREA_STATES]
    found += [f"{name} is named in TASK.md, but not in AUDIT_LOG.md" for name in sorted(set(re.findall(r"AUD-\d+", text)) - audits)]
    return found


def git(*arguments):
    return subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True, text=True)


def show_areas(log):
    """Files changed since the commit each area was checked at, uncommitted ones included."""
    for area, state, commit, files, *_ in audit_rows(log, "Areas"):
        print(f"{state}: {area}")
        paths = re.findall(r"`([^`]+)`", files)
        if state == "NOT_INSPECTED" or not paths:
            continue
        changed = git("diff", "--name-only", commit, "--", *paths)
        if changed.returncode:
            print(f"    commit {commit} is not here, so what changed is unknown")
            continue
        new = git("ls-files", "--others", "--exclude-standard", "--", *paths).stdout
        names = sorted({*changed.stdout.split("\n"), *new.split("\n")} - {""})
        if names:
            print(f"    changed since {commit}: {len(names)} files: {', '.join(names[:6])}{' ...' if len(names) > 6 else ''}")


def in_order(tasks, plan):
    """Unfinished tasks: the one in progress, then the build order, then by phase and priority. Blocked and waiting ones come last."""
    section = plan.partition("## Build order")[2].partition("\n## ")[0]
    rows = [line for line in section.splitlines() if re.match(r"\| \d+ \|", line)]
    planned = re.findall(r"CBZ-\d+", "\n".join(rows))
    phase = {task["id"]: number for number, task in enumerate(tasks)}  # TASK.md is sorted by phase

    def key(task):
        group = {"IN_PROGRESS": 0, "READY": 1, "BACKLOG": 2}.get(task["status"], 3)
        if task["id"] in planned:
            return group, 0, planned.index(task["id"]), 0
        return group, 1, task["phase"], PRIORITIES.index(task["priority"]), phase[task["id"]]

    return sorted((task for task in tasks if task["status"] != "DONE"), key=key)


def add_phases(tasks, text):
    phase, phases = 0, {}
    for line in text.splitlines():
        heading = re.match(r"## Phase (\d+)", line)
        if heading:
            phase = int(heading.group(1))
        row = re.match(r"\|\s*(CBZ-\d+)\s*\|", line)
        if row:
            phases[row.group(1)] = phase
    for task in tasks:
        task["phase"] = phases[task["id"]]


def main(arguments):
    text, progress, plan = ((ROOT / name).read_text(encoding="utf-8") for name in ("TASK.md", "PROGRESS.md", "IMPLEMENTATION_PLAN.md"))
    tasks = read_tasks(text)
    add_phases(tasks, text)
    command = arguments[0] if arguments else ""
    log = (ROOT / "AUDIT_LOG.md").read_text(encoding="utf-8")
    if command == "audit":
        show_areas(log)
        return 0
    if command == "check":
        found = problems(tasks, progress) + audit_problems(log, tasks, text)
        print("\n".join(found) or f"TASK.md and AUDIT_LOG.md are in order: {len(tasks)} tasks")
        for status in STATUSES:
            print(f"  {status}: {sum(task['status'] == status for task in tasks)}")
        return 1 if found else 0
    if command == "next-id":
        print(f"CBZ-{max(int(task['id'][4:]) for task in tasks) + 1:03}")
        return 0
    queue = in_order(tasks, plan)
    if command == "next":
        if not queue or queue[0]["status"] not in ("IN_PROGRESS", "READY"):
            print("No task can be started: the rest is blocked or waiting")
            return 1
        task = queue[0]
        print(f"{task['id']} {task['status']} ({task['priority']}): {task['task']}\nAcceptance criteria: {task['criteria']}\nTests: {task['tests']}")
        return 0
    if command == "position" and len(arguments) == 2:
        for place, task in enumerate(queue, 1):
            if task["id"] == arguments[1]:
                print(f"{task['id']} is {task['status']}, number {place} of {len(queue)} unfinished tasks")
                return 0
        print(f"{arguments[1]} is finished or does not exist")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
