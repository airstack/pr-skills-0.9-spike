"""The board adapter verifies destinations outside the state writer."""

from . import orders, publication
from .orders import notify

__all__ = ["notify", "operations"]
operations = (*orders.operations, *publication.operations)
