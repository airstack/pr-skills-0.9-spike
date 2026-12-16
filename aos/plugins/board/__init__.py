"""The board adapter verifies destinations outside the state writer."""

from . import lifecycle, orders, publication, recovery
from .orders import notify

__all__ = ["notify", "operations"]
operations = (
    *lifecycle.operations,
    *orders.operations,
    *publication.operations,
    *recovery.operations,
)
