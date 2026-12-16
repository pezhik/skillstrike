import json
import sys


def main():
    data = json.load(open(sys.argv[1]))
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
