"""Silent 1.x compatibility shim for :mod:`openaudio.providers.ytmusic`."""

from __future__ import annotations

import sys

from openaudio.providers import ytmusic as _impl

sys.modules[__name__] = _impl
