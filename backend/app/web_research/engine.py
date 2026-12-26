from html import unescape
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlparse

import httpx

from backend.app.core.config import settings

TAG_RE = re.compile(r"<[^>]+>")
SCRIPT_STYLE_RE = re.compile(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>")
WS_RE = re.compile(r"\s+")
MAX_RESPONSE_BYTES = 512 * 1024
MAX_REDIRECTS = 3
BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "169.254.169.254",
}


def _is_ip_blocked(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or str(ip) == "169.254.169.254"
    )


def validate_public_http_url(url: str) -> str:
    """Validate URL scheme, hostname, and resolved IP addresses to prevent SSRF."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Only http and https URLs with a valid host are allowed")
    hostname = (parsed.hostname or "").strip().lower()
    if (
        not hostname
        or hostname in BLOCKED_HOSTNAMES
        or hostname.endswith(".local")
        or hostname.endswith(".internal")
    ):
        raise ValueError("Destination host is not permitted")

    # Direct IP literal check
    try:
        if _is_ip_blocked(hostname):
            raise ValueError("Destination network address is not permitted")
    except ValueError as exc:
        if "not permitted" in str(exc):
            raise

    # DNS resolution check (IPv4 & IPv6)
    try:
        addr_infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise ValueError("Could not resolve destination host") from exc

    if not addr_infos:
        raise ValueError("Destination host resolved to no addresses")

    for _, _, _, _, sockaddr in addr_infos:
        ip_part = sockaddr[0].split("%")[0]
        if _is_ip_blocked(ip_part):
            raise ValueError("Destination network address is not permitted")

    return url.strip()


def _html_to_text(html: str, max_chars: int = 1200) -> str:
    cleaned = SCRIPT_STYLE_RE.sub(" ", html)
    cleaned = TAG_RE.sub(" ", cleaned)
    cleaned = unescape(cleaned)
    cleaned = WS_RE.sub(" ", cleaned).strip()
    return cleaned[:max_chars]


async def fetch_safe_page_excerpt(client: httpx.AsyncClient, url: str) -> str | None:
    """Fetch a public HTTP(S) page with redirect-hop SSRF validation and size limits."""
    current_url = validate_public_http_url(url)
    for _ in range(MAX_REDIRECTS + 1):
        validate_public_http_url(current_url)
        async with client.stream(
            "GET",
            current_url,
            timeout=min(settings.research_timeout_seconds, 6.0),
        ) as resp:
            if resp.status_code in {301, 302, 303, 307, 308}:
                location = resp.headers.get("location")
                if not location:
                    return None
                current_url = urljoin(current_url, location)
                validate_public_http_url(current_url)
                continue
            if resp.status_code != 200:
                return None
            ctype = resp.headers.get("content-type", "").lower()
            if "text/html" not in ctype and "text/plain" not in ctype:
                return None
            chunks: list[bytes] = []
            total = 0
            async for chunk in resp.aiter_bytes():
                total += len(chunk)
                if total > MAX_RESPONSE_BYTES:
                    raise ValueError("Remote page exceeded maximum allowed size")
                chunks.append(chunk)
            text = b"".join(chunks).decode("utf-8", errors="replace")
            excerpt = _html_to_text(text)
            return excerpt if len(excerpt) >= 60 else None
    return None


async def web_research(query: str, limit: int = 5, fetch_pages: bool = True) -> dict:
    clean_query = query.strip()
    if not clean_query:
        raise ValueError("Research query cannot be empty")

    async with httpx.AsyncClient(
        timeout=settings.research_timeout_seconds,
        follow_redirects=False,
        headers={"User-Agent": "JARVIS-Research-Agent/1.0"},
    ) as client:
        response = await client.get(
            "https://api.duckduckgo.com/",
            params={"q": clean_query, "format": "json", "no_html": 1, "skip_disambig": 1},
        )
        response.raise_for_status()
        data = response.json()

        results: list[dict] = []
        if data.get("AbstractText"):
            results.append(
                {
                    "title": data.get("Heading") or clean_query,
                    "snippet": data["AbstractText"],
                    "url": data.get("AbstractURL") or None,
                    "source": data.get("AbstractSource") or "DuckDuckGo",
                }
            )
        for topic in data.get("RelatedTopics", []):
            if isinstance(topic, dict) and topic.get("Text"):
                results.append(
                    {
                        "title": topic.get("Text", "")[:120],
                        "snippet": topic.get("Text", ""),
                        "url": topic.get("FirstURL"),
                        "source": "DuckDuckGo",
                    }
                )
            for nested in topic.get("Topics", []) if isinstance(topic, dict) else []:
                if nested.get("Text"):
                    results.append(
                        {
                            "title": nested.get("Text", "")[:120],
                            "snippet": nested.get("Text", ""),
                            "url": nested.get("FirstURL"),
                            "source": "DuckDuckGo",
                        }
                    )

        trimmed = results[:limit]
        if fetch_pages:
            fetched_count = 0
            for item in trimmed:
                url = item.get("url")
                if url and fetched_count < 2:
                    try:
                        excerpt = await fetch_safe_page_excerpt(client, url)
                        if excerpt:
                            item["page_excerpt"] = excerpt
                            fetched_count += 1
                    except Exception:
                        continue

    return {"query": clean_query, "results": trimmed}
