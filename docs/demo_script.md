# Demo script (about 10 minutes)

## Before the demo
```
pip install -r requirements.txt
python tools/seed_demo.py notebook
python -m src.ui.app --folder notebook
```
The page opens at http://localhost:8080. To start again, delete the `notebook` folder and repeat.

## Walkthrough
| Step | Use case | Do this | What to show |
|---|---|---|---|
| 1 | UC-06 | Look at the page | Colour shows status, each arrow shows the parameter that changed, and the left list shows the oldest plan first ("Larger batch") |
| 2 | UC-06 | Search `learning_rate<0.05 accuracy>=0.88` | Only `exp-005` is found; the rest fades |
| 3 | UC-06 3x | Search `status:done`, then clear the box | The message lists the valid statuses; the graph stays |
| 4 | UC-01 1x | "Plan experiment", leave the title empty, confirm | Error, and the dialog stays open |
| 5 | UC-01 | Title `Label smoothing`, parameter `smoothing = 0.1`, confirm | `exp-008` appears as planned |
| 6 | UC-03 3x | Select `exp-006`, click "Complete" | Error: a result is needed |
| 7 | UC-03 | Type `accuracy = 0.883` under Results, click "Complete" | The node turns green and the fields lock |
| 8 | UC-02 | Select `exp-001`, "Branch experiment", title `Momentum`, change `momentum = 0.9` | `exp-009` inherits the rest; the parent is unchanged |
| 9 | UC-05 2x | Select `exp-001`, add the parent `exp-007`, "Link" | Error: the link would close a cycle |
| 10 | UC-05 | Select `exp-008`, add the parent `exp-005`, "Link", then remove the link | The arrow appears and disappears |
| 11 | UC-04 1x | Select `exp-002`, "Abandon", leave the reason empty, confirm | Error: say why |
| 12 | UC-04 | Reason `GPU memory too small`, confirm | Grey, still in the graph, gone from the list of plans |
| 12b | UC-04 2a | Click "Reopen" on the same run | It is planned again, and the old reason is in the notes. Prof. Loke asked for this |
| 12c | UC-06 | Search `label:best`, then clear the box | Only `exp-005` is found |
| 13 | UC-01 2x | Open the page in a second tab and select `exp-008` in both. "Start" in tab 1. In tab 2, change a parameter and "Save" | Error: the plan is locked. The rule holds even when a tab is out of date |
| 14 | P-1 | Open `notebook/exp-006.md` in a text editor | Readable frontmatter and notes, no child ids |
| 15 | P-4 | Copy `exp-006.md` to `exp-020.md`, click the refresh icon | The bad file is reported on the left and the others load. Delete the copy afterwards |
| 16 | P-2 | Stop the app with Ctrl+C and start it again | The same graph |

## Mutation check
The instructor may ask you to comment out one guard. For the cycle guard, open
`src/domain/graph.py` and, in `add_link`, change `if self.would_create_cycle(parent_id, child_id):`
to `if False:`. Run `pytest`: TC-18 fails. Undo with `git checkout src/domain/graph.py`.

`python tools/mutation_check.py` does this for every guard, in a temporary copy:

| Guard | Where | Test that fails |
|---|---|---|
| INV-1 no cycle | `ExperimentGraph.add_link`, `add_node` | TC-18, TC-24 |
| INV-2 a result before completing | `ExperimentNode.complete`, `restore` | TC-14, TC-24 |
| INV-3 parameters locked | `ExperimentNode.edit_plan` | TC-04 |
| INV-4 results only in progress | `ExperimentNode.record_results` | TC-13 |
| INV-5 legal transitions | `ExperimentNode._require_transition` | TC-12 |
| INV-5 reopen only an abandoned run, to its earlier state | `ExperimentNode.reopen` | TC-34, TC-35 |
| INV-6 reason to abandon | `ExperimentNode.abandon` | TC-16 |
| INV-7 child inherits | `ExperimentNode.branch_child` | TC-08 |
| INV-8 ids not reused | `ExperimentGraph.next_id` | TC-07 |
| INV-9 a label is one word | `clean_labels` | TC-36 |
| INV-10 code version stored | `ExperimentNode.start` | TC-38 |

## Extra demos for the interview changes
- **Git:** start the app with `--code .` (this repository). Start a planned run: the inspector shows the
  current commit next to "Code".
- **Phone:** start the app with `--network` and open `http://<your computer's address>:8080` on a phone in
  the same Wi-Fi. Some campus networks block this; a phone hotspot usually works. Without a phone, make
  the browser window narrow.

## Questions you may be asked
- **What did the interview change?** Abandoned runs can be reopened, runs have labels, each run stores its Git commit, and the page works on a phone. See `design/00_interview_guide.md`.
- **Why does a reopened run not go back to planned every time?** It returns to the state it came from. A run that had started keeps its locked parameters.
- **Why is the cycle check in the graph and not in the node?** A node knows only its direct links. A cycle is visible only from the whole graph.
- **Why store `parent_ids` but not `child_ids`?** Storing both would allow two files to disagree. The child links are rebuilt on load.
- **Why lock parameters at the start and not at completion, as the handout says?** Otherwise a result could be filed under parameters that did not produce it. The stakeholder confirmed it: parameters "never change" after the start.
- **Why can the interface not break a rule?** The properties are read-only copies, and every change goes through `NotebookService` to a guard in the domain. TC-31 checks the interface code.
- **How is a crash during saving handled?** The file is written under a temporary name and then swapped in, so the old or the new file is there, never half of one (TC-06).
