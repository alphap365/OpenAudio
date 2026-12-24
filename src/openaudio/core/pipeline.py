"""Silent 1.x compatibility shim for :mod:`openaudio.download.pipeline`."""

from __future__ import annotations

import sys

from openaudio.download import pipeline as _impl

sys.modules[__name__] = _impl
