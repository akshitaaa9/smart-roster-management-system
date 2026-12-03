# RosterFlow — Smart Roster Management System

Datastraw AI + Tech Internship Assessment. A browser-based operations planning tool with configurable rules, capacity-aware scheduling, validation, manual editing, and manager-approved temporary backup assignments.

## Start locally (Windows / Python 3.13)

1. Extract the project, open the `smart-roster` folder in VS Code and open Terminal → New Terminal.
2. Run these PowerShell commands (activation is not required):

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --reload
```

3. Open http://127.0.0.1:8000 in your browser. Click **Generate roster** for December 2026. The first request seeds the fictional data. `roster.db` is created locally and is ignored by Git. The default demo month and seeded holiday dates are intentional; other months are selectable and their holidays are configurable.
4. Press Ctrl+C in the terminal to stop the server. If `py` is unavailable, use `python -m venv .venv`. If port 8000 is in use, append `--port 8001` and use that URL instead.

## Features and data

| Requirement | Implementation |
|---|---|
| Employee, pod, brand, process management | Add/edit entities, designate pod leads, add/remove permanent or date-specific assignments in UI |
| Realistic staffing | 32 employees, 25 brands, 4 pods, 4 processes, 53 coverage rules; 20 brands (80%) have one permanent employee, five have two or three |
| Working-day rules | 365 days, daily except holidays, Sundays and holidays off; per-process AM/PM rules and weekday-specific staffing overrides |
| Employee constraints | Fixed or preferred weekly offs, available blocks, employee holiday rules, approved leave, comp-offs and unavailability |
| Monthly planning | Coverage-aware greedy weekly-off placement and daily maximum bipartite matching |
| Validation | Missing or insufficient coverage, overlapping block capacity, incompatible blocks, hard availability contradictions, missing weekly offs, moved preferences |
| Views and editing | Company, pod, brand, process and employee roster filters; coverage matrix with actual assigned staff; manual day editing |
| Handling changes | A leave or holiday updates affected dates; assignment and rule edits revalidate existing monthly schedules without resetting all weekly offs |
| Extras | Backup suggestions, CSV export, mandatory-issue publication gate, isolated demo workspaces |

## Architecture

```mermaid
flowchart LR
    UI[Browser: HTML, CSS, JavaScript] --> API[FastAPI JSON endpoints]
    API --> DB[(SQLite workspace state)]
    API --> S[Python scheduling and validation]
    S --> API
    API --> UI
```

`app.py` contains the FastAPI endpoints, storage layer and mutation validation. `scheduler.py` is a standalone deterministic scheduling engine. `seed.py` creates fictional resources. `static/` contains the browser interface. `tests/` contains automated tests. SQLite stores one JSON document per randomly generated browser workspace, including master data and monthly schedules. IDs model relationships in the document. The design isolates reviewers' changes and supports local persistence; it is deliberately simpler than normalized relational tables with multi-user access controls.

### Data model

- Pod: ID, name, lead employee ID.
- Employee: ID, name, pod ID, allowed AM/PM blocks, preferred weekday, fixed/flexible off policy, employee holiday flag.
- Brand and Process: independent reference IDs and names.
- Coverage Rule: ID, brand ID, process ID, AM/PM block, calendar policy, minimum staffing, optional weekday overrides.
- Assignment: employee ID + rule ID + optional date. Many employees can serve one rule, and an employee can serve multiple rules. A date limits a temporary assignment to one day.
- Availability Event: employee ID + date + approved leave/comp-off/unavailability. Public holidays are a separate date map.
- Roster: month → date → employee ID → status. Daily allocations are derived by matching and are displayed in Coverage. Publishing records a valid month; any configuration or schedule mutation invalidates publication.

## Scheduling algorithm

1. Expand selected month into calendar days and evaluate each coverage rule. A closed date requires zero staff, even if a weekday override exists.
2. Mark hard availability: approved event, employee holiday off, fixed weekly off. Other days initially work.
3. For each full Monday–Sunday week, assign one flexible weekly off per employee. Score each candidate by the reduction in maximum filled staffing slots if the employee is off. Prefer the employee's requested weekday among equally good choices. Partial weeks use the preferred day if present and available.
4. Expand each required staffing count into demand units. Construct a bipartite graph between demand units and eligible employee-block slots. Use augmenting paths to find maximum-cardinality matching. An employee can handle two non-overlapping blocks in a day, but never two simultaneous responsibilities in one block. A flexible employee may be reassigned by the matching algorithm to cover an otherwise unfilled requirement.
5. Revalidate the roster, including mandatory availability and full-week off rules, and return coverage gaps with causes and preference exceptions. Do not silently mark a shortfall as covered.
6. Recommend employees who have a permanent assignment to the same process elsewhere, are working, have the required block, and are not already allocated to that block. A manager confirms brand-specific suitability and approves a temporary assignment. Recompute coverage after the change.

The daily matching is maximum-cardinality for a fixed set of working employees. Weekly-off placement is greedy, not a globally optimal monthly constraint solver. Coverage requirements and approved leave are hard constraints; the system reports infeasibility rather than pretending to satisfy them. Preferred weekdays are soft constraints; one weekly off per full week is mandatory.

## Assumptions and limitations

- A day has two non-overlapping four-hour work blocks (AM and PM); a coverage rule consumes an entire block. Demand spanning a whole day is represented by separate AM and PM rules. Real process workloads and time zones would need more granular capacity data.
- One weekly off is required per complete Monday–Sunday week. Month-boundary weeks are not reconciled across months. Additional offs, holidays, leave and comp-offs are distinct statuses. No overtime, labour-law compliance or leave-balance calculations are assumed.
- Approved leave, comp-off and unavailability are mutually exclusive on a date; the event takes precedence over holiday/fixed off. A collision that leaves no weekly off is flagged for manual resolution.
- Process experience is inferred from existing permanent process assignments, not a certified skills matrix. Backup recommendations need human approval. All names, brands and holiday examples are fictional demo data.
- Publishing is a demo validity gate, not a role-based approval or notification system. Daily re-matching may move allocations when configurations change. It does not freeze individual assignments or optimize for stability; an approved leave removal restores working status unless a hard rule applies, so weekly offs may need manual adjustment.
- SQLite persistence is local. On a host with an ephemeral filesystem, data resets on restart/redeploy. Browser workspaces isolate demos but are not user accounts; use authenticated roles, audit logs, relational tables, persistent database and stronger resource limits in production.

## Tell Us How You Think

1. **How did you model employees, brands, processes, pods, and their relationships?** Separate ID-based entities, with a pod lead pointing to an employee, an employee belonging to a pod, and many-to-many employee assignments connecting employees to brand/process/block coverage rules. This separates client demand from employee supply. SQLite persists the workspace as JSON for a lightweight demo.
2. **How does the system generate a roster and determine whether it satisfies the required constraints?** The algorithm first enforces hard availability, then chooses weekly offs by estimating their effect on daily coverage. Maximum bipartite matching assigns eligible employees to required blocks without overlap. Validation checks all required staffing units and employee rules, reports shortfalls and prevents invalid publication.
3. **How did you handle single-resource and multi-employee brands?** Both use the same relationship model. A single-resource brand can have multiple processes but only its dedicated employee is eligible unless another allocation is approved. Multi-resource brands may share or split process responsibilities; matching finds the available eligible resources for each required block.
4. **What happens when an employee manages all processes for a brand but is unavailable on a required working day?** Their leave removes their capacity for that day. All affected requirements are re-evaluated; any uncovered ones are flagged individually with date, rule, staffing counts and reasons. Free employees with relevant process experience are suggested for date-specific backup approval.
5. **How does the system handle conflicting requirements or insufficient staffing?** Mandatory issues block publishing. A preferred weekly off can move to protect coverage, but a hard leave or fixed off cannot be overridden by a generated schedule. Matching prevents double booking; competing responsibilities appear as coverage gaps with an explanation. Where no backup exists the manager must resolve staffing or escalate the requirement.
6. **Which parts did you automate, and which did you leave under human control? Why?** Calendar expansion, weekly-off selection, daily matching, conflict detection, revalidation, backup suggestions and export are automated. Managers configure staffing rules, record approved leave, authorize backup allocation and publish, because client knowledge and employee fairness require accountable human judgment.
7. **If the company doubled its team and brand count, what would you change?** Move from workspace JSON to normalized PostgreSQL with indexes and transactions, precompute eligibility by day/block, cache repeated matching, revalidate affected dates only, add background jobs for larger optimization runs, and introduce authenticated role-based access. Benchmark performance before adding infrastructure.
8. **If you had one additional week, what would you improve first?** Introduce a CP-SAT monthly optimizer for joint coverage, weekly-off fairness, workload balance and cross-month constraints, plus an explicit skills matrix, regression tests for edge cases, audit history, and roster versioning. Prioritize correctness and reproducibility over more dashboard features.

## Test the demo

1. Generate December 2026. The seed has 1,387 of 1,429 required staffing units filled (97.1%), 42 mandatory issues and 11 preference exceptions. The intentional gaps demonstrate infeasible single-resource schedules rather than pretending the roster is valid.
2. Open Coverage and filter `Thread & Tide`. Its Customer Support operates 365 days; its ACC process closes Sundays and holidays. Compare 25 December.
3. In Availability, select Aarav Mehta (E01), 7 December 2026, Approved leave. Save. Two new gaps appear: CS AM and ACC PM. Mandatory issues increase from 42 to 44.
4. In Validation, filter 7 December. Approve an available CS backup such as Om Prasad, and an ACC backup such as Zoya Fernandes if still offered. Each update is revalidated. The other unresolved baseline issues remain visible. The publish button remains disabled while mandatory issues exist.
5. Open Monthly roster and switch between company, pod, brand, process and employee filters. Click a day to edit its status, and export a CSV.
6. Reset the workspace from Overview when you want a fresh demonstration.

### Automated tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The included tests cover seed distribution, client calendars, daily capacity, maximum matching, hard leave enforcement, incremental changes, backup suggestions, weekly offs, publish blocking and API workspace isolation. Browser verification is still required on the deployed application.

## Deployment

Push this folder's contents to a GitHub repository. On Render, create a Python Web Service from that repository (or use the supplied `render.yaml` blueprint). Set build command `pip install -r requirements.txt` and start command `uvicorn app:app --host 0.0.0.0 --port $PORT`. Health check: `/health`. Select a suitable hosting plan and Python 3.13 runtime if offered. Exact hosting menus, quotas and availability can change. If the free tier is available, its local filesystem may be ephemeral and it may sleep; this demo reseeds automatically for new workspaces. For durable production state, configure a persistent disk and set `ROSTER_DB` to a writable path on that disk or replace storage with a managed database. No API key is needed. `.env.example` lists optional environment variables; set these in the shell or hosting environment (the app does not auto-load `.env`).

After deploying, open the public URL in an incognito window, generate the demo, verify every view and record the demo video. Add your real application, repository and video links to the final submission. Do not commit private data or credentials.

## AI-assisted development disclosure

ChatGPT was used to help design and implement the initial application and automated tests. The candidate should run, review, understand and validate the code, and update this statement to accurately describe their own contributions and any further changes before submission. No runtime LLM/API is required.
