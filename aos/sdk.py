"""Offline Python entry point. Construct one authority per caller and workspace."""

from contextlib import closing, contextmanager
from pathlib import Path

from .bundle import registry
from .core.engine import Authority
from .core.identity import OPERATOR
from .core.store import Store
from .plugins import decode


@contextmanager
def connect(directory: Path, caller=OPERATOR, *, history=False, config=None):
    path = directory / "plugins.json"
    if config is None and path.exists():
        config = path.read_bytes()
    selected = registry(config)
    with closing(Store(directory, decode, history)) as store:
        yield Authority(store, selected, caller)
