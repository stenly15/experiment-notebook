# 03 CRC cards

Seven core classes. `NodeStatus` is an enumeration, and the exceptions are listed at the end.

### ExperimentNode (Information Holder with behaviour)
| Responsibilities | Collaborators |
|---|---|
| Know its id, title, times, status, parameters, results, labels, notes, code version and parents | NodeStatus |
| Guard its own lifecycle: start, record results, complete, abandon, reopen | |
| Refuse changes to locked parameters and results | |
| Create a `PLANNED` child that inherits its parameters | |
| Say which parameters differ from another node | |

### ExperimentGraph (Structurer)
| Responsibilities | Collaborators |
|---|---|
| Hold all nodes and look them up by id | ExperimentNode |
| Add and remove parent links, and reject cycles | |
| Keep child links in step with parent links | |
| Issue ids that were never used | |
| Run a search over its nodes | GraphSearchEngine, SearchCriteria |

### SearchCriteria (Information Holder)
| Responsibilities | Collaborators |
|---|---|
| Hold the keywords, labels, statuses and property filters of one search | PropertyFilter, NodeStatus |
| Read a typed query, and reject a malformed one | |

### PropertyFilter (Information Holder)
| Responsibilities | Collaborators |
|---|---|
| Hold one condition on a parameter or result, such as `lr < 0.01` | |
| Decide whether a node meets it | ExperimentNode |

### GraphSearchEngine (Service)
| Responsibilities | Collaborators |
|---|---|
| Return the nodes that meet all criteria, in id order | SearchCriteria, ExperimentNode |

### NodeStorageRepository (Interfacer)
| Responsibilities | Collaborators |
|---|---|
| Write one node as one `.md` file, in one step | ExperimentNode |
| Read all files, rebuild the graph, and report files it had to skip | ExperimentGraph |
| Know which ids are already taken on disk | |

### NotebookService (Controller)
| Responsibilities | Collaborators |
|---|---|
| Offer one method per user action to the interface | ExperimentGraph, ExperimentNode |
| Save after every change, and return to the state on disk if saving fails | NodeStorageRepository |
| List planned experiments, oldest first | ExperimentGraph |

## Where the decisions sit
- State rules live in `ExperimentNode`, not in the service, so no caller can bypass them.
- Link rules live in `ExperimentGraph`, because a single node cannot see a cycle.
- `git_link` reads the current commit. It is a helper function, not a class: the service receives it like
  the clock, so the domain works without Git and tests need no repository.
- `NotebookService` only coordinates. If a rule shows up there, it is in the wrong class.

## Exceptions
All derive from `NotebookError`: `ValidationError`, `NodeNotFoundError`, `InvalidTransitionError`,
`MissingResultsError`, `MissingReasonError`, `ParametersLockedError`, `ResultsLockedError`,
`CycleDetectedError`, `InvalidQueryError`, `StorageError`.
