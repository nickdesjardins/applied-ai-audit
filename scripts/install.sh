#!/usr/bin/env bash
#
# install.sh: install the Applied AI Audit prompt into a project for Claude Code,
# Cursor and/or GitHub Copilot.
#
#   curl -fsSL https://raw.githubusercontent.com/nickdesjardins/applied-ai-audit/main/scripts/install.sh | bash -s -- --claude
#   bash scripts/install.sh --all --dir /path/to/project      (from a clone)
#
# Run with --help for every option.
#
# Where the files come from:
#   - Run as the file scripts/install.sh of a clone of the repository, without
#     --ref: the integration files are copied from that clone.
#   - Otherwise (piped through curl | bash, or --ref given): they are downloaded
#     from "$APPLIED_AI_AUDIT_RAW_BASE/<ref>/integrations/...".
#
# Environment:
#   APPLIED_AI_AUDIT_RAW_BASE   Download base URL, without the ref. Default:
#                               https://raw.githubusercontent.com/nickdesjardins/applied-ai-audit
#                               Override it to install from a mirror, or to test
#                               the download path against a local HTTP server.
#
# Every file is fetched and checked (non-empty, starts with "---") before
# anything is written. The script writes only the selected target files and
# their parent directories inside the project directory. It never uses sudo.
#
# Exit status: 0 on success (skipped files included), 1 on error, 2 on usage error.

if [ -z "${BASH_VERSION:-}" ]; then
  echo "error: this installer needs bash (for example: curl -fsSL <url> | bash -s -- --claude)" >&2
  exit 1
fi

set -eu

DEFAULT_RAW_BASE="https://raw.githubusercontent.com/nickdesjardins/applied-ai-audit"

# Path of this script when it runs as a file; empty when it is piped or passed
# to bash -c. Read here, at top level: inside a function bash reports the
# pseudo-names "main" (piped) or "environment" (bash -c) instead.
script_path="${BASH_SOURCE[0]:-}"

# Global so the EXIT trap can still see it after main returns.
tmp_dir=""

usage() {
  cat <<'EOF'
Install the Applied AI Audit prompt into a project.

Usage:
  install.sh [--claude] [--cursor] [--copilot] [--all] [options]

Targets (at least one is required; any combination works):
  --claude      Claude Code command     -> .claude/commands/audit-ai.md
  --cursor      Cursor rule             -> .cursor/rules/applied-ai-audit.mdc
  --copilot     GitHub Copilot prompt   -> .github/prompts/audit-ai.prompt.md
  --all         All three

Options:
  --ref <ref>   Git branch or tag to download from (default: main).
                Giving --ref always downloads, even from inside a clone.
  --dir <dir>   Project directory to install into (default: current directory).
  --force       Overwrite target files that differ from the new version.
  -h, --help    Show this help and exit.

Environment:
  APPLIED_AI_AUDIT_RAW_BASE   Download base URL (mirror or testing override).

Exit status: 0 on success (skipped files included), 1 on error, 2 on usage error.
EOF
}

warn() {
  printf 'warning: %s\n' "$*" >&2
}

die() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

usage_error() {
  printf 'error: %s\n' "$*" >&2
  printf "Run 'install.sh --help' for usage.\n" >&2
  exit 2
}

# selected <target>: true when the target was requested on the command line.
selected() {
  case "$1" in
    claude) [ "$want_claude" -eq 1 ] ;;
    cursor) [ "$want_cursor" -eq 1 ] ;;
    copilot) [ "$want_copilot" -eq 1 ] ;;
    *) return 1 ;;
  esac
}

# Integration file inside the repository, for each target.
target_source() {
  case "$1" in
    claude) printf '%s\n' "integrations/claude-code/audit-ai.md" ;;
    cursor) printf '%s\n' "integrations/cursor/applied-ai-audit.mdc" ;;
    copilot) printf '%s\n' "integrations/copilot/audit-ai.prompt.md" ;;
  esac
}

# Destination inside the project directory, for each target.
target_dest() {
  case "$1" in
    claude) printf '%s\n' ".claude/commands/audit-ai.md" ;;
    cursor) printf '%s\n' ".cursor/rules/applied-ai-audit.mdc" ;;
    copilot) printf '%s\n' ".github/prompts/audit-ai.prompt.md" ;;
  esac
}

# How to invoke the audit once the target is installed.
target_hint() {
  case "$1" in
    claude) printf '%s\n' "  Claude Code:     type /audit-ai" ;;
    cursor) printf '%s\n' "  Cursor:          reference @applied-ai-audit in the chat" ;;
    copilot) printf '%s\n' "  GitHub Copilot:  type /audit-ai in Copilot Chat (VS Code prompt files)" ;;
  esac
}

# download <url> <file>: curl first, wget as a fallback.
download() {
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$1" -o "$2"
  else
    wget -qO- "$1" >"$2"
  fi
}

# Refuse anything that is not a frontmatter file (an HTML error page, an empty
# body, a truncated response), so it can never be written into a project.
validate() {
  if [ ! -s "$1" ]; then
    die "empty file from $2; nothing was installed"
  fi
  first_line=""
  IFS= read -r first_line <"$1" || true
  case "$first_line" in
    ---*) ;;
    *) die "unexpected content from $2 (expected a file starting with ---); nothing was installed" ;;
  esac
}

# stage <target>: copy or download the integration file into the temp dir.
stage() {
  rel_source=$(target_source "$1")
  staged="$tmp_dir/$1"
  if [ "$mode" = "local" ]; then
    origin="$local_root/$rel_source"
    if [ ! -f "$origin" ]; then
      die "missing file in the clone: $origin"
    fi
    cp "$origin" "$staged"
  else
    origin="$raw_base/$ref/$rel_source"
    if ! download "$origin" "$staged"; then
      die "download failed: $origin; nothing was installed"
    fi
  fi
  validate "$staged" "$origin"
}

# preflight <target>: the destination must be a regular file or not exist yet,
# and its two parent directories (for example .claude and .claude/commands)
# must be directories or not exist yet.
preflight() {
  rel_dest=$(target_dest "$1")
  dest="$project_abs/$rel_dest"
  parent_dir="${dest%/*}"
  for dir_path in "${parent_dir%/*}" "$parent_dir"; do
    if [ -e "$dir_path" ] && [ ! -d "$dir_path" ]; then
      die "$dir_path exists and is not a directory; nothing was installed"
    fi
  done
  if [ -e "$dest" ] && [ ! -f "$dest" ]; then
    die "$dest exists and is not a regular file; nothing was installed"
  fi
}

# install_one <target>: move the staged file into place, or report why not.
install_one() {
  rel_dest=$(target_dest "$1")
  dest="$project_abs/$rel_dest"
  staged="$tmp_dir/$1"
  if [ -f "$dest" ]; then
    if cmp -s "$staged" "$dest"; then
      status="unchanged"
      unchanged_count=$((unchanged_count + 1))
    elif [ "$force" -eq 1 ]; then
      mv -f "$staged" "$dest"
      status="updated"
      updated_count=$((updated_count + 1))
    else
      status="skipped"
      skipped_count=$((skipped_count + 1))
      warn "$rel_dest differs from the version being installed (local edits or another release); left untouched (rerun with --force to overwrite)"
    fi
  else
    mkdir -p "${dest%/*}"
    mv -f "$staged" "$dest"
    status="installed"
    installed_count=$((installed_count + 1))
  fi
  printf '  %-9s  %s\n' "$status" "$rel_dest"
  if [ "$status" != "skipped" ]; then
    hints="$hints$(target_hint "$1")
"
  fi
}

main() {
  want_claude=0
  want_cursor=0
  want_copilot=0
  ref="main"
  ref_given=0
  project_dir="."
  force=0

  while [ "$#" -gt 0 ]; do
    case "$1" in
      --claude) want_claude=1 ;;
      --cursor) want_cursor=1 ;;
      --copilot) want_copilot=1 ;;
      --all)
        want_claude=1
        want_cursor=1
        want_copilot=1
        ;;
      --ref)
        if [ "$#" -lt 2 ]; then
          usage_error "--ref needs a value"
        fi
        ref="$2"
        ref_given=1
        shift
        ;;
      --ref=*)
        ref="${1#--ref=}"
        ref_given=1
        ;;
      --dir)
        if [ "$#" -lt 2 ]; then
          usage_error "--dir needs a value"
        fi
        project_dir="$2"
        shift
        ;;
      --dir=*) project_dir="${1#--dir=}" ;;
      --force) force=1 ;;
      -h | --help)
        usage
        exit 0
        ;;
      *) usage_error "unknown option: $1" ;;
    esac
    shift
  done

  if [ "$want_claude$want_cursor$want_copilot" = "000" ]; then
    usage >&2
    exit 2
  fi

  case "$ref" in
    "" | -* | *..* | *[!A-Za-z0-9._/-]*) usage_error "invalid --ref value: '$ref'" ;;
  esac

  if [ -z "$project_dir" ] || [ ! -d "$project_dir" ]; then
    usage_error "project directory not found: '$project_dir'"
  fi
  project_abs=$(CDPATH='' cd -- "$project_dir" && pwd) || die "cannot enter $project_dir"

  # Copy from a clone only when this script is itself <root>/scripts/install.sh
  # of a tree that holds the prompt. A piped run never qualifies.
  mode="download"
  local_root=""
  if [ "$ref_given" -eq 0 ] && [ -n "$script_path" ] && [ -f "$script_path" ]; then
    case "$script_path" in
      */*) script_dir="${script_path%/*}" ;;
      *) script_dir="." ;;
    esac
    candidate=$(CDPATH='' cd -- "$script_dir/.." 2>/dev/null && pwd) || candidate=""
    if [ -n "$candidate" ] && [ -f "$candidate/prompts/applied-ai-audit.md" ] &&
      [ "$candidate/scripts/install.sh" -ef "$script_path" ]; then
      local_root="$candidate"
      mode="local"
    fi
  fi

  raw_base="${APPLIED_AI_AUDIT_RAW_BASE:-$DEFAULT_RAW_BASE}"
  raw_base="${raw_base%/}"
  if [ "$mode" = "download" ]; then
    if ! command -v curl >/dev/null 2>&1 && ! command -v wget >/dev/null 2>&1; then
      die "neither curl nor wget is installed; install one of them, or run this script from a clone"
    fi
  fi

  tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/applied-ai-audit.XXXXXX") || die "cannot create a temporary directory"
  trap 'if [ -n "$tmp_dir" ]; then rm -rf "$tmp_dir"; fi' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  printf 'Applied AI Audit installer\n'
  if [ "$mode" = "local" ]; then
    printf 'Source:  local clone at %s\n' "$local_root"
  else
    printf 'Source:  %s/%s\n' "$raw_base" "$ref"
  fi
  printf 'Project: %s\n\n' "$project_abs"

  # Fetch and check everything first, so a failure leaves the project untouched.
  for target in claude cursor copilot; do
    if selected "$target"; then
      stage "$target"
    fi
  done
  for target in claude cursor copilot; do
    if selected "$target"; then
      preflight "$target"
    fi
  done

  installed_count=0
  updated_count=0
  unchanged_count=0
  skipped_count=0
  hints=""
  for target in claude cursor copilot; do
    if selected "$target"; then
      install_one "$target"
    fi
  done

  printf '\nSummary: %s installed, %s updated, %s unchanged, %s skipped\n' \
    "$installed_count" "$updated_count" "$unchanged_count" "$skipped_count"
  if [ "$skipped_count" -gt 0 ]; then
    printf 'Skipped files were left as they are. Rerun with --force to overwrite them.\n'
  fi
  if [ -n "$hints" ]; then
    printf '\nRun the audit:\n%s' "$hints"
  fi
}

main "$@"
