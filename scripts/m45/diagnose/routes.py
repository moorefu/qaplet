# SPDX-License-Identifier: MIT
"""Shortest literal import paths and independently observed package frames."""
from collections import deque
import re
from urllib.parse import unquote


def paths(files):
    routes = {"main.mjs": []}
    pending = deque(routes)
    while pending:
        file = pending.popleft()
        for edge in files.get(file, {}).get("imports", []):
            target = edge.get("file")
            if target in files and target not in routes:
                routes[target] = routes[file] + [dict(importer=file, **edge)]
                pending.append(target)
    return routes


def locate(routes, site):
    file, _, line = site.rpartition(":")
    return dict(file=file, line=int(line), shortest_static_path=routes.get(file))


def inventory(project):
    files = project["graph"]["files"]
    routes = paths(files)
    leads = []
    for item in project["failed_import_leads"]:
        leads.append(dict(**item, **locate(routes, item["site"])))
    gaps = []
    for file, record in files.items():
        for use in record.get("uses", []):
            if use["status"] in ("different-type", "missing-own-member", "module-load-error"):
                gaps.append(dict(file=file, shortest_static_path=routes.get(file), **use))
    return dict(entries=project["graph"]["entries"], failed_imports=leads, gaps=gaps,
                unknown=project["unknown"], dynamic=project["dynamic"],
                native_leads=project["native_leads"], unvisited_js=project["graph"]["unvisited_js"])


def provenance(stack, project, source):
    """Accept package locations only from actual stack frames in this closure."""
    frames = []
    root = source.as_posix() + "/"
    if source.drive:
        root = "/" + root.replace(":", "", 1)
    for line in stack.replace("\\", "/").splitlines():
        match = re.match(r"^\s*at (?:.*? \()?(.+):(\d+):(\d+)\)?$", line)
        if not match:
            continue
        path, number, column = match.groups()
        if path.startswith("file://"):
            path = unquote(path[7:])
        path = re.sub(r"^/?([A-Za-z]):/", r"/\1/", path)
        if not path.startswith(root):
            continue
        file = path[len(root):]
        if ".." in file.split("/"):
            continue
        package = max((p for p in project["packages"] if file.startswith(p + "/")),
                      key=len, default=None)
        if package and (source / file).is_file():
            lines = (source / file).read_text(encoding="utf-8").splitlines()
            if 1 <= int(number) <= len(lines):
                frames.append(dict(file=file, line=int(number), column=int(column),
                                   version=project["packages"][package]["version"],
                                   package=package, text=lines[int(number) - 1].strip()))
    return dict(status="confirmed" if frames else "unknown", package_frames=frames)
