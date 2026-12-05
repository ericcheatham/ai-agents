"""Bot process entry point: python -m runtime.app"""
import os
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path = REPO_ROOT / ".env") -> None:
    """Local dev convenience. On Fly, env comes from secrets and this file doesn't exist."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.split(" #")[0].strip().strip("'\""))


if __name__ == "__main__":
    _load_dotenv()
    from runtime.bot import main
    main()
