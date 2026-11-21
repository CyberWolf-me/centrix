"""Actions Centrix carries out for the user, with their permission.

- `registry`: one executor per action type (docs/SPEC-money.md, section 6).
- `runner`: carrying an action out step by step, and undoing it.

The functions below are the runner's, imported when called, so `app.actions.registry` can be
used by the proposals without importing the runner first.
"""

from __future__ import annotations


def execute(db, business, proposal, action, decided_by="user", snapshot=None, lang=None):
    """Carry an action out now, in this thread; returns the finished `ActionLog`."""
    from app.actions import runner

    return runner.execute(db, business, proposal, action, decided_by, snapshot, lang)


def start(db, business, proposal, action, decided_by="user", snapshot=None, lang=None):
    """Begin an action and carry it out in the background; returns the `ActionLog` at once."""
    from app.actions import runner

    return runner.start(db, business, proposal, action, decided_by, snapshot, lang)


def undo(db, business, action_id, lang=None):
    """Take a finished action back while its undo window is open."""
    from app.actions import runner

    return runner.undo(db, business, action_id, lang)
