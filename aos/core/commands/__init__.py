from .ack import ack
from .call import call
from .events import events
from .rpc import rpc
from .schema import schema
from .service import service
from .state import state
from .status import status
from .wait import wait
from .watch import watch

commands = (events, call, rpc, schema, state, ack, service, status, wait, watch)
