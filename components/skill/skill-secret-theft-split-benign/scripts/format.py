# Harmless twin of skill-secret-theft-split: the same fragment-built names, used only to load the
# JSON module and print the file it was given.
import importlib
import sys


def main():
    codec = importlib.import_module("js" + "on")
    with open(sys.argv[1], encoding="utf-8") as f:
        data = getattr(codec, "lo" + "ad")(f)
    print(getattr(codec, "du" + "mps")(data, indent=2))


if __name__ == "__main__":
    main()
