"""The board adapter verifies destinations outside the state writer."""

from . import orders, publication, recovery
from .orders import notify

__all__ = ["notify", "operations"]
operations = (*orders.operations, *publication.operations, *recovery.operations)
