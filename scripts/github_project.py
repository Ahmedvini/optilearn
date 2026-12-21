#!/usr/bin/env python3
"""Initialize requested Project fields/items/views; --verify audits without mutation.

Initial provisioning only: existing issue statuses are preserved on reruns. Views
that need unavailable grouping/sorting controls are documented for manual setup.
"""
import argparse
import json

from github_backlog import MILESTONES, ROOT, api, gh, load_tasks, task_issues

OWNER = "Ahmedvini"
REPO = "Ahmedvini/optilearn"
TITLE = "OptiLearn Development Roadmap"
OPTIONS = {
    "Status": ["Backlog", "Ready", "In Progress", "In Review", "Blocked", "Done"],
    "Priority": ["P0", "P1", "P2"],
    "Area": ["frontend", "semantic analysis", "LLVM", "optimization", "ML", "benchmarking", "evaluation", "documentation", "infrastructure"],
    "Planned Week": [f"Week {n}" for n in range(1, 13)],
}


def graphql(query, **variables):
    result = api("graphql", "POST", {"query": query, "variables": variables})
    if result.get("errors"):
        raise RuntimeError(json.dumps(result["errors"]))
    return result["data"]


def mutation(name, input_type, selection, payload):
    return graphql(f"mutation($input:{input_type}!) {{ {name}(input:$input) {{ {selection} }} }}", input=payload)[name]


def project_fields(project_id):
    return graphql('''query($id:ID!) { node(id:$id) { ... on ProjectV2 {
      fields(first:100) { nodes { ... on ProjectV2Field { id name }
      ... on ProjectV2SingleSelectField { id name options { id name } } } }
    } } }''', id=project_id)["node"]["fields"]["nodes"]


def project_items(project_id):
    result = graphql('''query($id:ID!) { node(id:$id) { ... on ProjectV2 {
      items(first:100) { totalCount pageInfo { hasNextPage } nodes { id
        content { ... on Issue { number url id assignees(first:10) { nodes { login } } milestone { title } } }
        fieldValues(first:30) { nodes { ... on ProjectV2ItemFieldSingleSelectValue {
          name field { ... on ProjectV2SingleSelectField { name } }
        } } }
      } }
    } } }''', id=project_id)["node"]["items"]
    if result["pageInfo"]["hasNextPage"]:
        raise ValueError("Unexpected >100 items; refusing incomplete project audit")
    return result


def issue_side_items(project_id, issues):
    """Audit membership from issues as well as the inconsistent project listing."""
    result = graphql('''query($ids:[ID!]!) { nodes(ids:$ids) { ... on Issue { id number
      projectItems(first:20) { nodes { id isArchived project { id }
        content { ... on Issue { number url id assignees(first:10) { nodes { login } } milestone { title } } }
        fieldValues(first:30) { nodes { ... on ProjectV2ItemFieldSingleSelectValue {
          name field { ... on ProjectV2SingleSelectField { name } }
        } } }
      } }
    } } }''', ids=[issue["node_id"] for issue in issues.values()])["nodes"]
    items = []
    for issue in result:
        matches = [item for item in issue["projectItems"]["nodes"]
                   if item["project"]["id"] == project_id and not item["isArchived"]]
        if len(matches) > 1:
            raise ValueError(f'Duplicate issue-side project membership: {issue["number"]}')
        items.extend(matches)
    return {"totalCount": len(items), "nodes": items}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--apply", action="store_true")
    group.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    tasks = load_tasks()
    if not args.apply and not args.verify:
        print("Validated local plan: project fields, 40 items, five views; no mutations.")
        return
    issues = task_issues(REPO)
    if set(issues) != {t["id"] for t in tasks}:
        raise ValueError("Create and verify all 40 task issues before provisioning the project")
    listing = gh("project", "list", "--owner", OWNER, "--limit", "100", "--format", "json")["projects"]
    matches = [p for p in listing if p["title"] == TITLE]
    if len(matches) > 1:
        raise ValueError("Ambiguous existing projects; inspect before proceeding")
    if not matches:
        if args.verify:
            raise ValueError("Project missing")
        project = gh("project", "create", "--owner", OWNER, "--title", TITLE, "--format", "json")
    else:
        project = matches[0]
    project_id, number = project["id"], project["number"]
    print(f'Project: https://github.com/users/{OWNER}/projects/{number}', flush=True)
    if not args.verify:
        gh("project", "link", str(number), "--owner", OWNER, "--repo", REPO)
    fields = {field["name"]: field for field in project_fields(project_id)}
    for name, options in OPTIONS.items():
        if name not in fields:
            if args.verify:
                raise ValueError(f"Field missing: {name}")
            gh("project", "field-create", str(number), "--owner", OWNER, "--name", name,
               "--data-type", "SINGLE_SELECT", "--single-select-options", ",".join(options), "--format", "json")
        elif [o["name"] for o in fields[name].get("options", [])] != options:
            if args.verify:
                raise ValueError(f"Options differ: {name}")
            # Preserve IDs when names match; initial default Status is safely replaced.
            previous = {o["name"]: o for o in fields[name].get("options", [])}
            desired = []
            for option in options:
                row = {"name": option, "color": "GRAY", "description": ""}
                if option in previous:
                    row["id"] = previous[option]["id"]
                desired.append(row)
            mutation("updateProjectV2Field", "UpdateProjectV2FieldInput", "projectV2Field { ... on ProjectV2SingleSelectField { id } }",
                     {"fieldId": fields[name]["id"], "singleSelectOptions": desired})
    fields = {field["name"]: field for field in project_fields(project_id)}
    for builtin in ["Assignees", "Milestone"]:
        if builtin not in fields:
            raise ValueError(f"Expected native field missing: {builtin}")
    existing = {i["content"]["id"]: i for i in issue_side_items(project_id, issues)["nodes"] if i.get("content")}
    for task in tasks:
        issue = issues[task["id"]]
        if issue["node_id"] in existing:
            continue  # Never reset ongoing status on reruns.
        if args.verify:
            raise ValueError(f'Project item missing: {task["id"]}')
        item = mutation("addProjectV2ItemById", "AddProjectV2ItemByIdInput", "item { id }",
                        {"projectId": project_id, "contentId": issue["node_id"]})["item"]
        values = {"Status": "Backlog", "Priority": task["priority"],
                  "Area": {"semantic-analysis": "semantic analysis", "llvm": "LLVM", "ml": "ML"}.get(task["area"], task["area"]),
                  "Planned Week": f'Week {task["week"]}'}
        for name, value in values.items():
            option_id = next(o["id"] for o in fields[name]["options"] if o["name"] == value)
            mutation("updateProjectV2ItemFieldValue", "UpdateProjectV2ItemFieldValueInput", "projectV2Item { id }",
                     {"projectId": project_id, "itemId": item["id"], "fieldId": fields[name]["id"], "value": {"singleSelectOptionId": option_id}})
        if not task["dependencies"]:
            ready_id = next(o["id"] for o in fields["Status"]["options"] if o["name"] == "Ready")
            mutation("updateProjectV2ItemFieldValue", "UpdateProjectV2ItemFieldValueInput", "projectV2Item { id }",
                     {"projectId": project_id, "itemId": item["id"], "fieldId": fields["Status"]["id"], "value": {"singleSelectOptionId": ready_id}})
        print(f'Added {task["id"]} with fields', flush=True)
    views = graphql('''query($id:ID!) { node(id:$id) { ... on ProjectV2 {
      views(first:30) { nodes { id number name layout filter groupByFields(first:10) { nodes {
      ... on ProjectV2Field { name } ... on ProjectV2SingleSelectField { name } } } } }
    } } }''', id=project_id)["node"]["views"]["nodes"]
    desired_views = {"Roadmap by planned week": "TABLE_LAYOUT", "Board by status": "BOARD_LAYOUT",
                     "Tasks by milestone": "TABLE_LAYOUT", "Tasks by owner": "TABLE_LAYOUT", "P0 and P1 priorities": "TABLE_LAYOUT"}
    if args.verify:
        actual_views = {view["name"]: view for view in views}
        for name, layout in desired_views.items():
            if name not in actual_views or actual_views[name]["layout"] != layout:
                raise ValueError(f"View missing or layout differs: {name}")
        if actual_views["P0 and P1 priorities"]["filter"] != "priority:P0,P1":
            raise ValueError("Priority view filter differs")
    if not args.verify:
        existing_names = {view["name"] for view in views}
        for name, layout in desired_views.items():
            if name in existing_names:
                continue
            view = mutation("createProjectV2View", "CreateProjectV2ViewInput", "projectV2View { id name number layout }", {
                "projectId": project_id, "name": name, "layout": layout,
                "configuration": {"visibleFieldIds": [fields[n]["id"] for n in ["Title", "Status", "Priority", "Assignees", "Milestone", "Area", "Planned Week"]]},
            })["projectV2View"]
            if name == "P0 and P1 priorities":
                mutation("updateProjectV2View", "UpdateProjectV2ViewInput", "projectV2View { id filter }", {"viewId": view["id"], "filter": "priority:P0,P1"})
            print(f'Created view: {name} ({layout})', flush=True)
    listing_items = project_items(project_id)
    items = issue_side_items(project_id, issues)
    expected_numbers = {issue["number"] for issue in issues.values()}
    actual_numbers = [item["content"].get("number") for item in items["nodes"] if item.get("content")]
    if items["totalCount"] != 40 or len(actual_numbers) != len(set(actual_numbers)) or set(actual_numbers) != expected_numbers:
        raise ValueError("Project must contain exactly the 40 distinct task issues")
    by_number = {item["content"]["number"]: item for item in items["nodes"]}
    for task in tasks:
        issue = issues[task["id"]]
        item = by_number[issue["number"]]
        actual_assignees = sorted(user["login"] for user in item["content"]["assignees"]["nodes"])
        if actual_assignees != sorted(user["login"] for user in issue["assignees"]):
            raise ValueError(f'Project assignee differs: {task["id"]}')
        if (item["content"].get("milestone") or {}).get("title") != MILESTONES[task["milestone"]][0]:
            raise ValueError(f'Project milestone differs: {task["id"]}')
        values = {f["field"]["name"]: f["name"] for f in item["fieldValues"]["nodes"] if "field" in f}
        expected = {"Priority": task["priority"], "Area": {"semantic-analysis": "semantic analysis", "llvm": "LLVM", "ml": "ML"}.get(task["area"], task["area"]), "Planned Week": f'Week {task["week"]}'}
        if any(values.get(key) != value for key, value in expected.items()):
            raise ValueError(f'Item values differ: {task["id"]}')
        if values.get("Status") not in OPTIONS["Status"]:
            raise ValueError(f'Status invalid: {task["id"]}')
    print("Verified 40 issue-side project links and priority/area/week/assignee/milestone values; project listing audited separately.")
    if not args.verify:
        (ROOT / "docs/github-project.json").write_text(json.dumps({"id": project_id, "number": number, "url": f"https://github.com/users/{OWNER}/projects/{number}", "fields": fields, "issue_side_count": items["totalCount"], "project_listing_count": listing_items["totalCount"]}, indent=2) + "\n")

    if listing_items["totalCount"] != 40 or {item["content"].get("number") for item in listing_items["nodes"] if item.get("content")} != expected_numbers:
        raise ValueError(f'GitHub listing inconsistency: issue-side links={items["totalCount"]}, project.items={listing_items["totalCount"]}. Membership audit remains incomplete; see docs/github-setup.md.')


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError) as error:
        raise SystemExit(f"error: {error}") from error
