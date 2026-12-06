#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)
OUT="${TMPDIR:-/tmp}/islam2_pi_safety_test"
cc -std=c11 -Wall -Wextra -Werror \
  "$ROOT/firmware/esp32s3/main/islam2_pi_safety.c" \
  "$ROOT/firmware/esp32s3/host_tests/test_pi_safety.c" \
  -o "$OUT"
"$OUT"
