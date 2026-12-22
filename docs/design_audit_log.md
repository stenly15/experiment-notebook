# Design audit log (before `m2-design-freeze`)

**How it was run.** `tools/design_audit.py` compares the documents in `design/` with each other,
and each diagram was then read against the use cases. The first draft is commit
"Phase 2: first draft of UML diagrams"; the tool reported the 12 mismatches below on that draft.

| # | Mismatch found | Fix |
|---|---|---|
| 1, 7 | The sequence and state diagrams call `complete(at)`; the class diagram had `complete()` | Class diagram: `complete(at: datetime)`. The node must not read the clock itself, or tests could not control the time |
| 2 | UC-05 calls `would_create_cycle()`, which no class had | Added to `ExperimentGraph` |
| 3 | `NotebookService.get_node()` was in no sequence | Added to UC-02, where the interface compares child and parent |
| 4, 5 | `edit_plan()` and `edit_notes()` were in no sequence | UC-01 now draws alternative 2a |
| 6 | `unlink_parent()` was in no sequence | UC-05 now draws alternative 1a |
| 8 | UC-01 lists `ParametersLockedError`; not drawn | Added guard branch |
| 9 | UC-02 lists `ValidationError`; not drawn | Added guard branch |
| 10, 11 | UC-03 lists `InvalidTransitionError` and `ResultsLockedError`; not drawn | Added guard branches |
| 12 | UC-05 lists `NodeNotFoundError`; not drawn | Added guard branch |

Found by reading, not by the tool:

| Problem | Fix |
|---|---|
| The interface would have to compare `status` itself to decide whether a form is editable, which is a business rule in the wrong layer | Added `can_edit_plan` and `can_record_results` to `ExperimentNode` |
| UC-05 did not say what happens when a link that does not exist is removed, or when the parent's file is missing | Specified in UC-05 and TC-20 |
| UC-06 reported missing parents in the text but not in the sequence | Added to the sequence |

## OpenCode PLAN mode

The handout asks for this audit in OpenCode PLAN mode. **That run has not been done yet.** To do it,
open this repository in OpenCode, switch to PLAN and use:

> Read @AGENTS.md and every file in @design/. Do not write code. List every mismatch between the use
> cases, CRC cards, class, state and sequence diagrams and the test plan: names, parameters, guards,
> exceptions and missing flows. For each one, name the files and the smallest fix.

| Finding | Accepted? | Commit |
|---|---|---|
| | | |
