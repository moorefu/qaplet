# Shared by bash on Linux and busybox sh inside the ARM guest.
run_probes() {
  for f in minimal.com poll.com libev.com cares.com both.com; do
    before=$(sha256sum "$f") || return 1
    echo "$f pre=${before%% *}"
    "$@" "./$f" || return 1
    echo "exit=0"
    after=$(sha256sum "$f") || return 1
    echo "$f post=${after%% *}"
    [ "$before" = "$after" ] || return 1
  done
}
