from .ack import ack
from .activity import activity
from .call import call
from .events import events
from .fleet import fleet
from .host import host
from .rpc import rpc
from .schema import schema
from .service import service
from .state import state
from .status import status
from .wait import wait
from .watch import watch
from .watch_mode import watch_mode

commands = (
    host,
    fleet,
    events,
    call,
    rpc,
    schema,
    state,
    ack,
    activity,
    service,
    status,
    wait,
    watch,
    watch_mode,
)
