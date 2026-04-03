"""Cookie format conversion utilities.

Pure functions -- no I/O, no state.  Convert Playwright cookie lists
into formats required by downstream tools (yt-dlp Netscape, requests dict).
"""

from typing import Any


def playwright_to_netscape(cookies: list[dict[str, Any]]) -> str:
    """Convert Playwright cookies to Netscape cookie-jar format.

    The Netscape format is a tab-separated text file consumed by curl,
    wget, and -- most relevantly -- yt-dlp via its ``--cookies`` flag.

    Each line has seven fields:
        domain  flag  path  secure  expires  name  value

    Args:
        cookies: List of Playwright-style cookie dicts.  Each dict is
            expected to have at least ``domain``, ``path``, ``name``,
            and ``value``.

    Returns:
        A string containing the full Netscape cookie file including the
        magic header line.
    """
    lines: list[str] = ["# Netscape HTTP Cookie File", ""]

    for cookie in cookies:
        domain = cookie.get("domain", "")
        # The "flag" column signals whether the cookie is accessible to
        # all machines in the domain.  Convention: TRUE when domain
        # starts with a dot.
        flag = "TRUE" if domain.startswith(".") else "FALSE"
        path = cookie.get("path", "/")
        secure = "TRUE" if cookie.get("secure", False) else "FALSE"
        # Playwright stores expiry as a float (seconds since epoch).
        # Netscape expects an integer.  -1 / 0 → session cookie.
        expires = str(int(cookie.get("expires", 0)))
        name = cookie.get("name", "")
        value = cookie.get("value", "")

        lines.append(f"{domain}\t{flag}\t{path}\t{secure}\t{expires}\t{name}\t{value}")

    return "\n".join(lines) + "\n"


def playwright_to_dict(cookies: list[dict[str, Any]]) -> dict[str, str]:
    """Convert Playwright cookies to a flat ``{name: value}`` mapping.

    This is the format expected by ``requests.Session.cookies`` and many
    HTTP clients when you just need to attach cookies to a request.

    Note: if multiple cookies share the same name (different domains or
    paths) only the last one wins.  This is acceptable for the typical
    single-domain use-case (e.g. Instagram).

    Args:
        cookies: List of Playwright-style cookie dicts.

    Returns:
        A ``dict[str, str]`` mapping cookie names to values.
    """
    return {cookie["name"]: cookie["value"] for cookie in cookies if "name" in cookie and "value" in cookie}
