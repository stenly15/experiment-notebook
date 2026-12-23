# 02 Use cases

The primary actor is always the **Researcher**. The precondition for all use cases except
UC-06 is that the notebook is open.

## UC-01 Plan an experiment
- **Goal:** record a run before doing it.
- **Main flow**
  1. The researcher gives a title, parameters and optional notes.
  2. The system creates a `PLANNED` node with a new id and the creation time.
  3. The system saves the node as `<node_id>.md` and shows it in the graph.
- **Alternative 2a, edit the plan:** while the node is `PLANNED`, the researcher changes the title or parameters; the system saves them. Notes and labels can be edited in any state.
- **Exceptions**
  - 1x. Empty title, unusable parameter name, or a label of more than one word: `ValidationError`, nothing is saved.
  - 2x. Editing title or parameters when the node is not `PLANNED`: `ParametersLockedError`; the researcher uses UC-02 instead.
  - 3x. The file cannot be written: `StorageError`; the notebook goes back to what is on disk.
- **Postcondition:** the plan exists on disk. Invariants: INV-3, INV-8, INV-9.

## UC-02 Branch an experiment
- **Goal:** try a variation without losing the original.
- **Main flow**
  1. The researcher selects a node and chooses "Branch experiment".
  2. The researcher gives a title and only the parameters that differ.
  3. The system creates a `PLANNED` child with the parent's parameters plus the changes.
  4. The system saves the child and shows it linked under the parent, with the parameters that changed.
- **Exceptions**
  - 1x. The parent does not exist: `NodeNotFoundError`.
  - 2x. Empty title or unusable parameter name: `ValidationError`, no child is created.
- **Postcondition:** the parent is unchanged. Invariants: INV-7, INV-8.

## UC-03 Run and complete an experiment
- **Goal:** fill in the results of a planned run.
- **Main flow**
  1. The researcher starts the run; the node becomes `IN_PROGRESS` and its parameters lock. If a code folder is linked, the system stores its current Git commit with the run.
  2. The researcher records one or more results, possibly in several sittings.
  3. The researcher completes the run; the node becomes `COMPLETED` and `executed_at` is set.
- **Exceptions**
  - 1x. The node is not `PLANNED`: `InvalidTransitionError`.
  - 1y. Git cannot read the linked code folder: `StorageError`; the node stays `PLANNED`.
  - 2x. Recording results when the node is not `IN_PROGRESS`: `ResultsLockedError`.
  - 3x. Completing without any result: `MissingResultsError`; the node stays `IN_PROGRESS`.
- **Postcondition:** results and time are frozen. Invariants: INV-2, INV-3, INV-4, INV-5, INV-10.

## UC-04 Abandon or reopen an experiment
- **Goal:** close a run that will not be finished, remember why, and be able to change that decision.
- **Main flow**
  1. The researcher chooses "Abandon" on a `PLANNED` or `IN_PROGRESS` node and gives a reason.
  2. The system sets the node to `ABANDONED`, stores the reason and keeps any partial results.
- **Alternative 2a, reopen:** the researcher chooses "Reopen" on an `ABANDONED` node. The system returns it to the state it was abandoned from and moves the old reason into the notes. A run that had started keeps its locked parameters.
- **Exceptions**
  - 1x. Empty reason: `MissingReasonError`; the state does not change.
  - 1y. Abandoning a node that is already `COMPLETED` or `ABANDONED`: `InvalidTransitionError`.
  - 2x. Reopening a node that is not `ABANDONED`: `InvalidTransitionError`.
- **Postcondition:** the node stays visible in the graph. Invariants: INV-5, INV-6.

## UC-05 Link experiments
- **Goal:** show that a run builds on more than one earlier run.
- **Main flow**
  1. The researcher selects a node and picks another node as an additional parent.
  2. The system checks that the link closes no cycle, adds it and saves the child node.
- **Alternative 1a, remove a link:** the researcher picks an existing parent; the system removes the link and saves. This also works for a parent whose file is missing.
- **Exceptions**
  - 2x. The link would close a cycle, or links a node to itself: `CycleDetectedError`; the graph does not change.
  - 2y. Either node does not exist, or the link to remove does not exist: `NodeNotFoundError`.
- **Postcondition:** the graph is still acyclic. Invariant: INV-1.

## UC-06 Open the notebook and find experiments
- **Goal:** get back to any run, including the forgotten ones.
- **Main flow**
  1. The researcher opens the notebook; the system reads every `.md` file and rebuilds the graph.
  2. The system lists the `PLANNED` nodes, oldest first.
  3. The researcher types a query such as `label:best status:completed lr<0.01 result.accuracy>=0.9 dropout`.
  4. The system highlights the nodes that meet all conditions.
- **Exceptions**
  - 1x. A file is unreadable, breaks an invariant or is part of a cycle: it is skipped, reported and left untouched.
  - 1y. A file names a parent that is not loaded: the node loads, the missing parent is reported, and the reference is kept.
  - 3x. The query is malformed (for example `status:done`): `InvalidQueryError`, and the last valid result stays on screen.
- **Postcondition:** nothing on disk has changed. Invariants: INV-1, INV-8.
