"""Every action type with its executor, and every way of taking an action back."""

from __future__ import annotations

from collections.abc import Callable

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.actions import banking, drafts
from app.actions.base import Action, ActionError
from app.db import Business

REGISTRY: dict[str, type[Action]] = {
    executor.type: executor
    for executor in (
        banking.OpenDeposit,
        banking.Transfer,
        banking.CancelSubscription,
        banking.SetSweep,
        banking.SetSetaside,
        banking.OpenPot,
        banking.OrderCard,
        drafts.PrepareDeclaration,
        drafts.SendReminder,
        drafts.LoanApplication,
        banking.SchedulePayment,
    )
}

# The `undo.type` an executor leaves in its outcome -> the function that takes it back.
# Each works inside the caller's transaction; the runner announces the new balances.
INVERSES: dict[str, Callable[[Session, Business, dict], None]] = {
    "close_deposit": banking.undo_open_deposit,
    "transfer_back": banking.undo_transfer,
    "restore_subscription": banking.undo_cancel_subscription,
    "remove_rule": banking.undo_rule,
    "close_pot": banking.undo_open_pot,
}


def _invalid(action_type: str, error: ValidationError) -> ActionError:
    problems = "; ".join(
        f"{'.'.join(str(part) for part in e['loc']) or 'params'}: {e['msg']}"
        for e in error.errors(include_url=False)
    )
    return ActionError(
        f"Amal parametrlari noto'g'ri ({action_type}): {problems}",
        f"Неверные параметры действия ({action_type}): {problems}",
        f"The action's parameters are not valid ({action_type}): {problems}",
        status=422,
    )


def _checked(action: dict):
    """The executor class and the checked parameters of `{type, params}`."""
    action_type = action.get("type") if isinstance(action, dict) else None
    executor = REGISTRY.get(action_type)
    if executor is None:
        raise ActionError(
            f"Bunday amal yo'q: {action_type}",
            f"Такого действия нет: {action_type}",
            f"There is no such action: {action_type}",
            status=422,
        )
    try:
        return executor, executor.Params.model_validate(action.get("params") or {})
    except ValidationError as error:
        raise _invalid(action_type, error) from error


def validate(action: dict) -> dict:
    """`{type, params}` with the parameters checked and written the standard way.

    Raises ActionError (status 422) for an unknown type or parameters that do not fit.
    """
    executor, params = _checked(action)
    return {
        "type": executor.type,
        "params": params.model_dump(mode="json", by_alias=True, exclude_none=True),
    }


def build(db: Session, business: Business, action: dict) -> Action:
    """The executor for one action of one workspace, ready to describe itself and to run."""
    executor, params = _checked(action)
    return executor(db, business, params)


def amount_of(action: dict) -> int:
    """So'm the action moves (what the mandate's limit is compared with)."""
    executor, params = _checked(action)
    return executor.moves(params)


def with_amount(action: dict, amount: int) -> dict:
    """The same action for another amount, checked again."""
    executor, _ = _checked(action)
    if not executor.amount_editable:
        raise ActionError(
            "Bu amalda summani o'zgartirib bo'lmaydi",
            "В этом действии сумму изменить нельзя",
            "The amount of this action cannot be changed",
            status=422,
        )
    return validate({"type": executor.type, "params": {**action["params"], "amount": amount}})


def target_of(action: dict) -> tuple:
    """What the action is about, without how much: the parameters named in `Action.target`."""
    executor = REGISTRY[action["type"]]
    return tuple(str(action["params"].get(name)) for name in executor.target)
