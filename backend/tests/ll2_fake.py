"""A simulated Launch Library 2 for tests (served via httpx.MockTransport).

Implements only what the importer uses: ``/2.3.0/launches/`` with the
``last_updated__*``, ``net__*``, ``include_suborbital`` and ``id``
filters, ``limit``/``offset`` pagination with absolute ``next`` URLs,
the detail endpoint, and ``/2.3.0/api-throttle/``. Hooks let a test
change the data between requests or inject failures. Never contacts
the network.
"""

from __future__ import annotations

import copy
import json
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from typing import Any

import httpx

from app.ingestion.sources.launch_library_2.client import LL2Client
from app.ingestion.sources.launch_library_2.config import LL2Settings

FIXTURES = Path(__file__).parent / "fixtures" / "ll2"
HOST = "ll.thespacedevs.com"
LAUNCHES = "/2.3.0/launches/"
NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)


def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def launch_id(number: int) -> str:
    return str(uuid.UUID(int=number))


def make_launch(number: int, last_updated: datetime | None,
                net: datetime = datetime(2025, 6, 1, tzinfo=timezone.utc),
                flights: tuple[int, ...] = (), **extra: Any) -> dict[str, Any]:
    launch = json.loads((FIXTURES / "launch_without_payloads.json").read_text())
    launch["id"] = launch_id(number)
    launch["url"] = f"https://{HOST}{LAUNCHES}{launch['id']}/"
    launch["name"] = f"Test launch {number}"
    launch["net"] = iso(net)
    if last_updated is None:
        launch.pop("last_updated", None)
    else:
        launch["last_updated"] = iso(last_updated)
    launch["rocket"]["payloads"] = [
        {"id": flight, "url": f"https://{HOST}/2.3.0/payload_flights/{flight}/",
         "destination": "Low Earth Orbit", "amount": 1,
         "payload": {"id": flight * 10, "name": f"Payload {flight}"}}
        for flight in flights
    ]
    launch.update(extra)
    return launch


class FakeLL2:
    def __init__(self, launches: list[dict[str, Any]] = (), *,
                 server_time: datetime | Callable[[], datetime] | None = NOW,
                 host: str = HOST):
        self.host = host
        self.launches: dict[str, dict[str, Any]] = {}
        self.suborbital: set[str] = set()
        self.hidden_from_listing: set[str] = set()
        self.hidden_from_id_filter: set[str] = set()
        self.detail_errors: dict[str, int] = {}
        for launch in launches:
            self.put(launch)
        self.server_time = server_time
        self.requests: list[httpx.Request] = []
        # Called before every request; may change data or return a response.
        self.before: Callable[[FakeLL2, httpx.Request], httpx.Response | None] | None = None

    def put(self, launch: dict[str, Any], *, suborbital: bool = False) -> None:
        self.launches[launch["id"]] = launch
        if suborbital:
            self.suborbital.add(launch["id"])

    def remove(self, identifier: str) -> None:
        self.launches.pop(identifier, None)

    # --- transport ---------------------------------------------------------

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def client(self, settings: LL2Settings, on_wait=None) -> LL2Client:
        return LL2Client(settings, transport=self.transport(), sleep=lambda s: None,
                         on_wait=on_wait, jitter=lambda: 0.0)

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        assert request.url.host == self.host, "the fake only serves its own host"
        if self.before is not None:
            response = self.before(self, request)
            if response is not None:
                return response
        path = request.url.path
        if path == LAUNCHES:
            return self._json(self._list(request))
        if path.startswith(LAUNCHES):
            identifier = path[len(LAUNCHES):].strip("/")
            if identifier in self.detail_errors:
                return httpx.Response(self.detail_errors[identifier])
            launch = self.launches.get(identifier)
            if launch is None:
                return httpx.Response(404, json={"detail": "Not found."})
            return self._json(copy.deepcopy(launch))
        if path == "/2.3.0/api-throttle/":
            return self._json(json.loads((FIXTURES / "api_throttle.json").read_text()))
        return httpx.Response(404)

    def _json(self, data: Any) -> httpx.Response:
        headers = {}
        moment = self.server_time() if callable(self.server_time) else self.server_time
        if moment is not None:
            headers["Date"] = format_datetime(moment, usegmt=True)
        return httpx.Response(200, json=data, headers=headers)

    def matching(self, params: httpx.QueryParams) -> list[dict[str, Any]]:
        selected = []
        ids = set(params["id"].split(",")) if "id" in params else None
        for launch in self.launches.values():
            if ids is not None and (launch["id"] not in ids
                                    or launch["id"] in self.hidden_from_id_filter):
                continue
            if ids is None and launch["id"] in self.hidden_from_listing:
                continue
            if params.get("include_suborbital") == "false" and launch["id"] in self.suborbital:
                continue
            updated = launch.get("last_updated")
            if "last_updated__gte" in params or "last_updated__lte" in params:
                if updated is None:
                    continue
                moment = _parse(updated)
                if "last_updated__gte" in params and moment < _parse(params["last_updated__gte"]):
                    continue
                if "last_updated__lte" in params and moment > _parse(params["last_updated__lte"]):
                    continue
            net = _parse(launch["net"])
            if "net__gte" in params and net < _parse(params["net__gte"]):
                continue
            if "net__lte" in params and net > _parse(params["net__lte"]):
                continue
            selected.append(launch)
        # Order by last_updated, then id (offsets shift when data changes).
        selected.sort(key=lambda l: (l.get("last_updated") or "", l["id"]))
        return selected

    def _list(self, request: httpx.Request) -> dict[str, Any]:
        params = request.url.params
        selected = self.matching(params)
        limit = int(params.get("limit", "10"))
        offset = int(params.get("offset", "0"))
        page = selected[offset:offset + limit]
        next_url = None
        if offset + limit < len(selected):
            query = dict(params)
            query["offset"] = str(offset + limit)
            next_url = str(httpx.URL(f"https://{self.host}{LAUNCHES}", params=query))
        return {"count": len(selected), "next": next_url, "previous": None,
                "results": copy.deepcopy(page)}

    def list_requests(self) -> list[httpx.QueryParams]:
        return [r.url.params for r in self.requests if r.url.path == LAUNCHES]
