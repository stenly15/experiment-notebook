"""Create the demo notebook through NotebookService. All numbers in it are invented.

Usage: python tools/seed_demo.py notebook
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.domain import NodeStorageRepository, NotebookService  # noqa: E402


def seed(folder: Path) -> None:
    if folder.exists() and any(folder.iterdir()):
        sys.exit(f"{folder} is not empty. Choose a new folder; nothing was changed.")
    day = [datetime(2026, 12, 1, 9, 0, tzinfo=timezone(timedelta(hours=8)))]

    def clock() -> datetime:
        day[0] += timedelta(hours=19)
        return day[0].replace(minute=(day[0].day * 7) % 60)

    service = NotebookService(NodeStorageRepository(folder), clock)
    service.open()

    def finish(node, **results) -> None:
        service.start(node.node_id)
        service.record_results(node.node_id, results)
        service.complete(node.node_id)

    base = service.plan_experiment(
        "Baseline CNN",
        {"learning_rate": 0.1, "batch_size": 64, "optimizer": "sgd", "dropout": 0.0},
        "Demo data: the numbers in this notebook are invented.\n\n"
        "Loss is still jumping at the end, so the learning rate may be too high.",
    )
    finish(base, accuracy=0.812, loss=0.61)
    plan = service.branch_experiment(base.node_id, "Larger batch", {"batch_size": 256})
    service.edit_notes(plan.node_id, "Only worth it if the GPU queue is empty.")
    low = service.branch_experiment(base.node_id, "Lower learning rate", {"learning_rate": 0.01})
    finish(low, accuracy=0.874, loss=0.39)
    service.edit_notes(low.node_id, "Smooth curve. Starts to overfit after epoch 30.")
    service.edit_labels(low.node_id, ("candidate",))
    adam = service.branch_experiment(base.node_id, "Adam", {"optimizer": "adam"})
    service.start(adam.node_id)
    service.record_results(adam.node_id, {"loss": 2.31})
    service.abandon(adam.node_id, "Diverged in the first epoch; Adam needs a lower rate.")
    drop = service.branch_experiment(low.node_id, "Dropout 0.3", {"dropout": 0.3})
    finish(drop, accuracy=0.891, loss=0.34)
    service.edit_labels(drop.node_id, ("best", "candidate"))
    slow = service.branch_experiment(
        adam.node_id, "Adam, low rate", {"learning_rate": 0.001}
    )
    service.start(slow.node_id)
    both = service.branch_experiment(
        drop.node_id, "Dropout with Adam", {"optimizer": "adam", "learning_rate": 0.001}
    )
    service.link_parent(both.node_id, slow.node_id)
    service.edit_notes(both.node_id, "Combine the two winners. Add early stopping.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    seed(Path(sys.argv[1]))
    print(f"Demo notebook written to {sys.argv[1]}")
