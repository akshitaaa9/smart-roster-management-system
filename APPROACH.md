# Approach note

RosterFlow separates brand/process coverage requirements from employee availability and assignments. The scheduling engine first places weekly offs using a coverage-aware greedy heuristic, then uses maximum bipartite matching to assign available employees to non-overlapping AM/PM staffing slots. Mandatory constraints and softer preferences are validated independently, and unresolved gaps are shown explicitly rather than hidden.

The browser interface uses HTML/CSS/JavaScript, with FastAPI endpoints and SQLite persistence for isolated demonstration workspaces. An operations manager can configure rules, edit allocations, update availability, and approve date-specific backup recommendations; changes trigger revalidation without discarding the entire monthly roster. The demo uses 32 fictional employees across 25 brands and four pods, including exactly 80% single-resource brands.

Key trade-offs: a two-block day and greedy weekly-off placement make the solution explainable and lightweight. Daily matching is exact for the fixed working set, but a monthly global optimizer, authenticated users, persistent production database and finer workload/skill data would be natural next steps.
