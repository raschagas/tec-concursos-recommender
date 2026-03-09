"""Entry point — launches the FastAPI server via uvicorn."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from tec_recommender.config import Config

config = Config.load()


def main() -> None:
    import uvicorn

    uvicorn.run(
        "tec_recommender.api:app",
        host=config.api_host,
        port=config.api_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
