# Graph-Based Experimenters' Notebook

Capstone project, option B. Every experiment is a node in a directed acyclic graph and one readable
Markdown file. Plan a run, branch variations from it, fill in results later, and find any run again.

![The notebook with the demo data](docs/screenshot.png)

## Run it
Python 3.11 or later.

```
pip install -r requirements.txt
python tools/seed_demo.py notebook        # optional: demo data with invented numbers
python -m src.ui.app --folder notebook    # opens http://localhost:8080
```

## Test it
```
pytest                            # all tests, offline
python tools/design_audit.py      # do the design documents agree with each other?
python tools/mutation_check.py    # does a test fail when a guard is disabled?
```

## Search
| Type | Finds |
|---|---|
| `dropout` | the word in the title, notes, reason, or any name or value |
| `"early stopping"` | the exact phrase |
| `status:planned` | one status; separate several with commas |
| `lr<0.01` | a parameter or result; also `<=` `>` `>=` `=` `!=` |
| `param.lr<0.01`, `result.accuracy>=0.9` | only parameters, or only results |

Conditions are combined: a node must meet all of them.

## Where things are
| Path | Content |
|---|---|
| `design/` | Problem brief, use cases, CRC cards, UML (PlantUML), test plan, interview guide |
| `AGENTS.md` | Contract for coding agents |
| `src/domain/` | All rules, storage and search. Does not know the interface |
| `src/ui/` | NiceGUI page. Contains no rules |
| `tests/` | One or more tests for every `TC-xx` in the test plan |
| `docs/` | Rendered diagrams, design audit log, demo script, reflection |
| `examples/demo_notebook/` | What the stored files look like |

## Checkpoints
`M1` commit, `m2-design-freeze`, `m3-domain-verified`, `m4-final-submission`.
`git diff m2-design-freeze m3-domain-verified -- design/` is empty.

## Limits
One researcher uses one folder at a time. If a file is edited by hand while the app is open, click the
refresh icon before changing that node in the app, or the app's version replaces the edit.
