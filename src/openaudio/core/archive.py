"""Silent 1.x compatibility shim for :mod:`openaudio.download.archive`."""

from __future__ import annotations

import sys

from openaudio.download import archive as _impl

sys.modules[__name__] = _impl
