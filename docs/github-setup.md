# GitHub setup and verification

Current policy (user update): all 40 tasks are open to any contributor with
repository access. All assignees are cleared once; contributors assign themselves
when they start work. Original role allocations and assignment counts in the
initial setup history below are superseded. Normal provisioning preserves later
self-assignments; only explicit `--apply --unassign` clears claims. The original
specification/transfer manifest retain historical role guidance, not restrictions.

Repository: [Ahmedvini/optilearn](https://github.com/Ahmedvini/optilearn), private,
default branch `main`. Project:
[OptiLearn Development Roadmap](https://github.com/users/Ahmedvini/projects/5).

Exactly 40 task issues T01–T40 were created, preserving Section 14's IDs, titles,
priorities, dependencies, accountable roles and milestone allocation. Acceptance
criteria were expanded from the task objectives and specification constraints.
Planned delivery weeks/areas are mapped explicitly in [the roadmap](roadmap.md)
because the supplied Section 14 tables do not actually include those columns.
[Issue URL manifest](github-issues.json) records each actual number/URL/node ID.
The provisioner checks task titles, acceptance criteria, role, week, priority, area,
milestone, labels, actual dependency references, and verified assignments.

Four milestones have no due dates: M0 Week 1 (8 tasks), M1 Weeks 2–6 (10),
M2 Weeks 7–10 (11), M3 Weeks 11–12 (11). Eighteen requested category labels were
added (six type, three priority, nine area); default GitHub labels were retained.
T39/T40 remain P2 and do not block required tasks. Issues stay open: documentary
or scaffold work alone does not satisfy external approval and review requirements.

The user supplied usernames in role order. Both accounts were verified through
GitHub's user API. `Ahmedvini` is Person A and has repository assignment eligibility:
18 issues assigned. `Habibamohamed2006` is Person B: 22 issues left unassigned.
GitHub returned HTTP 404 from the assignee eligibility endpoint and did not list
Person B as assignable in this private repository. An account existing is not proof
of repository access. No collaborator invitation was sent.

Manual access step: the repository owner adds `Habibamohamed2006` with write access
under repository Settings → Collaborators and waits for acceptance. Also grant
access to the private Project under its Manage access settings. Then rerun the
backlog provisioner and verify actual eligibility/assignments. CODEOWNERS is deferred
until both teammates have verified write access; it must not name invalid reviewers.
No license was chosen because the user supplied no licensing details. Instructor
approval, calendar dates and rubric constraints remain recorded in [T01](requirements.md).

Project single-select fields: Status (Backlog, Ready, In Progress, In Review,
Blocked, Done), Priority (P0/P1/P2), Area (nine requested areas), Planned Week
(Week 1–12). Native Assignees and Milestone mirror each issue. All items are first
set to Backlog; only dependency-free T01 is moved to Ready. No task is marked
In Progress, Done or closed. Repository and project remain private.

The API exposes layout/filter/visible-field controls but not view grouping/sorting
configuration. A relative-week roadmap uses a table: a dated roadmap axis would
require calendar dates, which are intentionally unset. Remaining grouping/sorting
steps must be performed in the UI, not inferred from view names. See the final
view audit appended below for actual layouts, filters and groups.

Provisioning/audit commands (authenticated `gh`; no credentials in files):

```bash
python3 scripts/github_backlog.py              # local validation only
python3 scripts/github_project.py              # local validation only
python3 scripts/github_backlog.py --verify     # read-only remote audit
python3 scripts/github_project.py --verify     # read-only membership/field audit
# Explicit initial provisioning/recovery, after inspecting the intended repository:
python3 scripts/github_backlog.py --apply
python3 scripts/github_project.py --apply
```

These are initial setup tools, not an ongoing status synchronizer. They reuse
matching task IDs/projects rather than create duplicates; fail on mismatched titles,
ambiguous projects or API errors; preserve existing project statuses, and refuse to
replace subsequently edited issue bodies. Checkbox progress is preserved. All 40
issue numbers exist before dependency bodies are linked. Errors stop the operation;
inspect actual remote state before resuming. If a failure occurs after adding a
project item but before all its fields are set, fill the reported missing fields
manually before verifying: existing items are deliberately not reset on rerun.

Initial CI evidence: [run 39865364190](https://github.com/Ahmedvini/optilearn/actions/runs/39865364190)
completed successfully, including strict tools, C++ build/CTest, pinned Python
installation/tests and formatting. Later project automation changes are reviewed
in a separate PR and require their own workflow evidence.

Verified final view configuration:

| View | Created layout | Verified filter | Manual step still required |
|---|---|---|---|
| Roadmap by planned week | Table | None | Group/sort by Planned Week; no invented calendar axis |
| Board by status | Board | None | Set Group by Status |
| Tasks by milestone | Table | None | Set Group by Milestone |
| Tasks by owner | Table | None | Set Group by Assignees |
| P0 and P1 priorities | Table | `priority:P0,P1` | Optional priority sorting |

The default ungrouped `View 1` was retained. The API reports empty grouping for
all views; their names do not imply grouping was configured.

**Unresolved GitHub listing inconsistency:** all 40 add-item mutations succeeded.
Issue-side `projectItems` and direct item-node queries verify 40 distinct,
nonarchived links to this project with expected fields, assignees and milestones:
T01 Ready, 39 Backlog, none In Progress/Done. However, the inverse
`ProjectV2.items` query and `gh project item-list` return totalCount **0**. Thus the
board's full membership/visibility audit is **not complete**. The verification
command intentionally exits nonzero for this mismatch; it does not hide the failure.
[The audit snapshot](github-project-audit.json) records item IDs, values and views;
[project metadata](github-project.json) records both counts. No items were deleted,
recreated, or moved to a second project as a workaround.

This resembles a [user-reported GitHub indexing inconsistency](https://github.com/orgs/community/discussions/188487)
where item nodes exist but the project listing omits them; the cause here has not
been confirmed by GitHub. Manual resolution: inspect the project UI, rerun
`python3 scripts/github_project.py --verify` later, and contact GitHub support with
project ID `PVT_kwHOB6GtPc4BoToj` and the recorded item IDs if the mismatch persists.
Do not recreate the 40 issues or declare the board verified until the listing and
issue-side membership agree.

Final local/review evidence:

- Feature branch `setup/github-roadmap`, [draft PR #41](https://github.com/Ahmedvini/optilearn/pull/41).
- [Branch CI run 39866693616](https://github.com/Ahmedvini/optilearn/actions/runs/39866693616)
  passed the strict configure/build, both CTest suites, all 9 Python tests,
  dependency consistency, formatting and syntax checks.
- A clean checkout of that branch configured with the extracted GNU Bison 3.8.2,
  built and passed both CTest suites and all 9 Python tests. It used this host's
  installed LLVM/GCC and existing pinned virtual environment; it is not a claim
  that both teammates have independently reproduced the setup.
- The source specification matches the original byte-for-byte; working trees
  were clean after the verification commands. No compiler-stage or benchmark
  results were fabricated.
- Backlog remote verification passes. Project remote verification exits 1 for
  the recorded 40 issue links versus zero listed items. This remains a real
  unresolved setup blocker; no milestone or task was falsely closed.

Next task: T01, available for self-assignment. The requirements draft records the user's
confirmed engineering scope and unanswered instructor constraints. Obtain and
record course approval before accepting T01 and formally unblocking T02/T05/T08.
The first implementation increment remains the tested scaffold; lexer work T09
waits for its language/interface prerequisites.

Self-assignment follow-up: all 40 task issues remain open and now have zero assignees.
Each live issue invites any contributor with access to claim it by assigning themselves.
All 40 add-to-project operations were retried successfully with the same existing item
IDs (no duplicate links). Issue-side membership and native Assignees fields confirm
40 unassigned project tasks; the inverse project listing still reports zero.

Visibility investigation: the official GitHub status API reported an active
**Project updates delayed** incident (`wq8305lppdc2`, investigating; status-page
update 2026-10-22 22:28:45 UTC), explicitly including newly added Project items.
Source: [GitHub status](https://www.githubstatus.com/),
[status API snapshot source](https://www.githubstatus.com/api/v2/summary.json).
This matches our issue-side/Project-list discrepancy; recovery timing is controlled
by GitHub. Do not delete/recreate issues or repeatedly re-add linked items.

A dedicated [Backlog view](https://github.com/users/Ahmedvini/projects/5/views/7)
was created using the documented REST view API. It is a board with no filter and
Status as its column field (`vertical_group_by`); GraphQL readback confirms that
configuration. The earlier manual-grouping limitation applies to the original
GraphQL-created views, not this new view. At this audit, the Project listing still
contains zero items, and all 40 source issues are open and unassigned. Refresh the
Backlog view after GitHub recovers; rerun the existing verifier before declaring
visibility resolved.
