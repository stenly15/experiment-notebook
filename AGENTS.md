# AGENTS.md: contract for any coding agent in this repository

## Read first
`design/01`–`design/07` are the specification. If code and design disagree, stop and report the
mismatch. Do not change the design to match the code without a separate commit that says why.

## Stack
- Python 3.11 or later, `pyyaml`, `nicegui`, `pytest`. No other runtime dependency.

## Layout
- `src/domain/`: all rules. Must not import `nicegui` or anything from `src/ui`.
- `src/ui/`: NiceGUI only. Talks to `NotebookService` and nothing else. Reads node properties,
  never assigns them, never opens a file, never imports `yaml`.
- `tests/`: offline, `tmp_path` only, stub clock.

## Domain rules
- Implement exactly the classes, methods, parameter names and attributes in
  `design/04_class_diagram.puml`. Private helpers start with `_`. No public addition without a
  design commit first.
- State guards live in `ExperimentNode`, link guards in `ExperimentGraph`. A guard fails by
  raising the exception named in the design, before anything changes.
- Public methods that serve a use case name it in the docstring (`UC-xx`).
- No sentinel return values for errors. Every domain error derives from `NotebookError`.

## Persistence
- One `.md` file per node: YAML frontmatter plus Markdown body. `yaml.safe_load` and
  `yaml.safe_dump` only. No regular expressions to parse the frontmatter.
- Store `parent_ids`, never `child_ids`.

## Tests
- Every `TC-xx` row in `design/07_test_plan.md` has a test named `test_tcxx_...`.
- Run `python tools/design_audit.py` and `pytest` before every commit.

## Checkpoints
`M1` commit, then tags `m2-design-freeze`, `m3-domain-verified`, `m4-final-submission`. No file in
`src/` before `m2-design-freeze`. The interview changed the design once more: tag
`m2b-interview-update`, again before the code.
