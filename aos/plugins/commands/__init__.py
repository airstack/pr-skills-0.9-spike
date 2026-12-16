from .control import control
from .decision import decision
from .effect import effect
from .handoff import handoff
from .inbox import inbox
from .protocol import protocol
from .retention import retention
from .seat import seat

commands = (
    seat,
    control,
    inbox,
    effect,
    decision,
    handoff,
    protocol,
    retention,
)
