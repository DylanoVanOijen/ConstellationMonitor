"""Adapters for external data sources.

Each provider lives in its own package. Registering an adapter in the
application-wide registry is explicit (see ``register_default_adapters``)
so that importing a module never changes global state by itself.
"""


def register_default_adapters() -> None:
    """Register every built-in adapter in the application-wide registry
    (idempotent)."""
    from app.ingestion.registry import adapter_registry
    from app.ingestion.sources.launch_library_2.adapter import (
        register_launch_library_2,
    )

    register_launch_library_2(adapter_registry)
