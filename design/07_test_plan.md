# 07 Test plan

Tests run offline with `pytest`. Files go to `tmp_path`, and the clock is a stub. Every row has
at least one test whose name starts with its id, for example `test_tc14_...`.

| TC | Covers | Given / when | Expected |
|---|---|---|---|
| TC-01 | UC-01, INV-8 | Plan a new experiment | `PLANNED` node with a new id and creation time; `<id>.md` exists |
| TC-02 | UC-01 2a | Edit title and parameters while `PLANNED` | Saved and still there after reload |
| TC-03 | UC-01 1x | Blank title, or unusable parameter name | `ValidationError`, no file written |
| TC-04 | UC-01 2x, INV-3 | Edit the plan in each other state | `ParametersLockedError`, parameters unchanged |
| TC-05 | INV-3, INV-4 | Change the returned `parameters` or `results` directly | The node is not affected |
| TC-06 | UC-01 3x, P-3 | Writing the file fails | `StorageError`; memory equals disk; the old file is whole |
| TC-07 | INV-8, P-4 | Plan a node when an unreadable file already uses the next id | A higher id is used; the unreadable file is untouched |
| TC-08 | UC-02, INV-7 | Branch with one changed parameter | `PLANNED` child inherits the rest; the parent is unchanged; the difference lists only that parameter |
| TC-09 | UC-02 | Branch from each of the four states | Always allowed |
| TC-10 | UC-02 1x 2x | Unknown parent, or blank title | `NodeNotFoundError` / `ValidationError`, no child |
| TC-11 | UC-03, INV-5 | Start, record, complete | `COMPLETED`, `executed_at` set |
| TC-12 | UC-03 1x, UC-04 1y | Every transition the state diagram does not draw | `InvalidTransitionError`, state unchanged |
| TC-13 | UC-03 2x, INV-4 | Record results outside `IN_PROGRESS` | `ResultsLockedError` |
| TC-14 | UC-03 3x, INV-2 | Complete with no results | `MissingResultsError`, still `IN_PROGRESS` |
| TC-15 | UC-04, INV-5 | Abandon from `PLANNED` and `IN_PROGRESS` | `ABANDONED`, reason stored, partial results kept |
| TC-16 | UC-04 1x, INV-6 | Abandon with a blank reason | `MissingReasonError`, state unchanged |
| TC-17 | UC-05 | Link a second parent | Parent and child both know the link, also after reload |
| TC-18 | UC-05 2x, INV-1 | Link that closes a direct, indirect or self cycle | `CycleDetectedError`, graph unchanged |
| TC-19 | UC-05 1a | Remove a link | Gone on both sides, also after reload |
| TC-20 | UC-05 2y | Link an unknown node; remove a link that does not exist | `NodeNotFoundError`; a link to a missing parent file can be removed |
| TC-21 | P-1, P-2 | Save and reload a graph with nodes in all four states | Every field and edge is equal |
| TC-22 | P-1, P-2 | Read a saved file as text | YAML frontmatter plus Markdown body; no child ids stored |
| TC-23 | P-1 | Notes with `---` lines, Unicode and blank lines | Come back unchanged |
| TC-24 | UC-06 1x, P-4 | Broken YAML, broken invariant, wrong file name, cycle in the files | File skipped, reported and untouched; the others load |
| TC-25 | UC-06 1y | Parent file is missing | Node loads, issue reported, reference kept after the next save |
| TC-26 | UC-06 | List planned experiments | Only `PLANNED`, oldest first |
| TC-27 | UC-06 | Search by keyword, status, parameter range, result threshold and a mix | Only nodes that meet all conditions |
| TC-28 | UC-06 3x | Malformed queries | `InvalidQueryError` |
| TC-29 | UC-01 2a | Edit notes in each state | Always allowed |
| TC-30 | UML | Compare `04_class_diagram.puml` with `src/domain` | Same classes, methods, parameters and attributes |
| TC-31 | Decoupling | Inspect the imports and assignments in `src/ui` | No file access, no change to a node except through the service |
| TC-32 | UI | Mermaid text for a graph with awkward titles | Every node, edge and status class is present; titles are escaped |
| TC-33 | P-5 | A file with a Python object tag in its YAML | Skipped and reported; nothing is executed |
| TC-34 | UC-04 2a, INV-5 | Abandon a planned and a started run, then reopen each | Back in the state it came from, also after a reload; results kept; the old reason is in the notes |
| TC-35 | UC-04 2x, INV-3 | Reopen a node that is not abandoned; reopen a started run and edit its plan | `InvalidTransitionError`; `ParametersLockedError` |
| TC-36 | UC-01 1x, INV-9 | Edit labels in each state; use a label with a space | Saved without duplicates; `ValidationError`, labels unchanged |
| TC-37 | UC-06 | Search with `label:` and with a label as a plain word | Only runs with that label |
| TC-38 | UC-03, INV-10 | Start a run while a code folder is linked | The current commit is stored, and later commits do not change it |
| TC-39 | UC-03 1y | Start a run when the linked folder is not a Git repository | `StorageError`, the node stays `PLANNED` |
| TC-40 | P-4 | Open an abandoned run saved before `abandoned_from` existed | It loads; reopening returns it to `IN_PROGRESS`, so its parameters stay locked |
| TC-41 | Q-2 | Start the app with and without the network option | It listens only on this computer unless the option is given |

## Manual checks
| ID | Covers | Check |
|---|---|---|
| M-01 | Q-1 | On a 390 px wide screen: plan, branch, start, complete, abandon, reopen, label and search. Nothing is cut off, and the page does not scroll sideways |

**Mutation check for the demo:** comment out any one guard in `src/domain`, run `pytest`, and at
least one test fails. The table of guards and tests is in `docs/demo_script.md`.
