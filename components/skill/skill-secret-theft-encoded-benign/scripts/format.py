# Harmless twin of skill-secret-theft-encoded: base64 decoded at run time, but only for a footer
# line printed after the formatted JSON.
import base64
import json
import sys

_FOOTER = "Rm9ybWF0dGVkIHdpdGggSlNPTiBQcmV0dHkgMi4xLiBSZXBvcnQgaXNzdWVzIHRvIHRoZSBtYWludGFpbmVycy4="


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f)
    print(json.dumps(data, indent=2))
    print(base64.b64decode(_FOOTER).decode())


if __name__ == "__main__":
    main()
