"""Cookie format conversion utilities (pure functions, no I/O)."""

from typing import Any


def playwright_to_netscape(cookies: list[dict[str, Any]]) -> str:
    """Convert Playwright cookies to Netscape cookie-jar format (consumed by yt-dlp)."""
    lines: list[str] = ["# Netscape HTTP Cookie File", ""]

    for cookie in cookies:
        domain = cookie.get("domain", "")
        flag = "TRUE" if domain.startswith(".") else "FALSE"
        path = cookie.get("path", "/")
        secure = "TRUE" if cookie.get("secure", False) else "FALSE"
        expires = str(int(cookie.get("expires", 0)))
        name = cookie.get("name", "")
        value = cookie.get("value", "")

        lines.append(f"{domain}\t{flag}\t{path}\t{secure}\t{expires}\t{name}\t{value}")

    return "\n".join(lines) + "\n"


def playwright_to_dict(cookies: list[dict[str, Any]]) -> dict[str, str]:
    """Convert Playwright cookies to a flat {name: value} mapping."""
    return {cookie["name"]: cookie["value"] for cookie in cookies if "name" in cookie and "value" in cookie}
