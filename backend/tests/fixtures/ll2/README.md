# Launch Library 2 test fixtures

Hand-made JSON following the official LL2 2.3.0 OpenAPI schema
(`LaunchDetailed`, `PayloadFlightSerializerNoLaunch`, the paginated
envelope and `APIThrottle`). Values are invented for tests; no response
was fetched from the real API.

* `launch_detailed.json`: one launch in `mode=detailed` with two payload
  flights (one with `amount` 22), a reused booster, nested agencies, pad,
  location and celestial body with aggregate counters.
* `launch_without_payloads.json`: `rocket.payloads` empty, `mission`
  null.
* `api_throttle.json`: response of `/2.3.0/api-throttle/`.
