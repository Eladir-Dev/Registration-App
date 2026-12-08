"""Async HTTP transport shared by the backend domain objects."""

import httpx2 as httpx


async def request_json(method: str, url: str, **kwargs):
    """Send one non-blocking REST request and return its JSON response, if any."""
    kwargs.setdefault("timeout", 120)
    async with httpx.AsyncClient() as client:
        response = await client.request(method, url, **kwargs)
        response.raise_for_status()
        return response.json() if response.content else None


def response_detail(error: Exception) -> str:
    """Return useful server details for logs without masking the original error."""
    response = getattr(error, "response", None)
    if response is None:
        return str(error)
    try:
        return str(response.json())
    except (ValueError, TypeError):
        return response.text
