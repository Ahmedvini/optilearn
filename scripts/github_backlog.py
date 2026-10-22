#!/usr/bin/env python3
"""Provision or verify the authoritative backlog; no guessed account assignments.

Default is a local plan. --apply creates/reuses labels, milestones and task issues,
then links real issue numbers. --verify is read-only. Run from any working directory.
Project membership is separately provisioned and audited in docs/github-setup.md.
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MILESTONES = {
    "M0": ("M0 — Project Setup and Design", "Week 1"),
    "M1": ("M1 — Frontend and Baseline Compiler", "Weeks 2–6"),
    "M2": ("M2 — Optimization Selection and Dataset", "Weeks 7–10"),
    "M3": ("M3 — Evaluation and Final Deliverables", "Weeks 11–12"),
}


def gh(*args, payload=None):
    result = subprocess.run(
        ["gh", *args], input=json.dumps(payload) if payload is not None else None,
        text=True, capture_output=True, check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout) if result.stdout.strip() else None


def api(path, method="GET", payload=None):
    args = ["api", path, "--method", method]
    if payload is not None:
        args += ["--input", "-"]
    return gh(*args, payload=payload)


def pages(path):
    rows = []
    for page in range(1, 100):
        batch = api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        rows.extend(batch)
        if len(batch) < 100:
            return rows
    raise RuntimeError("Pagination limit reached; refusing incomplete audit")


def load_tasks():
    tasks = json.loads((ROOT / "docs/backlog.json").read_text())
    section = (ROOT / "docs/project-spec.md").read_text().split(
        "# 14. Expanded GitHub issue plan", 1)[1].split("## 14.1", 1)[0]
    authoritative = []
    for line in section.splitlines():
        if re.match(r"\| T\d\d \|", line):
            ident, title, owner, priority, dependencies = [v.strip() for v in line.strip("|").split("|")]
            authoritative.append((ident, title, owner, priority, re.findall(r"T\d\d", dependencies)))
    if len(tasks) != 40 or len(authoritative) != 40:
        raise ValueError("Expected exactly 40 authoritative tasks")
    seen = set()
    for task, source in zip(tasks, authoritative):
        ident, title, owner, priority, dependencies = source
        if task["id"] != ident or task["title"] != title or task["priority"] != priority:
            raise ValueError(f"Specification mismatch: {ident}")
        if task["dependencies"] != dependencies or not set(dependencies) <= seen:
            raise ValueError(f"Invalid or non-topological dependencies: {ident}")
        n = int(ident[1:])
        milestone = "M0" if n <= 8 else "M1" if n <= 18 else "M2" if n <= 29 else "M3"
        window = {"M0": (1, 1), "M1": (2, 6), "M2": (7, 10), "M3": (11, 12)}[milestone]
        if task["milestone"] != milestone or not window[0] <= task["week"] <= window[1]:
            raise ValueError(f"Invalid milestone/week: {ident}")
        if task["owner_role"] != ("Person A" if "Person A" in owner else "Person B"):
            raise ValueError(f"Owner mismatch: {ident}")
        if task["shared"] != owner.startswith("Shared") or not task["acceptance_criteria"]:
            raise ValueError(f"Missing shared responsibility or acceptance criteria: {ident}")
        seen.add(ident)
    if seen != {f"T{i:02}" for i in range(1, 41)}:
        raise ValueError("Duplicate or missing task IDs")
    return tasks


def labels_for(task):
    return [f'type: {task["type"]}', f'priority: {task["priority"]}', f'area: {task["area"]}']


def issue_body(task, tasks, issues=None):
    def reference(ident):
        return f'#{issues[ident]["number"]} ({ident})' if issues else ident
    blocked = ", ".join(reference(d) for d in task["dependencies"]) or "None"
    blocks = ", ".join(reference(t["id"]) for t in tasks if task["id"] in t["dependencies"]) or "None"
    criteria = "\n".join(f"- [ ] {c}" for c in task["acceptance_criteria"])
    return f'''## Objective
{task["title"]}. Deliver this bounded task according to the authoritative project specification.

## Owner
- Availability: open to any contributor with repository access.
- Claiming: assign yourself when you start work; the contributor doing the task owns it.
- Collaboration: coordinate dependencies and request another contributor's review.
- GitHub assignment: self-assignment only; no automatic assignment by role.

## Planned window
Week {task["week"]} / Milestone {task["milestone"]} ({MILESTONES[task["milestone"]][1]})
- Priority: {task["priority"]}
- Area: {task["area"]}

## Dependencies
- Blocked by: {blocked}
- Blocks: {blocks}

## Acceptance criteria
{criteria}

## Implementation notes
Use `docs/project-spec.md` Sections 13–15 and `docs/roadmap.md`; Section 14 supersedes the older backlog. Week is a delivery target derived from Section 13; early preparatory work does not close dependent tasks. Keep fixed-pipeline correctness independent of ML. {"Optional P2 extension; must not delay required core work." if task["priority"] == "P2" else "Do not broaden this task into later implementation stages."}

## Definition of done
Demonstrate each acceptance criterion with relevant behavioral tests or documentary evidence, pass the documented build/checks where applicable, surface errors clearly, update documentation, and obtain the other teammate's review before merging. Unresolved external approvals or hosted checks remain explicit; do not mark complete without evidence.
'''


def normalized_checkboxes(body):
    return body.replace("- [x] ", "- [ ] ").replace("- [X] ", "- [ ] ")


def safe_body_update(existing, target, newly_created=False):
    """Preserve progress and refuse to replace later human edits on a rerun."""
    if newly_created or existing == target:
        return target
    legacy_owner = re.compile(
        r"## Owner\n- Accountable role: Person [AB]\n"
        r"- Collaborator\(s\): (?:Person [AB]|Other teammate reviews interfaces and PR)\n"
        r"- GitHub assignment: [^\n]*\n"
    )
    target_owner = re.search(r"## Owner\n.*?(?=\n## Planned window)", target, re.DOTALL)
    if target_owner and legacy_owner.search(existing):
        migrated = legacy_owner.sub(lambda _: target_owner[0], existing)
        if normalized_checkboxes(migrated) == normalized_checkboxes(target):
            return migrated
    pattern = r"^- GitHub assignment:.*$"
    current_contract = re.sub(pattern, "", normalized_checkboxes(existing), flags=re.MULTILINE)
    target_contract = re.sub(pattern, "", normalized_checkboxes(target), flags=re.MULTILINE)
    if current_contract != target_contract:
        raise ValueError("Existing issue body was edited; review it manually before provisioning again")
    assignment = re.search(pattern, target, flags=re.MULTILINE)
    return re.sub(pattern, lambda _: assignment[0], existing, flags=re.MULTILINE)


def issue_update_payload(issue, body, clear_assignees=False):
    """Preserve self-claimed work unless a one-time reset was explicitly requested."""
    payload = {}
    if issue["body"] != body:
        payload["body"] = body
    if clear_assignees and issue["assignees"]:
        payload["assignees"] = []
    return payload


def task_issues(repo):
    result = {}
    for issue in pages(f"repos/{repo}/issues?state=all"):
        if "pull_request" in issue:
            continue
        match = re.match(r"^\[(T\d\d)\]", issue["title"])
        if match:
            ident = match[1]
            if ident in result:
                raise ValueError(f"Duplicate existing task issue: {ident}")
            result[ident] = issue
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="Ahmedvini/optilearn")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--apply", action="store_true")
    group.add_argument("--verify", action="store_true")
    parser.add_argument("--unassign", action="store_true",
                        help="Clear existing assignees once, with --apply; normal reruns preserve claims")
    args = parser.parse_args()
    if args.unassign and not args.apply:
        parser.error("--unassign requires --apply")
    tasks = load_tasks()
    if not args.apply and not args.verify:
        print("Validated local plan: 40 tasks, 4 milestones, no mutations.")
        return
    repo = args.repo
    milestones = {m["title"]: m for m in pages(f"repos/{repo}/milestones?state=all")}
    if args.apply:
        # Reuse exact labels; never modify or remove unrelated labels.
        existing = {label["name"] for label in pages(f"repos/{repo}/labels")}
        labels = {"type": ["feature", "bug", "documentation", "testing", "research", "infrastructure"],
                  "priority": ["P0", "P1", "P2"],
                  "area": ["frontend", "semantic-analysis", "llvm", "optimization", "ml", "benchmarking", "evaluation", "documentation", "infrastructure"]}
        for category, values in labels.items():
            for value in values:
                name = f"{category}: {value}"
                if name not in existing:
                    api(f"repos/{repo}/labels", "POST", {"name": name, "color": {"type": "1d76db", "priority": "d93f0b", "area": "5319e7"}[category]})
        for title, weeks in MILESTONES.values():
            if title not in milestones:
                milestones[title] = api(f"repos/{repo}/milestones", "POST", {"title": title, "description": f"{weeks}; relative project weeks, no calendar due date. See docs/roadmap.md for exit gates."})
    issues = task_issues(repo)
    newly_created = set()
    if args.apply:
        for task in tasks:
            ident = task["id"]
            expected_title = f'[{ident}] {task["title"]}'
            if ident in issues:
                if issues[ident]["title"] != expected_title:
                    raise ValueError(f"Existing title differs: {ident}; inspect before reuse")
                continue
            issues[ident] = api(f"repos/{repo}/issues", "POST", {
                "title": expected_title, "body": issue_body(task, tasks),
                "milestone": milestones[MILESTONES[task["milestone"]][0]]["number"],
                "labels": labels_for(task),
            })
            newly_created.add(ident)
            print(f'Created {ident}: {issues[ident]["html_url"]}', flush=True)
        # Dependency references are updated only after all target issues exist.
        for task in tasks:
            issue = issues[task["id"]]
            body = safe_body_update(issue["body"], issue_body(task, tasks, issues), task["id"] in newly_created)
            payload = issue_update_payload(issue, body, clear_assignees=args.unassign)
            if payload:
                api(f'repos/{repo}/issues/{issue["number"]}', "PATCH", payload)
                print(f'Updated {task["id"]}: self-assignment policy', flush=True)
    issues = task_issues(repo)
    if set(issues) != {t["id"] for t in tasks}:
        raise ValueError("Missing/unexpected task IDs in remote backlog")
    for task in tasks:
        issue = issues[task["id"]]
        if issue["title"] != f'[{task["id"]}] {task["title"]}' or normalized_checkboxes(issue["body"]) != issue_body(task, tasks, issues):
            raise ValueError(f'Title/body/criteria/dependencies differ: {task["id"]}')
        milestone = issue.get("milestone") or {}
        if milestone.get("title") != MILESTONES[task["milestone"]][0] or milestone.get("due_on"):
            raise ValueError(f'Invalid milestone/date: {task["id"]}')
        if not set(labels_for(task)) <= {label["name"] for label in issue["labels"]}:
            raise ValueError(f'Labels differ: {task["id"]}')
        if args.unassign and issue["assignees"]:
            raise ValueError(f'Assignees remain after explicit reset: {task["id"]}')
    count = sum(bool(issue["assignees"]) for issue in issues.values())
    print(f"Verified exactly 40 task issues: titles, criteria, roles, weeks, priorities, areas, milestones, dependencies; {count} assigned.")
    if args.apply:
        (ROOT / "docs/github-issues.json").write_text(json.dumps({
            ident: {"number": issue["number"], "url": issue["html_url"], "node_id": issue["node_id"]}
            for ident, issue in issues.items()
        }, indent=2) + "\n")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError) as error:
        raise SystemExit(f"error: {error}") from error
