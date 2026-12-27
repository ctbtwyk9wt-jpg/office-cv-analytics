"""CLI entrypoint: run the FastAPI service and analytics pipeline."""

from __future__ import annotations

import uvicorn

from office_cv_analytics.api import create_app
from office_cv_analytics.config import load_settings
from office_cv_analytics.logging import configure_logging


def main() -> None:
    settings = load_settings()
    configure_logging(settings.log_level, settings.log_format)
    app = create_app(settings)
    uvicorn.run(app, host=settings.api_host, port=settings.api_port, log_config=None)


if __name__ == "__main__":
    main()
