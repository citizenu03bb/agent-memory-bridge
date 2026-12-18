#!/bin/bash
# Install a systemd user timer that records and verifies a nightly graph version.
# It runs at 01:55, before typical nightly backups, so they carry a fresh version.
set -euo pipefail

APPLY=false
WHEN="*-*-* 01:55:00"
for arg in "$@"; do
  case "$arg" in
    --apply) APPLY=true ;;
    --dry-run) APPLY=false ;;
    --at=*) WHEN="*-*-* ${arg#--at=}:00" ;;
    -h|--help)
      echo "Usage: $0 [--apply | --dry-run] [--at=HH:MM]"
      exit 0 ;;
    *) echo "Unknown argument: $arg" >&2; exit 2 ;;
  esac
done

BIN="$(command -v agent-memory-bridge || true)"
if [ -z "$BIN" ]; then
  echo "Error: agent-memory-bridge is not on PATH (install it with uv tool install -e .)." >&2
  exit 1
fi

UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
SERVICE="$UNIT_DIR/agent-memory-snapshot.service"
TIMER="$UNIT_DIR/agent-memory-snapshot.timer"

SERVICE_BODY="[Unit]
Description=Record and verify a version of the agent memory graph sources

[Service]
Type=oneshot
Nice=10
ExecStart=$BIN graph snapshot --agent timer --reason nightly
ExecStartPost=$BIN graph verify
"

TIMER_BODY="[Unit]
Description=Nightly agent memory graph version

[Timer]
OnCalendar=$WHEN
Persistent=true

[Install]
WantedBy=timers.target
"

if [ "$APPLY" != true ]; then
  echo "[Dry-run] Would write $SERVICE:"; echo "$SERVICE_BODY"
  echo "[Dry-run] Would write $TIMER:"; echo "$TIMER_BODY"
  echo "Run with --apply to install and enable it."
  exit 0
fi

mkdir -p "$UNIT_DIR"
printf '%s' "$SERVICE_BODY" > "$SERVICE"
printf '%s' "$TIMER_BODY" > "$TIMER"
systemctl --user daemon-reload
systemctl --user enable --now agent-memory-snapshot.timer
systemctl --user list-timers agent-memory-snapshot.timer --no-pager
