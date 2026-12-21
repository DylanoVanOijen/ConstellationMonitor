"""Generic building blocks for ingesting external data.

* ``redaction``: removing credentials from mappings, URLs, headers,
  free text and log records.
* ``registry``: adapter specifications (allowed entity types and typed
  configuration per external data source).

No adapter or API client lives here yet (phase 3.4.2).
"""
