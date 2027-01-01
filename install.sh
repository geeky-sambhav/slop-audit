#!/usr/bin/env sh
# Zero-dependency installer for the slop-audit Agent Skill.
# Works with Antigravity, Claude Code, Codex, Cursor, OpenCode, and any
# agentskills.io-compatible tool—no Node.js required.
#
# Examples:
#   curl -fsSL https://raw.githubusercontent.com/geeky-sambhav/slop-audit/main/install.sh | sh
#   curl -fsSL https://raw.githubusercontent.com/geeky-sambhav/slop-audit/main/install.sh | sh -s -- --global
#   curl -fsSL https://raw.githubusercontent.com/geeky-sambhav/slop-audit/main/install.sh | sh -s -- --agent claude
#   curl -fsSL https://raw.githubusercontent.com/geeky-sambhav/slop-audit/main/install.sh | sh -s -- --dest /path/to/skills

set -eu

REPO="geeky-sambhav/slop-audit"
SKILL_NAME="slop-audit"
REF="main"
SCOPE="project"
AGENT="auto"
CUSTOM_DEST=""
LOCAL_SOURCE=""

usage() {
  cat <<'EOF'
Install the slop-audit Agent Skill (https://github.com/geeky-sambhav/slop-audit).

Usage:
  install.sh [options]

Options:
  --project          Install into the current workspace (default)
  --global           Install into user-global agent skill directories
  --agent <name>     Target agent: auto (default), agents, antigravity,
                     claude, codex, cursor, all
  --dest <dir>       Install directly into <dir>/slop-audit (overrides --project/--global/--agent)
  --ref <ref>        Git branch or tag to install (default: main)
  --source <path>    Install from a local clone/directory instead of downloading
  -h, --help         Show this help message
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --project)
      SCOPE="project"
      shift
      ;;
    --global)
      SCOPE="global"
      shift
      ;;
    --agent)
      if [ "$#" -lt 2 ]; then
        printf 'Error: --agent requires a value\n' >&2
        exit 1
      fi
      AGENT="$2"
      shift 2
      ;;
    --dest)
      if [ "$#" -lt 2 ]; then
        printf 'Error: --dest requires a path\n' >&2
        exit 1
      fi
      CUSTOM_DEST="$2"
      shift 2
      ;;
    --ref)
      if [ "$#" -lt 2 ]; then
        printf 'Error: --ref requires a branch or tag\n' >&2
        exit 1
      fi
      REF="$2"
      shift 2
      ;;
    --source)
      if [ "$#" -lt 2 ]; then
        printf 'Error: --source requires a local path\n' >&2
        exit 1
      fi
      LOCAL_SOURCE="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      printf 'Error: unknown option: %s\n' "$1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

case "$AGENT" in
  auto|agents|antigravity|claude|codex|cursor|all) ;;
  *)
    printf 'Error: unsupported --agent value: %s\n' "$AGENT" >&2
    exit 1
    ;;
esac

TMP_DIR=""
cleanup() {
  if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
    rm -rf "$TMP_DIR"
  fi
}
trap cleanup EXIT INT TERM

fetch_skill_source() {
  if [ -n "$LOCAL_SOURCE" ]; then
    if [ -f "$LOCAL_SOURCE/SKILL.md" ]; then
      SKILL_SRC="$LOCAL_SOURCE"
      return 0
    elif [ -f "$LOCAL_SOURCE/skills/$SKILL_NAME/SKILL.md" ]; then
      SKILL_SRC="$LOCAL_SOURCE/skills/$SKILL_NAME"
      return 0
    else
      printf 'Error: could not find SKILL.md under %s\n' "$LOCAL_SOURCE" >&2
      exit 1
    fi
  fi

  TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/slop-audit-install.XXXXXX")"

  if command -v curl >/dev/null 2>&1 && command -v tar >/dev/null 2>&1; then
    ARCHIVE_URL="https://github.com/$REPO/archive/$REF.tar.gz"
    ARCHIVE_FILE="$TMP_DIR/repo.tar.gz"
    curl -fsSL "$ARCHIVE_URL" -o "$ARCHIVE_FILE"
    mkdir -p "$TMP_DIR/extracted"
    tar -xzf "$ARCHIVE_FILE" -C "$TMP_DIR/extracted"
    SKILL_SRC=""
    for candidate in "$TMP_DIR"/extracted/*/skills/"$SKILL_NAME"; do
      if [ -f "$candidate/SKILL.md" ]; then
        SKILL_SRC="$candidate"
        break
      fi
    done
    if [ -n "$SKILL_SRC" ]; then
      return 0
    fi
  fi

  if command -v git >/dev/null 2>&1; then
    git clone --depth 1 --branch "$REF" "https://github.com/$REPO.git" "$TMP_DIR/repo" >/dev/null 2>&1
    if [ -f "$TMP_DIR/repo/skills/$SKILL_NAME/SKILL.md" ]; then
      SKILL_SRC="$TMP_DIR/repo/skills/$SKILL_NAME"
      return 0
    fi
  fi

  printf 'Error: failed to download %s (need curl+tar or git).\n' "$REPO" >&2
  exit 1
}

INSTALLED_COUNT=0

install_into() {
  TARGET_DIR="$1"
  PARENT_DIR="$(dirname "$TARGET_DIR")"
  mkdir -p "$PARENT_DIR"
  STAGE_DIR="${TARGET_DIR}.tmp.$$"
  rm -rf "$STAGE_DIR"
  cp -R "$SKILL_SRC" "$STAGE_DIR"
  if [ -d "$STAGE_DIR/scripts" ]; then
    chmod +x "$STAGE_DIR"/scripts/*.py 2>/dev/null || true
  fi
  if [ ! -f "$STAGE_DIR/SKILL.md" ]; then
    rm -rf "$STAGE_DIR"
    printf 'Error: verification failed (missing SKILL.md) for %s\n' "$TARGET_DIR" >&2
    exit 1
  fi
  rm -rf "$TARGET_DIR"
  mv "$STAGE_DIR" "$TARGET_DIR"
  INSTALLED_COUNT=$((INSTALLED_COUNT + 1))
  printf 'Installed %s -> %s\n' "$SKILL_NAME" "$TARGET_DIR"
}

fetch_skill_source

if [ -n "$CUSTOM_DEST" ]; then
  while [ "${CUSTOM_DEST%/}" != "$CUSTOM_DEST" ] && [ "$CUSTOM_DEST" != "/" ]; do
    CUSTOM_DEST="${CUSTOM_DEST%/}"
  done
  case "$CUSTOM_DEST" in
    *"/$SKILL_NAME"|"$SKILL_NAME")
      install_into "$CUSTOM_DEST"
      ;;
    *)
      install_into "$CUSTOM_DEST/$SKILL_NAME"
      ;;
  esac
  exit 0
fi

if [ "$SCOPE" = "project" ]; then
  case "$AGENT" in
    agents|antigravity|codex)
      install_into "./.agents/skills/$SKILL_NAME"
      ;;
    claude)
      install_into "./.claude/skills/$SKILL_NAME"
      ;;
    cursor)
      install_into "./.cursor/skills/$SKILL_NAME"
      ;;
    all)
      install_into "./.agents/skills/$SKILL_NAME"
      install_into "./.claude/skills/$SKILL_NAME"
      install_into "./.cursor/skills/$SKILL_NAME"
      ;;
    auto)
      if [ -d "./.agents" ]; then
        install_into "./.agents/skills/$SKILL_NAME"
      fi
      if [ -d "./.claude" ]; then
        install_into "./.claude/skills/$SKILL_NAME"
      fi
      if [ -d "./.cursor" ]; then
        install_into "./.cursor/skills/$SKILL_NAME"
      fi
      if [ "$INSTALLED_COUNT" -eq 0 ]; then
        install_into "./.agents/skills/$SKILL_NAME"
      fi
      ;;
  esac
else
  CODEX_DIR="${CODEX_HOME:-$HOME/.codex}"
  case "$AGENT" in
    agents)
      install_into "$HOME/.agents/skills/$SKILL_NAME"
      ;;
    antigravity)
      install_into "$HOME/.gemini/config/skills/$SKILL_NAME"
      ;;
    claude)
      install_into "$HOME/.claude/skills/$SKILL_NAME"
      ;;
    codex)
      install_into "$CODEX_DIR/skills/$SKILL_NAME"
      ;;
    cursor)
      install_into "$HOME/.cursor/skills/$SKILL_NAME"
      ;;
    all)
      install_into "$HOME/.agents/skills/$SKILL_NAME"
      install_into "$HOME/.gemini/config/skills/$SKILL_NAME"
      install_into "$HOME/.claude/skills/$SKILL_NAME"
      install_into "$CODEX_DIR/skills/$SKILL_NAME"
      install_into "$HOME/.cursor/skills/$SKILL_NAME"
      ;;
    auto)
      if [ -d "$HOME/.gemini/config" ]; then
        install_into "$HOME/.gemini/config/skills/$SKILL_NAME"
      fi
      if [ -d "$HOME/.claude" ]; then
        install_into "$HOME/.claude/skills/$SKILL_NAME"
      fi
      if [ -d "$CODEX_DIR" ]; then
        install_into "$CODEX_DIR/skills/$SKILL_NAME"
      fi
      if [ -d "$HOME/.cursor" ]; then
        install_into "$HOME/.cursor/skills/$SKILL_NAME"
      fi
      if [ -d "$HOME/.agents" ]; then
        install_into "$HOME/.agents/skills/$SKILL_NAME"
      fi
      if [ "$INSTALLED_COUNT" -eq 0 ]; then
        install_into "$HOME/.agents/skills/$SKILL_NAME"
      fi
      ;;
  esac
fi

printf 'Done. Verify with: ls -la <installed-path>/SKILL.md\n'
