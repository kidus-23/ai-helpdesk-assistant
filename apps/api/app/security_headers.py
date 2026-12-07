"""Transport hardening headers for every API response.

HTTPS is terminated by the platform (Vercel, Render, Cloudflare Tunnel, or a
reverse proxy on the always-free VM). HSTS tells browsers to keep using it.
"""

from __future__ import annotations

from fastapi import Request

HEADERS = {
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cache-Control": "no-store",
}


async def security_headers(request: Request, call_next):
    response = await call_next(request)
    for name, value in HEADERS.items():
        response.headers[name] = value
    return response
