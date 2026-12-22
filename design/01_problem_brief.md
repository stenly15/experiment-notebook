# 01 Problem brief: Graph-Based Experimenters' Notebook

## Problem
Empirical researchers work iteratively: one baseline run branches into several parameter
variations, and the good ones branch again. A linear notebook hides that lineage, so it
becomes hard to say which change caused which result. Runs that were planned but never
executed leave no trace and are forgotten.

## Goal
A notebook in which every experiment is a node in a directed acyclic graph (DAG). The
researcher can plan a run, branch from it, fill in the results later, see the whole graph,
and find any run by text, status, parameter or result. Each node is one plain `.md` file.

## Stakeholders
- **Researcher** (primary actor): plans, runs, branches and searches experiments.
- **Reader of the files** (secondary): a colleague or supervisor who opens the `.md` files
  or the Git repository without the app.

## In scope
1. Plan, edit, branch, start, complete and abandon experiments.
2. Link extra parents to an experiment, and remove a wrong link.
3. One Markdown file with YAML frontmatter per experiment, reloaded on start.
4. Search by keyword, status, parameter and result; a list of planned runs, oldest first.
5. A NiceGUI interface with a Mermaid graph coloured by status.

## Out of scope
Running the experiments, storing artefacts (models, plots), several users at the same time,
accounts, and deleting nodes (a run that is given up is abandoned, not erased).

## Domain invariants
| ID | Invariant |
|---|---|
| INV-1 | The graph has no cycles. A link that would close one is rejected. |
| INV-2 | A node cannot become `COMPLETED` unless it has at least one recorded result. |
| INV-3 | Parameters can change only while the node is `PLANNED`. New parameters need a new child node. |
| INV-4 | Results can be recorded only while the node is `IN_PROGRESS`. A `PLANNED` node has no results. |
| INV-5 | `COMPLETED` and `ABANDONED` are final. The completion time `executed_at` is set once. |
| INV-6 | A node can be abandoned only with a written reason. |
| INV-7 | A branched child starts as `PLANNED`, inherits its parent's parameters, and has no results. |
| INV-8 | Node ids are unique and never reused, even when a file cannot be read. |

## Persistence rules
| ID | Rule |
|---|---|
| P-1 | One node = one file, `<node_id>.md`: YAML frontmatter for properties, Markdown body for notes. |
| P-2 | Only `parent_ids` is stored. Child links are rebuilt on load, so the two can never disagree. |
| P-3 | Every change is written immediately. A file is replaced in one step, so a crash cannot leave half a file. |
| P-4 | A file that cannot be read, or that breaks an invariant, is reported and left untouched. The other files still load. |
| P-5 | Reading uses PyYAML `safe_load` only. |

## Assumptions to confirm in the interview
| ID | Assumption |
|---|---|
| A1 | Parameters are frozen as soon as a run starts. This is stricter than the project handout, which freezes them at `COMPLETED`; otherwise a result could be attached to parameters that did not produce it. |
| A2 | Results are frozen at completion. Notes stay editable at all times, because insight often comes later. |
| A3 | Abandoned runs stay visible and need a reason. |
| A4 | A branch may start from a node in any state. |
| A5 | A node may have more than one parent (a DAG, not only a tree). |
| A6 | "Forgotten" plans are best shown as a list ordered by age. |
| A7 | One search bar that combines text, status and property conditions is enough. |
| A8 | One researcher uses one folder at a time. Files may be edited by hand while the app is closed. |
