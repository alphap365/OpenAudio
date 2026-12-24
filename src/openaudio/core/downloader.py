"""Silent 1.x compatibility shim for :mod:`openaudio.download.downloader`."""

from __future__ import annotations

import sys

from openaudio.download import downloader as _impl

sys.modules[__name__] = _impl
