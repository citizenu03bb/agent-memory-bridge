#!/bin/bash
# Idempotently install or update consult-memory and memory-graph skill symlinks:
#   - ~/.agents/skills/ (auto-discovered by Antigravity, Codex, Gemini CLI, Pi, Mistral Vibe, Grok)
#   - ~/.claude/skills/ (Claude Code does not auto-scan ~/.agents/skills/)
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILL_RW="$REPO_DIR/skill"
SKILL_GRAPH="$REPO_DIR/memory-graph"

SKILL_DIRS=(
  "$HOME/.agents/skills"
  "$HOME/.claude/skills"
)

SKILLS=(
  "consult-memory:$SKILL_RW"
  "memory-graph:$SKILL_GRAPH"
)

APPLY=false
BACKUP_DIR="$HOME/.local/share/agent-memory/symlink-backups/$(date +%Y%m%d_%H%M%S)"

for arg in "$@"; do
  case "$arg" in
    --apply)
      APPLY=true
      ;;
    --dry-run)
      APPLY=false
      ;;
    -h|--help)
      echo "Usage: $0 [--apply | --dry-run]"
      echo "Without --apply, only prints the planned actions (dry-run)."
      exit 0
      ;;
  esac
done

echo "Agent Memory Bridge - Symlink Installer"
echo "Mode: $( [ "$APPLY" = true ] && echo "APPLY" || echo "DRY-RUN (use --apply to execute)" )"
echo ""

for entry in "${SKILLS[@]}"; do
  name="${entry%%:*}"
  source_dir="${entry#*:}"
  if [ ! -f "$source_dir/SKILL.md" ]; then
    echo "Error: Skill '$name' not found at $source_dir/SKILL.md" >&2
    exit 1
  fi
done

_install_target() {
  local target="$1"
  local source_dir="$2"
  local label="$3"
  local target_parent
  target_parent="$(dirname "$target")"

  echo "Target ($label): $target"
  if [ -L "$target" ]; then
    local current_dest
    current_dest="$(readlink "$target")"
    if [ "$current_dest" = "$source_dir" ]; then
      echo "  Already linked -> $source_dir (up to date)"
      echo ""
      return 0
    fi
    echo "  Current symlink -> $current_dest"
  elif [ -e "$target" ]; then
    echo "  Current path exists (not a symlink)"
  else
    echo "  Current path does not exist yet"
  fi

  if [ "$APPLY" = true ]; then
    mkdir -p "$target_parent"
    if [ -e "$target" ] || [ -L "$target" ]; then
      mkdir -p "$BACKUP_DIR"
      local safe_backup_name
      safe_backup_name="$(echo "$target" | sed 's|^/||; s|/|_|g')"
      cp -a "$target" "$BACKUP_DIR/$safe_backup_name"
      rm -rf "$target"
    fi
    ln -s "$source_dir" "$target"
    echo "  -> Linked to $source_dir"
  else
    echo "  [Dry-run] Would link $target -> $source_dir"
  fi
  echo ""
}

for entry in "${SKILLS[@]}"; do
  name="${entry%%:*}"
  source_dir="${entry#*:}"
  echo "=== $name ==="
  for dir in "${SKILL_DIRS[@]}"; do
    _install_target "$dir/$name" "$source_dir" "$name"
  done
done

if [ "$APPLY" = true ]; then
  echo "All symlinks successfully updated."
  if [ -d "$BACKUP_DIR" ]; then
    echo "Backups saved to $BACKUP_DIR"
  fi
else
  echo "Dry-run complete. Run with --apply to perform the changes."
fi
