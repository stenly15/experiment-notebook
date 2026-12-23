"""The notebook page: search bar, list of plans, experiment graph and inspector.

Run with: python -m src.ui.app --folder notebook
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path

from nicegui import ui

from src.domain import (
    ExperimentNode,
    InvalidQueryError,
    NodeStatus,
    NodeStorageRepository,
    NotebookError,
    NotebookService,
    format_scalar,
    read_code_version,
)
from src.ui.forms import from_text, to_labels, to_text
from src.ui.mermaid_view import STATUS_STYLE, label, mermaid_ids, to_mermaid

STYLE = """
body { background: #f3f5f8; color: #1c2733; }
.panel { background: #fff; border: 1px solid #d9dfe7; border-radius: 6px; }
.heading { font-size: 13px; font-weight: 600; color: #41506a; }
.quiet { font-size: 13px; color: #5d6b80; }
.row-link { cursor: pointer; border-radius: 4px; padding: 6px 8px; width: 100%; }
.row-link:hover, .row-link:focus-visible { background: #eef2f8; }
.mono textarea { font-family: ui-monospace, Consolas, Menlo, monospace; font-size: 13px; }
.panel .q-btn, .panel .q-field, .panel .nicegui-grid { flex-shrink: 0; }
.nicegui-content { padding: 0; gap: 0; }
.app-bar { flex-wrap: nowrap; }
.workspace { flex-wrap: nowrap; align-items: stretch; height: calc(100vh - 66px); }
.side { width: 250px; flex: none; }
.graph { min-width: 0; flex-grow: 1; }
.inspector { width: 400px; flex: none; }
/* Phone (Q-1): one column, the search bar on its own line, larger targets for a finger. */
@media (max-width: 900px) {
  .app-bar { flex-wrap: wrap; }
  .app-title { flex-grow: 1; }
  .search { order: 1; width: 100%; }
  .workspace { flex-direction: column; height: auto; }
  .side, .graph, .inspector { width: 100%; }
  .side { max-height: 40vh; }
  .graph { max-height: 70vh; }
  .q-btn { min-height: 40px; }
  .q-field input, .q-field textarea { font-size: 16px; }
}
"""
SEARCH_HELP = 'label:best   status:planned   lr<0.01   accuracy>=0.9   "early stopping"'


class NotebookPage:
    """One browser tab. Keeps only what is on screen; the notebook itself is in the service."""

    def __init__(self, service: NotebookService) -> None:
        self.service = service
        self.selected: str | None = None
        self.matches: list[str] | None = None
        self.forms: list[Callable[[], None]] = []
        self.build()

    def build(self) -> None:
        ui.add_css(STYLE)
        # Outside the inspector: a refresh of the inspector must not close a dialog with typed text.
        self.dialog_area = ui.element("div")
        with ui.row().classes(
            "app-bar w-full items-center gap-4 px-4 py-3 bg-white border-b border-slate-200"
        ):
            ui.label("Experiment notebook").classes(
                "app-title text-lg font-semibold whitespace-nowrap"
            )
            self.search_box = (
                ui.input(placeholder=SEARCH_HELP, on_change=lambda e: self.search(e.value))
                .props('outlined dense clearable debounce=250 aria-label="Search experiments"')
                .classes("search grow")
                .without_auto_validation()  # the service checks the query, see `search`
            )
            ui.button("Plan experiment", icon="add", on_click=self.plan_dialog).props(
                "unelevated no-caps color=blue-8"
            ).classes("whitespace-nowrap")
            ui.button(icon="refresh", on_click=self.reload).props(
                'flat round dense aria-label="Read the files again"'
            ).tooltip("Read the files again")
        with ui.row().classes("workspace w-full gap-3 p-3"):
            with ui.column().classes("panel side p-3 gap-1 overflow-auto flex-nowrap"):
                self.sidebar()
            with ui.column().classes("panel graph p-3 gap-2 overflow-auto flex-nowrap"):
                self.graph()
            with ui.column().classes("panel inspector p-4 gap-3 overflow-auto flex-nowrap"):
                self.inspector()

    # What every action goes through

    def run(self, action: Callable[[], object], done: str = "") -> bool:
        """Save open forms, do the action, and show a domain error instead of crashing."""
        try:
            for save_form in self.forms:
                save_form()
        except NotebookError as error:
            ui.notify(str(error), type="negative", position="bottom")
            return False
        try:
            action()
        except NotebookError as error:
            ui.notify(str(error), type="negative", position="bottom")
            self.refresh()
            return False
        if done:
            ui.notify(done, type="positive", position="bottom")
        self.refresh()
        return True

    def refresh(self) -> None:
        if self.matches is not None:
            self.matches = [n.node_id for n in self.service.search(self.search_box.value or "")]
        if self.selected not in {n.node_id for n in self.service.nodes}:
            self.selected = None
        self.sidebar.refresh()
        self.graph.refresh()
        self.inspector.refresh()

    def select(self, node_id: str) -> None:
        if self.run(lambda: setattr(self, "selected", node_id)):
            # On a phone the inspector is below the graph, so bring it into view.
            ui.run_javascript(
                "if (window.innerWidth <= 900) setTimeout(() => document.querySelector("
                "'.inspector').scrollIntoView({behavior: 'smooth'}), 100)"
            )

    def reload(self) -> None:
        self.run(self.service.open, "Files read again")

    def search(self, query: str | None) -> None:
        try:
            found = self.service.search(query or "")
        except InvalidQueryError as error:
            self.search_box.error = str(error)
            return
        self.search_box.error = None
        self.matches = [n.node_id for n in found] if (query or "").strip() else None
        self.sidebar.refresh()
        self.graph.refresh()

    # Left: search result, forgotten plans, file problems

    @ui.refreshable_method
    def sidebar(self) -> None:
        if self.matches is not None:
            ui.label(f"Found: {len(self.matches)}").classes("heading")
            for node_id in self.matches:
                self.node_row(self.service.get_node(node_id))
            ui.separator().classes("my-2")
        backlog = self.service.planned_backlog()
        ui.label("Planned, oldest first").classes("heading")
        if not backlog:
            ui.label("No open plans.").classes("quiet")
        for node in backlog:
            self.node_row(node, f"since {node.created_at:%d %b %Y}")
        if self.service.load_issues:
            ui.separator().classes("my-2")
            ui.label("Files that need attention").classes("heading text-red-8")
            for issue in self.service.load_issues:
                ui.label(issue).classes("quiet break-words")

    def node_row(self, node: ExperimentNode, detail: str = "") -> None:
        row = ui.column().classes("row-link gap-0").props("tabindex=0 role=button")
        row.on("click", lambda: self.select(node.node_id))
        row.on("keydown.enter", lambda: self.select(node.node_id))
        with row:
            ui.label(node.title).classes("text-sm font-medium")
            ui.label(f"{node.node_id}, {detail or label(node.status)}").classes("quiet")

    # Middle: the graph

    @ui.refreshable_method
    def graph(self) -> None:
        nodes = self.service.nodes
        with ui.row().classes("gap-4 items-center"):
            for status, (fill, stroke, _) in STATUS_STYLE.items():
                line = "dashed" if status is NodeStatus.PLANNED else "solid"
                with ui.row().classes("gap-1 items-center no-wrap"):
                    ui.element("span").style(
                        f"width:14px;height:14px;background:{fill};border:1.5px {line} {stroke}"
                    )
                    ui.label(label(status)).classes("quiet")
        if not nodes:
            with ui.column().classes("m-auto items-center gap-1"):
                ui.label("No experiments yet").classes("text-base font-medium")
                ui.label("Plan your baseline first, then branch variations from it.").classes("quiet")
            return
        node_ids = {short: node_id for node_id, short in mermaid_ids(nodes).items()}
        ui.mermaid(
            to_mermaid(nodes, self.matches, self.selected),
            config={"theme": "neutral", "flowchart": {"useMaxWidth": False, "htmlLabels": True}},
            on_node_click=lambda e: self.select(node_ids[e.node_id]),
        ).classes("mx-auto")

    # Right: the inspector

    @ui.refreshable_method
    def inspector(self) -> None:
        self.forms = []
        if self.selected is None:
            ui.label("Select an experiment in the graph to see it here.").classes("quiet")
            return
        node = self.service.get_node(self.selected)
        fill, stroke, _ = STATUS_STYLE[node.status]
        with ui.row().classes("w-full items-center justify-between"):
            ui.label(node.node_id).classes("quiet")
            ui.label(label(node.status)).style(
                f"background:{fill};border:1px solid {stroke};border-radius:4px;padding:1px 8px;"
                "font-size:13px"
            ).mark("status")
        self.actions(node)
        self.plan_section(node)
        self.results_section(node)
        self.notes_section(node)
        self.links_section(node)

    def actions(self, node: ExperimentNode) -> None:
        node_id = node.node_id
        with ui.row().classes("gap-2"):
            if node.can_transition_to(NodeStatus.IN_PROGRESS):
                ui.button(
                    "Start", on_click=lambda: self.run(lambda: self.service.start(node_id), "Started")
                ).props("unelevated no-caps dense color=blue-8 padding='4px 12px'")
            if node.can_transition_to(NodeStatus.COMPLETED):
                ui.button(
                    "Complete",
                    on_click=lambda: self.run(lambda: self.service.complete(node_id), "Completed"),
                ).props("unelevated no-caps dense color=blue-8 padding='4px 12px'")
            ui.button("Branch experiment", on_click=lambda: self.branch_dialog(node_id)).props(
                "outline no-caps dense color=blue-8 padding='4px 12px'"
            )
            if node.can_transition_to(NodeStatus.ABANDONED):
                ui.button("Abandon", on_click=lambda: self.abandon_dialog(node_id)).props(
                    "flat no-caps dense color=grey-8 padding='4px 12px'"
                )

            if node.can_reopen:
                ui.button(
                    "Reopen",
                    on_click=lambda: self.run(lambda: self.service.reopen(node_id), "Reopened"),
                ).props("unelevated no-caps dense color=blue-8 padding='4px 12px'")

    def plan_section(self, node: ExperimentNode) -> None:
        if node.can_edit_plan:
            title = ui.input("Title", value=node.title).props("outlined dense").classes("w-full")
            parameters = self.property_box("Parameters", node.parameters)
            self.save_when_changed(
                lambda: (title.value, parameters.value),
                lambda: self.service.edit_plan(node.node_id, title.value, from_text(parameters.value)),
            )
            self.save_button()
        else:
            ui.label(node.title).classes("text-lg font-semibold leading-tight")
            ui.label("Parameters (locked, branch to change them)").classes("heading")
            self.property_table(node.parameters, "No parameters.")
        loaded = {n.node_id: n for n in self.service.nodes}
        for parent_id in node.parent_ids:
            if parent_id in loaded:
                changes = node.diff_parameters(loaded[parent_id])
                text = "; ".join(
                    f"{name} {_shown(here)} (was {_shown(there)})"
                    for name, (here, there) in changes.items()
                )
                ui.label(f"Compared with {parent_id}: {text or 'same parameters'}").classes("quiet")

    def results_section(self, node: ExperimentNode) -> None:
        if node.can_record_results:
            results = self.property_box("Results", node.results)
            self.save_when_changed(
                lambda: results.value,
                lambda: self.service.record_results(node.node_id, from_text(results.value)),
            )
            self.save_button()
        else:
            ui.label("Results").classes("heading")
            self.property_table(node.results, "No results yet." if node.can_edit_plan else "None.")
        if node.executed_at:
            ui.label(f"Completed {node.executed_at:%d %b %Y, %H:%M}").classes("quiet")
        if node.abandon_reason:
            ui.label(f"Abandoned because: {node.abandon_reason}").classes("text-sm")
        ui.label(f"Created {node.created_at:%d %b %Y, %H:%M}").classes("quiet")
        if node.code_version:
            ui.label(f"Code: {node.code_version}").classes("quiet break-words")

    def notes_section(self, node: ExperimentNode) -> None:
        labels = (
            ui.input("Labels", value=" ".join(node.labels), placeholder="best needs-check")
            .props('outlined dense hint="One word each, separated by spaces"')
            .classes("w-full")
        )
        self.save_when_changed(
            lambda: labels.value,
            lambda: self.service.edit_labels(node.node_id, to_labels(labels.value or "")),
        )
        notes = (
            ui.textarea("Notes (Markdown)", value=node.notes)
            .props("outlined dense autogrow")
            .classes("w-full")
        )
        self.save_when_changed(
            lambda: notes.value, lambda: self.service.edit_notes(node.node_id, notes.value or "")
        )
        self.save_button("Save labels and notes")

    def links_section(self, node: ExperimentNode) -> None:
        ui.label("Builds on").classes("heading")
        if not node.parent_ids:
            ui.label("Nothing: this is a starting point.").classes("quiet")
        titles = {n.node_id: f"{n.node_id} {n.title}" for n in self.service.nodes}
        for parent_id in node.parent_ids:
            with ui.row().classes("w-full items-center justify-between no-wrap"):
                if parent_id in titles:
                    self.node_row(self.service.get_node(parent_id))
                else:
                    ui.label(f"{parent_id} (file missing)").classes("text-sm")
                ui.button(
                    icon="link_off",
                    on_click=lambda _, p=parent_id: self.run(
                        lambda: self.service.unlink_parent(node.node_id, p), "Link removed"
                    ),
                ).props(f'flat round dense color=grey-7 aria-label="Remove link to {parent_id}"')
        with ui.row().classes("w-full items-center no-wrap gap-2"):
            choice = (
                ui.select(titles, label="Add another parent", with_input=True)
                .props("outlined dense")
                .classes("grow")
            )
            ui.button(
                "Link",
                on_click=lambda: choice.value
                and self.run(lambda: self.service.link_parent(node.node_id, choice.value), "Linked"),
            ).props("outline no-caps color=blue-8")
        if node.child_ids:
            ui.label("Continued in").classes("heading")
            for child_id in node.child_ids:
                self.node_row(self.service.get_node(child_id))

    # Building blocks

    def property_box(self, name: str, properties: dict) -> ui.textarea:
        return (
            ui.textarea(name, value=to_text(properties), placeholder="learning_rate = 0.01")
            .props('outlined dense autogrow hint="One per line: name = value"')
            .classes("w-full mono")
        )

    def property_table(self, properties: dict, empty: str) -> None:
        if not properties:
            ui.label(empty).classes("quiet")
            return
        with ui.grid(columns="auto 1fr").classes("gap-x-4 gap-y-1 text-sm"):
            for name, value in properties.items():
                ui.label(name).classes("text-slate-600")
                ui.label(format_scalar(value)).classes("font-medium break-all")

    def save_when_changed(self, read: Callable[[], object], save: Callable[[], None]) -> None:
        """Register a form, so that text typed in it is saved before any other action."""
        last = [read()]

        def save_form() -> None:
            current = read()
            if current != last[0]:
                save()
                last[0] = current

        self.forms.append(save_form)

    def save_button(self, text: str = "Save") -> None:
        ui.button(text, on_click=lambda: self.run(lambda: None, "Saved")).props(
            "outline no-caps dense color=blue-8 padding='2px 12px'"
        )

    # Dialogs

    def plan_dialog(self) -> None:
        with self.dialog_area, ui.dialog() as dialog, ui.card().classes("w-[460px] max-w-full gap-3"):
            ui.label("Plan experiment").classes("text-base font-semibold")
            title = ui.input("Title").props("outlined dense autofocus").classes("w-full")
            parameters = self.property_box("Parameters", {})
            notes = ui.textarea("Notes (Markdown)").props("outlined dense autogrow").classes("w-full")

            def create() -> None:
                node = self.service.plan_experiment(
                    title.value, from_text(parameters.value or ""), notes.value or ""
                )
                self.selected = node.node_id

            self.dialog_buttons(dialog, "Plan experiment", create)
        dialog.open()

    def branch_dialog(self, parent_id: str) -> None:
        with self.dialog_area, ui.dialog() as dialog, ui.card().classes("w-[460px] max-w-full gap-3"):
            ui.label(f"Branch from {parent_id}").classes("text-base font-semibold")
            title = ui.input("Title").props("outlined dense autofocus").classes("w-full")
            changes = self.property_box("Parameters to change", {})
            inherited = self.service.get_node(parent_id).parameters
            if inherited:
                ui.label("Inherited unless you change them above:").classes("quiet")
                self.property_table(inherited, "")

            def create() -> None:
                node = self.service.branch_experiment(
                    parent_id, title.value, from_text(changes.value or "")
                )
                self.selected = node.node_id

            self.dialog_buttons(dialog, "Branch experiment", create)
        dialog.open()

    def abandon_dialog(self, node_id: str) -> None:
        with self.dialog_area, ui.dialog() as dialog, ui.card().classes("w-[460px] max-w-full gap-3"):
            ui.label(f"Abandon {node_id}").classes("text-base font-semibold")
            ui.label("It stays in the graph with your reason, and you can reopen it later.").classes("quiet")
            reason = ui.textarea("Reason").props("outlined dense autogrow autofocus").classes("w-full")
            self.dialog_buttons(
                dialog, "Abandon", lambda: self.service.abandon(node_id, reason.value or "")
            )
        dialog.open()

    def dialog_buttons(self, dialog: ui.dialog, text: str, action: Callable[[], None]) -> None:
        def confirm() -> None:
            if self.run(action):
                dialog.close()

        dialog.on("hide", dialog.delete)
        with ui.row().classes("w-full justify-end"):
            ui.button("Cancel", on_click=dialog.close).props("flat no-caps color=grey-8")
            ui.button(text, on_click=confirm).props("unelevated no-caps color=blue-8")


def _shown(value: object) -> str:
    return "not set" if value is None else format_scalar(value)


def host(network: bool) -> str:
    """Only this computer by default; every device on the local network if asked for (Q-2)."""
    return "0.0.0.0" if network else "127.0.0.1"


def main() -> None:
    parser = argparse.ArgumentParser(description="Graph-based experimenters' notebook")
    parser.add_argument("--folder", type=Path, default=Path("notebook"), help="notebook folder")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    parser.add_argument(
        "--code", type=Path, help="Git folder of your research code; each run stores its commit"
    )
    parser.add_argument(
        "--network",
        action="store_true",
        help="let your phone open the app over the local network (there is no password)",
    )
    options = parser.parse_args()
    repository = NodeStorageRepository(options.folder)
    if options.code:
        try:
            print(f"Linked code: {read_code_version(options.code)}")
        except NotebookError as error:
            parser.error(str(error))
        service = NotebookService(repository, code_version=lambda: read_code_version(options.code))
    else:
        service = NotebookService(repository)
    service.open()

    @ui.page("/")
    def index() -> None:
        NotebookPage(service)

    ui.run(
        title="Experiment notebook",
        host=host(options.network),
        port=options.port,
        show=not options.no_browser,
        reload=False,
    )


if __name__ in {"__main__", "__mp_main__"}:
    main()
