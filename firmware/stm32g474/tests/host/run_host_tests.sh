#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
CC="${CC:-gcc}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

command -v "$CC" >/dev/null 2>&1 || {
  echo "C compiler not found: $CC" >&2
  exit 127
}

INCLUDE="$ROOT/firmware/stm32g474/Core/Inc"
SOURCE="$ROOT/firmware/stm32g474/Core/Src/pi_safety_core.c"
TESTS="$ROOT/firmware/stm32g474/tests/host"

"$CC" -std=c99 -Wall -Wextra -Werror -pedantic \
  -DPI_SAFETY_TEST_ALLOW_TX_PROFILE=1 \
  "$SOURCE" "$TESTS/test_pi_safety_core.c" -I"$INCLUDE" \
  -o "$TMP_DIR/pi_safety_core_test"
"$TMP_DIR/pi_safety_core_test"

"$CC" -std=c99 -Wall -Wextra -Werror -pedantic \
  "$SOURCE" "$TESTS/test_tx_locked_by_default.c" -I"$INCLUDE" \
  -o "$TMP_DIR/tx_locked_by_default_test"
"$TMP_DIR/tx_locked_by_default_test"

echo "STM32G474 portable host tests: all passed"
