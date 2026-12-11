"""Production FastAPI service and async band queue."""

from resqfraud.serve.api import app, create_app

__all__ = ["app", "create_app"]
