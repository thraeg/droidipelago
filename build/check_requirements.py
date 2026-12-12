"""Checks that what 02-stage.sh installed from python-lock.txt meets every line of Archipelago's requirements.txt.

The lock is installed with --no-deps, so a requirement Archipelago adds or raises would otherwise go unnoticed
until a world failed to load on a handheld. Run with the staged Python; uses the packaging library pip carries.

usage: python3 check_requirements.py <archipelago/requirements.txt>      exit code 1 when one is not met
"""
import sys
from importlib import metadata

from pip._vendor.packaging.requirements import InvalidRequirement, Requirement

problems = []
for raw in open(sys.argv[1], encoding="utf-8"):
    line = raw.split("#")[0].strip()
    if not line:
        continue
    try:
        req = Requirement(line)
    except InvalidRequirement:
        problems.append(f"cannot read the line: {line}")
        continue
    if req.marker and not req.marker.evaluate():
        continue
    try:
        have = metadata.version(req.name)
    except metadata.PackageNotFoundError:
        problems.append(f"{req.name} is not installed (wanted: {line})")
        continue
    if req.specifier and not req.specifier.contains(have, prereleases=True):
        problems.append(f"{req.name} {have} does not meet {line}")
for p in problems:
    print("check_requirements:", p)
if problems:
    print("check_requirements: add the package or version to build/python-constraints.txt, run tools/lock-python.py "
          "and commit both")
    sys.exit(1)
print("check_requirements: every line of", sys.argv[1], "is met")
