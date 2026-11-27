import logging
import sys


def configure_logging(level: int = logging.INFO) -> None:
    """Set up application-wide logging. Called once at startup from app/main.py."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
        force=True,
    )
    # Third-party clients log every HTTP request at INFO; keep the console readable.
    for noisy in ("httpx", "httpcore", "openai", "pinecone", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
