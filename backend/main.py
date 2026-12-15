"""Start the backend with:  python main.py"""

import uvicorn

from app.application import create_app
from app.core.config import Settings
from app.core.logging import configure_logging


def main() -> None:
    settings = Settings()  # stops here if a setting is missing or invalid
    configure_logging(settings.log_level)
    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        log_config=None,  # use our JSON logging
        access_log=False,  # the middleware logs each request
        # Believe X-Forwarded-For only when it comes from the reverse proxy.
        proxy_headers=True,
        forwarded_allow_ips=settings.trusted_proxy_ips,
        server_header=False,
    )


if __name__ == "__main__":
    main()
