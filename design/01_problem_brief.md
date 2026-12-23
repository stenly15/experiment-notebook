# 01 Problem brief: Graph-Based Experimenters' Notebook

## Problem
Empirical researchers work iteratively: one baseline run branches into several parameter
variations, and the good ones branch again. A linear notebook hides that lineage, so it
becomes hard to say which change caused which result. Runs that were planned but never
executed leave no trace and are forgotten. The stakeholder, Prof. Loke, keeps track of his runs manually today.

## Goal
A notebook in which every experiment is a node in a directed acyclic graph (DAG). The
researcher can plan a run, branch from it, fill in the results later, see the whole graph,
and find any run by text, status, parameter or result. Each node is one plain `.md` file.

## Stakeholders
- **Researcher** (primary actor): plans, runs, branches and searches experiments.
- **Reader of the files** (secondary): a colleague or supervisor who opens the `.md` files
  or the Git repository without the app.

## In scope
1. Plan, edit, label, branch, start, complete, abandon and reopen experiments.
2. Link extra parents to an experiment, and remove a wrong link.
3. One Markdown file with YAML frontmatter per experiment, reloaded on start.
4. Search by keyword, label, status, parameter and result; a list of planned runs, oldest first.
5. A NiceGUI interface with a Mermaid graph coloured by status, for desktop and phone.
6. The Git commit of the research code, stored with each run when it starts.

## Out of scope
Running the experiments, creating experiments from an existing Git history, storing artefacts (models, plots), several users at the same time,
accounts, and deleting nodes (a run that is given up is abandoned, not erased).

## Domain invariants
| ID | Invariant |
|---|---|
| INV-1 | The graph has no cycles. A link that would close one is rejected. |
| INV-2 | A node cannot become `COMPLETED` unless it has at least one recorded result. |
| INV-3 | Parameters can change only while the node is `PLANNED`. New parameters need a new child node. |
| INV-4 | Results can be recorded only while the node is `IN_PROGRESS`. A `PLANNED` node has no results. |
| INV-5 | `COMPLETED` is final, and its time `executed_at` is set once. An `ABANDONED` node can only go back to the state it was abandoned from. |
| INV-6 | A node can be abandoned only with a written reason. |
| INV-7 | A branched child starts as `PLANNED`, inherits its parent's parameters, and has no results. |
| INV-8 | Node ids are unique and never reused, even when a file cannot be read. |
| INV-9 | A label is one word, so that `label:` can always find it. Labels can change in any state. |
| INV-10 | The code version is stored when a run starts and never changes. |

## Persistence rules
| ID | Rule |
|---|---|
| P-1 | One node = one file, `<node_id>.md`: YAML frontmatter for properties, Markdown body for notes. |
| P-2 | Only `parent_ids` is stored. Child links are rebuilt on load, so the two can never disagree. |
| P-3 | Every change is written immediately. A file is replaced in one step, so a crash cannot leave half a file. |
| P-4 | A file that cannot be read, or that breaks an invariant, is reported and left untouched. The other files still load. |
| P-5 | Reading uses PyYAML `safe_load` only. |

## Quality requirements
| ID | Requirement |
|---|---|
| Q-1 | Every action works on a phone screen (390 px wide) and on a desktop screen. |
| Q-2 | The app listens only on the researcher's own computer, unless they open it to the local network on purpose. It has no password, so this is for trusted networks only. |

## Assumptions
These were written before the interview. The result of each is in `00_interview_guide.md`.

| ID | Assumption |
|---|---|
| A1 | Parameters are frozen as soon as a run starts. This is stricter than the project handout, which freezes them at `COMPLETED`; otherwise a result could be attached to parameters that did not produce it. |
| A2 | Results are frozen at completion. Notes stay editable at all times, because insight often comes later. |
| A3 | Abandoned runs stay visible and need a reason. (After the interview: they can also be reopened.) |
| A4 | A branch may start from a node in any state. |
| A5 | A node may have more than one parent (a DAG, not only a tree). |
| A6 | "Forgotten" plans are best shown as a list ordered by age. |
| A7 | One search bar that combines text, status and property conditions is enough. (After the interview: labels too.) |
| A8 | One researcher uses one folder at a time, on a computer or a phone. Files may be edited by hand while the app is closed. |
