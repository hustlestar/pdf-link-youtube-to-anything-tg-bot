"""Shared infrastructure services for ContentForge.

Optional components (BrowserPool) degrade gracefully when their
dependencies are not installed.
"""

from infrastructure.cookie_converter import playwright_to_dict, playwright_to_netscape
from infrastructure.storage_state import StorageStateManager

__all__ = [
    "StorageStateManager",
    "playwright_to_dict",
    "playwright_to_netscape",
]

# BrowserPool is optional -- import it only when Playwright is installed.
try:
    from infrastructure.browser_pool import BrowserPool

    __all__.append("BrowserPool")
except ImportError:
    pass
