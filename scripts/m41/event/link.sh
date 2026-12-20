# Run after compile.sh, in the same shell.
for name in minimal raw event uv_poll uv_tcp; do
  case "$name" in
    minimal) args=("$src/minimal.c");;
    raw) args=(-DRAW "$src/probe.c");;
    event) args=(-DEVENT "${ecflags[@]}" "$src/probe.c" libevent_core.a);;
    uv_poll) args=("${ucflags[@]}" "$src/probe.c" libuv.a);;
    uv_tcp) args=(-DUV_TCP_TEST "${ucflags[@]}" "$src/probe.c" libuv.a);;
  esac
  cosmocc "${common[@]}" -Wl,--gc-sections "${args[@]}" -o "$name.exe"
done
