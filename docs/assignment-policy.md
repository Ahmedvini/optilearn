# Task ownership policy

The user's updated instruction supersedes the specification's fixed Person A/B
allocation: all tasks are open to any contributor with repository access. Tasks
start unassigned. The contributor doing the work assigns themselves when they start,
coordinates dependencies, and moves the item to In Progress. Request another
contributor's review; release the assignment if abandoning the work.

No automatic assignment by role is permitted. `github_backlog.py --apply` preserves
existing contributor claims. `--apply --unassign` is an explicit one-time reset and
must not be used during ordinary provisioning. Verification allows claimed tasks.
The original role columns in the specification and transfer manifest are historical
planning guidance, not eligibility restrictions. Repository visibility and GitHub
access permissions remain unchanged.
