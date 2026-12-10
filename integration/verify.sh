#!/usr/bin/env bash
set -euo pipefail
: "${QNX_HOST:?Source your QNX SDP 8.0 qnxsdp-env.sh first}"
root="$(cd "$(dirname "$0")/.." && pwd)"
results="$root/build/qnx-validation"
mkdir -p "$results"
cd "$results"

qcc -Vgcc_ntox86_64 -Wall -Wextra -Werror -o bootcheck-probe "$root/integration/bootcheck-probe.c"
for variant in normal late-linker; do
  printf '\nBuilding and booting %s\n' "$variant"
  mkifs -v "$root/integration/$variant.bld" "$variant.ifs" > "$variant.build.log" 2>&1
  dumpifs "$variant.ifs" > "$variant.contents.log"
  status=0
  timeout --signal=TERM 20 qemu-system-x86_64 \
    -accel tcg -cpu max -smp 1 -m 256 \
    -display none -monitor none -serial stdio -nic none \
    -kernel "$variant.ifs" </dev/null 2>&1 | tee "$variant.boot.log" || status=$?
  # The test VM remains idle after its startup script; stop only this VM at 20 s.
  if [[ "$status" != 0 && "$status" != 124 ]]; then
    printf 'QEMU failed for %s (exit %s)\n' "$variant" "$status" >&2
    exit "$status"
  fi
done
python3 "$root/integration/check_results.py" "$results"
