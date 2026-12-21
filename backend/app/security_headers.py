"""Security headers for every API response.

The API only serves JSON, so its Content-Security-Policy can deny
everything. The interactive documentation pages (/docs, /redoc), which
only exist when API_DOCS_ENABLED is true, load Swagger UI / ReDoc from a
CDN and are therefore served without the API CSP.
"""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send


API_CONTENT_SECURITY_POLICY = (
    "default-src 'none'; frame-ancestors 'none'; "
    "base-uri 'none'; form-action 'none'"
)

DOCS_PATHS = frozenset({"/docs", "/docs/oauth2-redirect", "/redoc"})


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, *, hsts_max_age_seconds: int) -> None:
        self.app = app
        self.hsts_max_age_seconds = hsts_max_age_seconds

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        is_docs_page = scope["path"] in DOCS_PATHS

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("Referrer-Policy", "no-referrer")
                headers.setdefault("X-Frame-Options", "DENY")
                headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
                if not is_docs_page:
                    headers.setdefault(
                        "Content-Security-Policy",
                        API_CONTENT_SECURITY_POLICY,
                    )
                if self.hsts_max_age_seconds > 0:
                    # No includeSubDomains/preload: those commit the whole
                    # domain to HTTPS and require an explicit decision.
                    headers.setdefault(
                        "Strict-Transport-Security",
                        f"max-age={self.hsts_max_age_seconds}",
                    )
            await send(message)

        await self.app(scope, receive, send_with_headers)
