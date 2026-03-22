import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app import create_app  # noqa: E402


def main() -> None:
    app = create_app()
    with app.app_context():
        print("Database initialized successfully.")


if __name__ == "__main__":
    main()