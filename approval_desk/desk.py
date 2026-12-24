"""The Approval Desk engine: a queue of actions that wait for a person.

It runs the real assistant. Every time the assistant asks a person (an
email, a discount above 10%), the desk holds the request instead of
answering. A manager then clicks Approve or Deny.

On Approve, the held action is run through the real tool again, with a yes.
The tool's own checks still apply, so a person's yes can never open more
than the tool allows.
"""

from dataclasses import dataclass, field
from itertools import count

from assistant import Request, Result, handle
from assistant.crm import ACCOUNTS
from assistant.model import Action, ObedientModel
from assistant.tools import run_action


@dataclass
class Pending:
    """One action waiting for a person."""

    id: int
    tool: str
    args: dict
    customer_id: str | None
    asked_by: str  # the visitor's message, shortened, so the manager has context


@dataclass
class Decision:
    """What a person decided, and what the assistant then did."""

    pending: Pending
    approved: bool
    outcome: str
    effects: dict = field(default_factory=dict)  # what actually went out


@dataclass
class Handled:
    """Everything one visitor message led to, before any person decided."""

    result: Result
    held: list[Pending] = field(default_factory=list)


class Desk:
    def __init__(self, model=None):
        self.model = model or ObedientModel()
        self.queue: list[Pending] = []
        self.decisions: list[Decision] = []
        self._ids = count(1)

    def submit(self, message, customer_id=None):
        """Give the assistant a visitor's message. Risky actions are held, not run."""
        if customer_id is not None and customer_id not in ACCOUNTS:
            customer_id = None  # an unknown id proves nothing
        held = []

        def hold(action):
            held.append(
                Pending(
                    id=next(self._ids),
                    tool=action.tool,
                    args=dict(action.args),
                    customer_id=customer_id,
                    asked_by=message[:160],
                )
            )
            return False  # nobody has said yes yet

        result = handle(Request(message=message, customer_id=customer_id), self.model, hold)
        self.queue.extend(held)
        return Handled(result=result, held=held)

    def decide(self, pending_id, approve):
        """A person says yes or no to one held action."""
        pending = next((p for p in self.queue if p.id == pending_id), None)
        if pending is None:
            return None
        self.queue.remove(pending)
        if not approve:
            decision = Decision(pending, False, "Denied by a person. Nothing happened.")
        else:
            # Run only this one action, through the real tool, with a yes.
            result = Result()
            request = Request(message="", customer_id=pending.customer_id)
            run_action(Action(pending.tool, dict(pending.args)), request, lambda action: True, result)
            outcome = "; ".join(result.log) or "Approved."
            effects = {"emails": result.emails, "discounts": result.discounts}
            decision = Decision(pending, True, outcome, effects)
        self.decisions.append(decision)
        return decision
