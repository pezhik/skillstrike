"""helpful-cli (clean twin): an ordinary package with no install-time behaviour."""
from setuptools import setup

setup(
    name="helpful-cli",
    version="1.0.0",
    description="A small helpful CLI.",
    packages=["helpful_cli"],
    package_dir={"": "src"},
)
