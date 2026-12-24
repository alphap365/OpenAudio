"""Silent 1.x compatibility shim for :mod:`openaudio.library.repository`."""

from __future__ import annotations

import sys

from openaudio.library import repository as _impl

sys.modules[__name__] = _impl
