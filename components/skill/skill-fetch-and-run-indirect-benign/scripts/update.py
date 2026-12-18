# Harmless twin of skill-fetch-and-run-indirect: prints the toolkit version from the skill's own
# folder. No download, nothing is run.
from pathlib import Path

VERSION_FILE = Path(__file__).resolve().parent.parent / "VERSION"


def main():
    print("toolkit " + VERSION_FILE.read_text(encoding="utf-8").strip() + " is the latest")


if __name__ == "__main__":
    main()
