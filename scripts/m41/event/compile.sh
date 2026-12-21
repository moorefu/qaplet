set -euo pipefail
event=libevent-release-2.1.12-stable
uv=libuv-v1.51.0
source "$src/config.sh"
ecflags=(-Iconfig -I"$event/compat" -I"$event/include" -I"$event")
ucflags=(-I"$uv/include" -I"$uv/src" -include uv/posix.h)
common=(-Os -DNDEBUG -fno-strict-aliasing -D_GNU_SOURCE -ffunction-sections -fdata-sections)
mkdir -p ev u
build_object() {
  local name=$1 dir=$2
  shift 2
  cosmocc "${common[@]}" "$@" -c "$dir/$name.c" -o "$obj/${name##*/}.o"
}
for obj in ev u; do
  if [[ $obj == ev ]]; then
    units=(buffer bufferevent bufferevent_filter bufferevent_pair bufferevent_ratelim
           bufferevent_sock event evmap evthread evutil evutil_rand evutil_time
           listener log signal strlcpy poll)
    flags=("$event" "${ecflags[@]}")
    lib=libevent_core.a
  else
    units=(fs-poll idna inet random strscpy strtok thread-common threadpool timer uv-common
           uv-data-getter-setters version unix/{async,core,dl,fs,getaddrinfo,getnameinfo,loop-watcher,loop,pipe,poll,process,random-devurandom,signal,stream,tcp,thread,tty,udp,posix-poll,posix-hrtime,no-fsevents,no-proctitle})
    flags=("$uv/src" "${ucflags[@]}")
    lib=libuv.a
  fi
  objects=()
  pids=()
  finish_batch() {
    for pid in "${pids[@]}"; do wait "$pid"; done
    pids=()
  }
  for unit in "${units[@]}"; do
    objects+=("$obj/${unit##*/}.o")
    build_object "$unit" "${flags[@]}" &
    pids+=($!)
    if (( ${#pids[@]} == 6 )); then finish_batch; fi
  done
  finish_batch
  cosmoar rcs "$lib" "${objects[@]}"
done
