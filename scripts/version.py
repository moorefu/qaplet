#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Product identity for the checked-out sources, independent of Git and profiles."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
_NUMBER = r"(?:0|[1-9][0-9]*)"
_LABEL = rf"(?:{_NUMBER}|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
_SEMVER = re.compile(
    rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}"
    rf"(?:-(?P<pre>{_LABEL}(?:\.{_LABEL})*))?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)


class ReleaseInput(argparse.Action):
    """Each declared identity must have a single value."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"Duplicate release input: {option_string}")
        setattr(namespace, self.dest, values)


def parse_version(text):
    if not isinstance(text, str) or not _SEMVER.fullmatch(text):
        raise ValueError("Expected one ASCII SemVer without a v prefix")
    return text


def product_version(root=ROOT):
    try:
        raw = (root / "VERSION").read_bytes().decode("ascii")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Cannot read ASCII VERSION: {exc}") from exc
    return parse_version(raw.removesuffix("\n"))


def prerelease_type():
    pre = _SEMVER.fullmatch(product_version()).group("pre")
    return pre.partition(".")[0] if pre else "stable"


def tag():
    return "v" + product_version()


def check_tag(text):
    if text != tag():
        raise ValueError(f"Tag must match VERSION exactly ({tag()})")
    return text


def check_version(text):
    if text != product_version():
        raise ValueError(f"Product version must match VERSION exactly ({product_version()})")
    return text


def archive_name(component="qaplet"):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", component):
        raise ValueError("Invalid archive component")
    return f"{component}-{product_version()}.zip"


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    action = parser.add_mutually_exclusive_group()
    for flag in ("json", "tag", "check", "generate"):
        action.add_argument("--" + flag, action="store_true")
    action.add_argument("--check-tag", action=ReleaseInput)
    action.add_argument("--check-version", action=ReleaseInput)
    action.add_argument("--archive", action=ReleaseInput, metavar="COMPONENT")
    args = parser.parse_args()
    try:
        version = product_version()
        if args.check or args.generate:
            import capabilities
            capabilities.generate(check=args.check)
        elif args.check_tag is not None:
            check_tag(args.check_tag)
        elif args.check_version is not None:
            check_version(args.check_version)
        elif args.json:
            print(json.dumps(dict(version=version, tag=tag(), channel=prerelease_type(),
                                  archive=archive_name()), sort_keys=True))
        elif args.archive is not None:
            print(archive_name(args.archive))
        else:
            print(tag() if args.tag else version)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
