"""Silent 1.x compatibility shim for :mod:`openaudio.providers.youtube`."""

from __future__ import annotations

import sys

from openaudio.providers import youtube as _impl

sys.modules[__name__] = _impl
