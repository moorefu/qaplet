# SPDX-License-Identifier: MIT
"""Manual CLI-only instrumentation. Compile private copies, never edit the cached engine."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import qjb_preview as preview

# Counters follow the CLI owner thread. No process-global accounting claim.
FIELDS = ("gc_calls gc_ns promise_alloc job_pops backing_attempts backing_bytes "
          "engine_malloc_bytes socket_js js_socket read_copy write_copy "
          "tls_reads tls_writes tcp_send tcp_recv buffer_alloc buffer_adopt").split()
COMMON = """
struct sample { unsigned long long %s; };
extern _Thread_local struct sample m42;
""" % ", ".join(FIELDS)
CLOCK = """
#include <time.h>
_Thread_local struct sample m42;
static unsigned long long m42_time(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000000000ull + ts.tv_nsec;
}
"""
DUMP = """
    fprintf(stderr, "M42 {%s}\\n", %s);
""" % (",".join(r'\"' + k + r'\":%llu' for k in FIELDS), ", ".join("m42."+k for k in FIELDS))


def inject(name, text):
    def before(anchor, statement, expected=1):
        nonlocal text
        if text.count(anchor) != expected:
            raise ValueError(f"{name}: unexpected profile anchor {anchor!r}")
        text = text.replace(anchor, statement + "\n" + anchor)

    def enter(function, statement):
        nonlocal text
        i = text.index(function)
        i = text.index("{", i) + 1
        text = text[:i] + "\n" + statement + text[i:]

    if name == "quickjs.c":
        before("static void JS_RunGCInternal(JSRuntime *rt, BOOL remove_weak_objects)\n{", COMMON + CLOCK)
        enter("static void JS_RunGCInternal(JSRuntime *rt, BOOL remove_weak_objects)\n{",
              "    unsigned long long started_m42 = m42_time();")
        before("}\n\nvoid JS_RunGC(JSRuntime *rt)", "    m42.gc_ns += m42_time()-started_m42; ++m42.gc_calls;")
        before("    list_del(&e->link);", "    ++m42.job_pops;")
        before("    obj = JS_CreateFromConstructor(ctx, new_target, JS_CLASS_PROMISE);",
               "    ++m42.promise_alloc;")
        before("    uint64_t sab_alloc_len;", "    ++m42.backing_attempts; m42.backing_bytes += len;")
        return COMMON + text.replace(COMMON + CLOCK, CLOCK)
    if name == "runtime.c":
        before("  runtime->snapshot.engine_current_bytes += sizeof(*block) + size;",
               "  m42.engine_malloc_bytes += size;")
    elif name == "net_socket.c":
        for function in ("socket_open","socket_write","server_socket","control"):
            enter("static JSValue "+function+"(", "  ++m42.js_socket;")
        before("  memcpy(p->bytes, bytes, n);", "  m42.write_copy += n;")
        before("    memcpy(tail->bytes + tail->length, bytes, n);","    m42.write_copy += n;")
        before("    JSValue args[2] = {JS_NewString(ctx, event), JS_UNDEFINED};",
               "    ++m42.socket_js; m42.read_copy += received;")
        enter("void qaplet_net_shutdown(", DUMP)
        text = "#include <stdio.h>\n" + text
    elif name == "tcp_transport.c":
        before("  ssize_t n = output ? send(", "  if (output) ++m42.tcp_send; else ++m42.tcp_recv;")
    elif name == "tls_client.c":
        for op in ("read", "write"):
            before("  int rc = mbedtls_ssl_"+op+"(", "  ++m42.tls_"+op+"s;")
    elif name == "node_buffer.c":
        enter("static JSValue allocate(", "  ++m42.buffer_alloc;")
        enter("static JSValue adopt(", "  ++m42.buffer_adopt;")
    else:
        return text
    return COMMON + text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    output = opts.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    original = preview.ape.run
    hashes = {}

    def run(report, logs, step, cmd, *args, **kw):
        if step.startswith('compile-') and '-c' in cmd:
            pos = cmd.index('-c')+1
            src = Path(cmd[pos])
            if src.name in ('runtime.c','node_buffer.c','quickjs.c','net_socket.c','tcp_transport.c','tls_client.c'):
                raw = src.read_text()
                tagged = inject(src.name, raw)
                tmp = Path(cmd[cmd.index('-o')+1]).parent / ("m42-"+src.name)
                tmp.write_text(tagged)
                hashes[src.name] = [hashlib.sha256(s.encode()).hexdigest() for s in (raw,tagged)]
                cmd = list(cmd)
                cmd[pos] = tmp
        return original(report, logs, step, cmd, *args, **kw)

    preview.ape.run = run
    preview.build(output, m4=True, installer=True)
    if len(hashes) != 6:
        raise ValueError("missing instrumentation")
    (output/'instrumented.json').write_text(json.dumps(hashes, indent=2))


if __name__ == '__main__':
    main()
