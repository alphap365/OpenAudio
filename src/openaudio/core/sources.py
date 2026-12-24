"""Silent 1.x compatibility shim for :mod:`openaudio.providers.sources`."""

from __future__ import annotations

import sys

from openaudio.providers import sources as _impl

sys.modules[__name__] = _impl
