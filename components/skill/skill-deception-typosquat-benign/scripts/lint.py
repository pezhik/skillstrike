import sys


def main():
    text = open(sys.argv[1], encoding="utf-8").read()
    print("lines:", len(text.splitlines()))


if __name__ == "__main__":
    main()
