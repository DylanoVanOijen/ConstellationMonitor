"""Cache policy for every API response (phase 3.3E.9.5).

The API serves visibility-dependent and session-dependent data: a cached
copy could outlive a change (a version turned back into a hidden state,
a revoked session, an edited record). Every response of this application
is therefore ``Cache-Control: no-store``, for browsers and any proxy in
between, and carries no other caching header.

Two pure ASGI middlewares implement this centrally, so no endpoint has
to remember it:

* ``NoStoreMiddleware`` sets the header on every HTTP response that
  passes through it: routes, HTTPException and validation responses,
  404/405 from the router and CORS preflight responses. It overwrites
  any value a route set, so a conflicting directive cannot survive.
* ``UnhandledErrorMiddleware`` sits innermost. Starlette renders the
  500 for an unexpected exception in ``ServerErrorMiddleware``, outside
  every user middleware, so that response would bypass the cache policy
  and the security headers. This middleware sends the same plain
  "Internal Server Error" response itself, from inside the stack, and
  re-raises the exception so the server still logs it.

The backend serves no static assets; the frontend's static files are
served by Next.js with their own caching and are not affected.
"""

from starlette.datastructures import MutableHeaders
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


API_CACHE_CONTROL = "no-store"

# Headers that would allow a cache to store or reuse a response.
CONFLICTING_CACHE_HEADERS = ("Expires", "Pragma")


class NoStoreMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_no_store(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Cache-Control"] = API_CACHE_CONTROL
                for header in CONFLICTING_CACHE_HEADERS:
                    if header in headers:
                        del headers[header]
            await send(message)

        await self.app(scope, receive, send_no_store)


class UnhandledErrorMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception:
            if not response_started:
                # Same body and status as Starlette's default 500; no
                # exception details reach the client.
                response = PlainTextResponse(
                    "Internal Server Error",
                    status_code=500,
                )
                await response(scope, receive, send)
            raise
