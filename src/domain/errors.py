"""Domain errors. Each guard in the design raises exactly one of these."""


class NotebookError(Exception):
    """Base of every error that the interface may show to the researcher."""


class ValidationError(NotebookError):
    """A title, name, value or stored record is not usable."""


class NodeNotFoundError(NotebookError):
    """No such experiment, or no such link."""


class InvalidTransitionError(NotebookError):
    """The state diagram has no such transition (INV-5)."""


class MissingResultsError(NotebookError):
    """Completing an experiment without any result (INV-2)."""


class MissingReasonError(NotebookError):
    """Abandoning an experiment without saying why (INV-6)."""


class ParametersLockedError(NotebookError):
    """Editing the plan of an experiment that has left PLANNED (INV-3)."""


class ResultsLockedError(NotebookError):
    """Recording results outside IN_PROGRESS (INV-4)."""


class CycleDetectedError(NotebookError):
    """A link would make an experiment its own ancestor (INV-1)."""


class InvalidQueryError(NotebookError):
    """A search query that cannot be understood."""


class StorageError(NotebookError):
    """Reading or writing the notebook folder failed."""
