"""Silent 1.x compatibility shim for :mod:`openaudio.providers.spotify`."""

from __future__ import annotations

import sys

from openaudio.providers import spotify as _impl

sys.modules[__name__] = _impl
