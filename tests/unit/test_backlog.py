"""Prevent accidental duplicate/changed task provisioning before remote mutations."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("github_backlog", ROOT / "scripts/github_backlog.py")
backlog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backlog)


def test_authoritative_plan_and_dependency_links():
    tasks = backlog.load_tasks()
    assert len(tasks) == 40
    assert sum(t["milestone"] == "M0" for t in tasks) == 8
    assert sum(t["milestone"] == "M1" for t in tasks) == 10
    assert sum(t["milestone"] == "M2" for t in tasks) == 11
    assert sum(t["milestone"] == "M3" for t in tasks) == 11
    assert [t["id"] for t in tasks if t["priority"] == "P2"] == ["T39", "T40"]
    # Deliberately nonmatching numbers catch accidental task-ID-as-issue-number links.
    issues = {task["id"]: {"number": 100 + index} for index, task in enumerate(tasks)}
    body = backlog.issue_body(tasks[1], tasks, issues)
    assert "Blocked by: #100 (T01)" in body
    assert "Blocks: #102 (T03)" in body
    assert "- [ ]" in body
    assert "Definition of done" in body


@pytest.mark.parametrize("defect", ["duplicate", "priority", "owner", "dependency", "week", "criteria"])
def test_invalid_transfer_plan_rejected(tmp_path, monkeypatch, defect):
    tasks = copy.deepcopy(backlog.load_tasks())
    if defect == "duplicate":
        tasks[-1] = copy.deepcopy(tasks[-2])
    elif defect == "priority":
        tasks[-1]["priority"] = "P0"
    elif defect == "owner":
        tasks[0]["owner_role"] = "Person B"
    elif defect == "dependency":
        tasks[1]["dependencies"] = ["T40"]
    elif defect == "week":
        tasks[0]["week"] = 12
    else:
        tasks[0]["acceptance_criteria"] = []
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "backlog.json").write_text(json.dumps(tasks))
    (docs / "project-spec.md").write_text((ROOT / "docs/project-spec.md").read_text())
    monkeypatch.setattr(backlog, "ROOT", tmp_path)
    with pytest.raises(ValueError):
        backlog.load_tasks()


def test_rerun_preserves_human_progress_and_rejects_body_overwrite():
    original = "- GitHub assignment: pending\n- [x] Verified behavior\n"
    target = "- GitHub assignment: @verified\n- [ ] Verified behavior\n"
    assert backlog.safe_body_update(original, target) == "- GitHub assignment: @verified\n- [x] Verified behavior\n"
    with pytest.raises(ValueError, match="edited"):
        backlog.safe_body_update(original + "Human implementation notes\n", target)


def test_default_provisioning_preserves_self_assigned_work():
    issue = {"body": "current", "assignees": [{"login": "contributor"}]}
    assert backlog.issue_update_payload(issue, "current") == {}
    assert backlog.issue_update_payload(issue, "updated") == {"body": "updated"}
    assert backlog.issue_update_payload(issue, "current", clear_assignees=True) == {"assignees": []}


def test_owner_policy_migration_preserves_checked_criteria():
    tasks = backlog.load_tasks()
    target = backlog.issue_body(tasks[0], tasks)
    current_owner = target.split("## Owner\n", 1)[1].split("\n## Planned window", 1)[0]
    legacy_owner = ("- Accountable role: Person A\n"
                    "- Collaborator(s): Person B\n"
                    "- GitHub assignment: @Ahmedvini: verified account and repository assignment eligibility.\n")
    existing = target.replace(current_owner, legacy_owner).replace("- [ ]", "- [x]", 1)
    migrated = backlog.safe_body_update(existing, target)
    assert "open to any contributor" in migrated
    assert "- [x]" in migrated
    assert "Accountable role" not in migrated
    with pytest.raises(ValueError, match="edited"):
        backlog.safe_body_update(existing + "Human notes\n", target)
