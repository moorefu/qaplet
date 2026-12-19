# SPDX-License-Identifier: MIT
"""Separate observed application failures from conditional static demand."""
from collections import defaultdict
import json
import re

HINTS = {
    "node:zlib": "Isolate compression imports before testing a loopback round trip. Disabling compression may still load zlib.",
    "node:http2": "Check the Node HTTP adapter's eager imports. Try an independently tested Fetch entry.",
    "node:assert": "Check callable assert and the strict helpers used by the dispatcher, then rerun request and body read.",
    "node:util.deprecate": "Exercise the debug wrapper with warning and return-value checks before retrying listen.",
    "node:stream": "Compare stream members on the actual branch. Test end, error and teardown separately.",
    "node:crypto": "Check the exact requested export and its input types before retrying the caller.",
    "node:async_hooks": "Check whether async context propagation is required on this branch.",
    "node:diagnostics_channel": "Trace channel creation and subscriber behavior on the selected request path.",
}


def shape(surface, use):
    obj = surface.get(use["id"], {}).get(use["mode"])
    if not obj or "inspection_error" in obj:
        return "unknown"
    if "error" in obj:
        return "unavailable"
    path = use["path"]
    if not path:
        return obj["type"]
    first, *tail = path
    if not tail:
        return obj["names"].get(first, "absent")
    member = obj["members"].get(first)
    if not member:
        return "unknown"
    if len(tail) == 1:
        return member["own"].get(tail[0], "absent")
    if len(tail) == 2 and tail[0] == "prototype":
        return member["prototype"].get(tail[1], "absent")
    return "unknown"


def compare(surfaces, use):
    node, candidate = (shape(surfaces[r], use) for r in ("node", "candidate"))
    if node in ("unknown", "unavailable", "absent", "undefined") or candidate == "unknown":
        status = "unknown"
    elif candidate == "unavailable":
        status = "module-load-error"
    elif candidate in ("absent", "undefined"):
        status = "missing-own-member"
    elif "accessor" in (candidate, node):
        status = "accessor-unchecked"
    elif node != candidate:
        status = "different-type"
    else:
        status = "same-type"
    return dict(status=status, node=node, candidate=candidate)


def findings(report):
    gaps = defaultdict(set)
    frames = defaultdict(set)
    for project, item in report["projects"].items():
        results = item["results"]
        trace = results.get("trace", {}).get("stdout", "")
        frame = re.search(r"(node_modules/[^()\n]+):(\d+):\d+", trace.replace("\\", "/"))
        item["trace_site"] = f"{frame[1]}:{frame[2]}" if frame else None
        item["trace_leads"] = []
        item["failed_import_leads"] = []
        unknown, native, dynamic = [], list(item["native"]), []
        for file, record in item["graph"]["files"].items():
            if isinstance(record.get("unknown"), str):
                unknown.append(dict(file=file, error=record["unknown"]))
                continue
            unknown.extend(dict(file=file, **u) for u in record.get("unknown", []))
            for edge in record.get("imports", []):
                site = f"{file}:{edge['line']}"
                if edge.get("dynamic") or "expression" in edge:
                    dynamic.append(site)
                if "unknown" in edge:
                    unknown.append(dict(file=file, **edge))
                if "builtin" in edge:
                    mode = edge["mode"]
                    measured = report["surfaces"]["candidate"].get(edge["spec"], {}).get(mode, {})
                    if "error" in measured:
                        item["failed_import_leads"].append(dict(site=site, mode=mode,
                                                               spec=edge["spec"], **measured))
                        if site == item["trace_site"]:
                            frames[edge["builtin"]].add(project)
                            item["trace_leads"].append(edge["builtin"])
                if "native" in edge or edge.get("spec") in ("bufferutil", "utf-8-validate", "node-gyp-build", "bindings"):
                    native.append(f"{site} {edge['spec']}")
            for use in record.get("uses", []):
                use.update(compare(report["surfaces"], use))
                status = use["status"]
                if status in ("unknown", "accessor-unchecked"):
                    unknown.append(dict(file=file, **use))
                    continue
                if status == "same-type":
                    continue
                path = [] if status == "module-load-error" else use["path"]
                if path[:1] == ["default"] and len(path) > 1:
                    path = path[1:]
                module = use["id"]
                if module != "globalThis":
                    module = "node:" + module.removeprefix("node:")
                key = ".".join([module, *path])
                gaps[key].add(project)
                if item["trace_site"] == f"{file}:{use['line']}":
                    frames[key].add(project)
                    if key not in item["trace_leads"]:
                        item["trace_leads"].append(key)
        item.update(unknown=unknown, dynamic=dynamic, native_leads=native)
    ranking = []
    for key, projects in gaps.items():
        count = len(projects)
        hint = HINTS.get(key, HINTS.get(key.split(".")[0]))
        if not hint:
            hint = f"Reproduce {key} at the recorded file and line. Check guards and import mode before changing it."
        ranking.append(dict(api=key, projects=sorted(projects), count=count,
                            severity="high" if count >= 3 else "medium" if count == 2 else "low",
                            trace_projects=sorted(frames[key]), hint=hint))
    for project, item in report["projects"].items():
        item["hints"] = [r["hint"] for r in ranking if project in r["trace_projects"]]
        if not item["results"]["candidate"]["passed"] and not item["hints"]:
            item["hints"] = ["Isolate failed imports individually, then retry the original source probe."]
    return sorted(ranking, key=lambda x: (-x["count"], -len(x["trace_projects"]), x["api"]))


def state(ok):
    return {True: "pass", False: "fail", None: "unrun"}[ok]


def exports_text(obj):
    if "inspection_error" in obj:
        return "unknown (inspection failed) — " + obj["inspection_error"]
    if "error" in obj:
        return obj["error"]
    return ", ".join(obj["names"]) or "empty"


def markdown(report):
    history = report["baseline"]
    rows = [
        "# M4.4 local compatibility scan", "",
        f"Candidate SHA-256 `{report['candidate_sha256']}` on {report['platform']}.",
        f"Node {report['node_version']} SHA-256 `{report['node_sha256']}`.",
        f"M4.3 historical CLI SHA-256 `{history['identity']['inputs']['cli']}`.", "",
        "Historical columns show source / QJB / APE. Fresh trials cover source only. "
        "A passing probe covers only the selected operation.", "",
        "| Project | Packages | Files reached | Node | Candidate | Linux M4.3 | Windows M4.3 | Unknown | Dynamic | Native leads |",
        "|---|---:|---:|---|---|---|---|---:|---:|---:|",
    ]
    errors = []
    for name, p in sorted(report["projects"].items()):
        result = p["results"]
        columns = []
        for host in ("linux", "win"):
            baseline = history["hosts"][host]["projects"].get(name)
            columns.append(" / ".join(state(baseline[m]["passed"]) for m in ("source", "qjb", "ape"))
                           if baseline else "—")
        rows.append(f"| {name} | {len(p['packages'])} | {len(p['graph']['files'])} | "
                    f"{state(result['node']['passed'])} | {state(result['candidate']['passed'])} | "
                    f"{columns[0]} | {columns[1]} | {len(p['unknown'])} | {len(p['dynamic'])} | {len(p['native_leads'])} |")
        for runtime in ("node", "candidate"):
            run = result[runtime]
            if run["passed"]:
                continue
            errors.extend([f"### {name} ({runtime}, exit {run['exit']})", "", "~~~",
                           (run["stderr"] or run["stdout"] or str(run["peer"])).strip()])
            if runtime == "candidate":
                errors.extend([result.get("trace", {}).get("stdout", "").strip(), "~~~", "",
                               "Gaps at first trace location — " + (", ".join(p["trace_leads"]) or "unresolved"), ""])
                errors.extend(p["hints"] + [""])
                static = [e for e in p["failed_import_leads"] if e["mode"] == "esm"]
                if static:
                    errors.append("ESM load leads — " + ", ".join(
                        f"{e['spec']} ({e['site']})" for e in static) + "\n")
            else:
                errors.extend(["~~~", ""])
    parity = [same for modes in history["parity"].values() for same in modes.values()]
    rows.extend(["", f"Historical status, exit and output parity in {sum(parity)}/{len(parity)} pairs.",
                 "", "## Failed source probes", "", *(errors or ["None."]), "",
                 "## Static leads ranked by distinct projects", "",
                 "High ≥3, medium 2, low 1. Conditional code counts. Trace overlap is a lead only. "
                 "See compatibility.json for own properties, load errors, package exports, resolved edges and unknowns.", "",
                 "| API | Severity | Projects | First frame overlap | Next check |",
                 "|---|---|---|---|---|"])
    for r in report["ranking"]:
        rows.append(f"| {r['api']} | {r['severity']} ({r['count']}) | {', '.join(r['projects'])} | "
                    f"{', '.join(r['trace_projects']) or '—'} | {r['hint']} |")
    rows.extend(["", "## Resolution and coverage", "",
                 "| Project | Oracle import | Oracle require | Unvisited JS | Dynamic sites | Native leads |",
                 "|---|---|---|---:|---|---|"])
    for name, p in sorted(report["projects"].items()):
        entry = p["graph"]["entries"][name]
        paths = [entry[k].get("file", "unknown") for k in ("import", "require")]
        rows.append(f"| {name} | {paths[0]} | {paths[1]} | {len(p['graph']['unvisited_js'])} | "
                    f"{', '.join(p['dynamic']) or '—'} | {', '.join(p['native_leads']) or '—'} |")
    rows.extend(["", "## Candidate exports", "",
                 "Prefixed requests, own names only. JSON also records bare requests, nested members, "
                 "prototypes and oracle types.", "",
                 "| Builtin | ESM | CommonJS |", "|---|---|---|"])
    for name, module in sorted(report["surfaces"]["candidate"].items()):
        if not name.startswith("node:"):
            continue
        exports = [exports_text(module[k]) for k in ("esm", "cjs")]
        rows.append(f"| {name} | {exports[0]} | {exports[1]} |")
    return "\n".join(rows) + "\n"


def publish(report, out):
    report["ranking"] = findings(report)
    (out / "compatibility.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    (out / "compatibility.md").write_text(markdown(report), encoding="utf-8")
