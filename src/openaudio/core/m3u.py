"""Silent 1.x compatibility shim for :mod:`openaudio.download.m3u`."""

from __future__ import annotations

import sys

from openaudio.download import m3u as _impl

sys.modules[__name__] = _impl
