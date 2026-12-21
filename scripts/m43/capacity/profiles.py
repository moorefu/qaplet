# SPDX-License-Identifier: MIT
"""Generate a scratch-only variant of the Ubuntu preview builder."""
from pathlib import Path
import sys
from textwrap import indent

# Run from the pinned snapshot. Keep all common objects, helper verification,
# provider libraries and both CLI links from qjb_preview. Nothing edits src/.
recipe = Path("scripts/qjb_preview.py").read_text()
start = recipe.index('        for name, options in (("app-host",')
end = recipe.index('\n\ndef compile_app(', start)
links = recipe[start:end]
if links.count("link_tmp = work /") != 1 or "qjb_embed.embed_tool(" not in links:
    raise ValueError("Review changed preview link recipe")
links = links.replace("link_tmp = work /", "link_tmp = profile /")

profiles = '''
        root = output
        for limit in (256, 512, 4096):
            profile = work / str(limit)
            profile.mkdir()
            output = root / str(limit)
            output.mkdir()
            logs = output / "logs"
            logs.mkdir()
            # Headroom for the waker, CLI stdio and backend.
            for name, anchor, value in (
                ("net_socket.h", "#define QAPLET_NET_MAX 64", f"#define QAPLET_NET_MAX {limit}"),
                ("loop.c", "DEFAULT(reactor_registrations, 256); DEFAULT(native_handles, 256);",
                 f"DEFAULT(reactor_registrations, {limit+16}); DEFAULT(native_handles, {limit+16});"),
                ("net_socket.c", None, None),
                ("node_resources.c", "COUNT(listeners,4096)",
                 f"COUNT(listeners,{max(4096, limit*4)})"),
            ):
                data = (ROOT / "src" / name).read_text()
                if anchor:
                    if data.count(anchor) != 1:
                        raise ValueError(f"Review changed capacity definition in {name}")
                    data = data.replace(anchor, value)
                (profile / name).write_text(data)
            # Both translation units include the local net_socket.h first.
            objects = []
            for stem in ("loop", "net_socket", "node_resources"):
                if stem == "node_resources" and limit < 4096:
                    continue
                obj = profile / (stem + ".o")
                ape.run(report, logs, "compile-" + stem,
                        [tree / "bin/cosmocc", *flags, "-c", profile / (stem + ".c"), "-o", obj],
                        180, work, env)
                objects.append(obj)
            ape.run(report, logs, "replace", [tree / "bin/cosmoar", "rcsD", archive, *objects],
                    120, work, env)
'''
with Path(sys.argv[1]).open("x") as target:
    target.write(recipe[:start] + profiles + indent(links, "    ") + recipe[end:])
