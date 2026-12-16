"""The bundled set of accepted signal types."""

import msgspec

from .board import Directive
from .review import Attestation

Signal = Directive | Attestation
decode = msgspec.json.Decoder(Signal).decode
