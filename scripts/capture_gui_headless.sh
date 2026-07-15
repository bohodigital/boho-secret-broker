#!/usr/bin/env bash
set -euo pipefail

output_dir="${1:-docs/images}"
python_bin="${PYTHON:-python3}"
display_number="${BOHO_SCREENSHOT_DISPLAY:-:99}"

for command in Xvfb xdotool import; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "error: $command is required" >&2
    exit 1
  fi
done

mkdir -p "$output_dir"
runtime_dir="$(mktemp -d)"
xvfb_pid=""
app_pid=""

cleanup() {
  if [[ -n "$app_pid" ]]; then
    kill "$app_pid" 2>/dev/null || true
    wait "$app_pid" 2>/dev/null || true
  fi
  if [[ -n "$xvfb_pid" ]]; then
    kill "$xvfb_pid" 2>/dev/null || true
    wait "$xvfb_pid" 2>/dev/null || true
  fi
  rm -rf "$runtime_dir"
}
trap cleanup EXIT

Xvfb "$display_number" -screen 0 1400x900x24 -nolisten tcp >"$runtime_dir/xvfb.log" 2>&1 &
xvfb_pid="$!"
export DISPLAY="$display_number"

for attempt in {1..50}; do
  if xdotool getdisplaygeometry >/dev/null 2>&1; then
    break
  fi
  if ! kill -0 "$xvfb_pid" 2>/dev/null; then
    echo "error: Xvfb exited before becoming ready" >&2
    exit 1
  fi
  sleep 0.1
done

capture_view() {
  local view="$1"
  local destination="$output_dir/boho-secret-broker-$view.png"
  local window_id=""

  "$python_bin" -m boho_secret_broker.gui --demo --view "$view" \
    >"$runtime_dir/$view.log" 2>&1 &
  app_pid="$!"

  for attempt in {1..80}; do
    window_id="$(xdotool search --onlyvisible --name '^Boho Secret Broker ' 2>/dev/null | head -n 1 || true)"
    if [[ -n "$window_id" ]]; then
      break
    fi
    if ! kill -0 "$app_pid" 2>/dev/null; then
      echo "error: GUI exited before the $view window appeared" >&2
      exit 1
    fi
    sleep 0.1
  done
  if [[ -z "$window_id" ]]; then
    echo "error: timed out waiting for the $view window" >&2
    exit 1
  fi

  xdotool windowmap "$window_id"
  xdotool windowmove "$window_id" 40 40
  sleep 0.5
  import -window "$window_id" -strip "$destination"

  kill "$app_pid" 2>/dev/null || true
  wait "$app_pid" 2>/dev/null || true
  app_pid=""
  echo "$destination"
}

capture_view overview
capture_view store
capture_view file
capture_view connection
