#!/usr/bin/env bash
#
# Install the Future AGI skills into an agent skills directory.
#
# The canonical location is <root>/.agents/skills/<name>/SKILL.md, which most
# agents read directly (Codex, Cursor, Gemini CLI, opencode, Copilot). Claude
# Code reads .claude/skills, so --agent claude adds a symlink there.
#
# Usage:
#   ./install.sh [--global] [--link] [--agent NAME]... [--skill NAME]...
#
#   --global        Install into ~/.agents/skills instead of ./.agents/skills
#   --link          Symlink skills instead of copying (tracks repo updates)
#   --agent NAME    Also expose the skills to an agent-specific directory.
#                   Repeatable. Supported: claude, gemini, qwen, copilot, opencode.
#   --skill NAME    Install only this skill. Repeatable. Default: all skills.
#   --list          List the available skills and exit.
#   -h, --help      Show this help.
#
# A skill directory or link that was not created by this script is left in place.
# Copies made by this script are replaced on the next run, local edits included.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_SRC="$SCRIPT_DIR/skills"
MARKER=".futureagi-skills"

scope_root="$PWD"
use_link=false
agents=()
only=()

usage() { sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --global) scope_root="$HOME"; shift ;;
    --link) use_link=true; shift ;;
    --agent) [[ $# -ge 2 ]] || { echo "error: --agent needs a value" >&2; exit 1; }; agents+=("$2"); shift 2 ;;
    --skill) [[ $# -ge 2 ]] || { echo "error: --skill needs a value" >&2; exit 1; }; only+=("$2"); shift 2 ;;
    --list) for d in "$SKILLS_SRC"/*/; do echo "$(basename "$d")"; done; exit 0 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown argument: $1" >&2; usage >&2; exit 1 ;;
  esac
done

[[ -d "$SKILLS_SRC" ]] || { echo "error: skills directory not found at $SKILLS_SRC" >&2; exit 1; }

wanted() {
  [[ ${#only[@]} -eq 0 ]] && return 0
  local s; for s in "${only[@]}"; do [[ "$s" == "$1" ]] && return 0; done
  return 1
}

for name in "${only[@]:-}"; do
  [[ -z "$name" || -f "$SKILLS_SRC/$name/SKILL.md" ]] || { echo "error: no skill named '$name' (try --list)" >&2; exit 1; }
done

canonical_dir="$scope_root/.agents/skills"
mkdir -p "$canonical_dir"
installed=0

for skill_path in "$SKILLS_SRC"/*/; do
  [[ -f "$skill_path/SKILL.md" ]] || continue
  name="$(basename "$skill_path")"
  wanted "$name" || continue
  dest="$canonical_dir/$name"

  if [[ -L "$dest" ]]; then
    # Replace our own link or a broken one; leave a link to somebody else's folder alone.
    if [[ -e "$dest" && ! "$dest" -ef "$skill_path" ]]; then
      echo "skip    $dest links to $(readlink "$dest"), not to this repository" >&2
      continue
    fi
    rm -f "$dest"
  elif [[ -d "$dest" ]]; then
    if [[ -f "$dest/$MARKER" ]]; then
      rm -rf "$dest"
    else
      echo "skip    $dest exists and was not installed by this script" >&2
      continue
    fi
  fi

  if $use_link; then
    ln -s "${skill_path%/}" "$dest"
    echo "linked  $dest -> ${skill_path%/}"
  else
    cp -R "${skill_path%/}" "$dest"
    touch "$dest/$MARKER"
    echo "copied  $dest"
  fi
  installed=$((installed + 1))
done


agent_dir_for() {
  case "$1" in
    claude) echo ".claude" ;;
    gemini) echo ".gemini" ;;
    qwen) echo ".qwen" ;;
    copilot) echo ".copilot" ;;
    opencode) echo ".opencode" ;;
    codex|cursor) echo "note: $1 reads .agents/skills directly; no alias needed" >&2; echo "" ;;
    *) echo "warning: unknown agent '$1'; skipping" >&2; echo "" ;;
  esac
}

for agent in "${agents[@]:-}"; do
  [[ -n "$agent" ]] || continue
  agent_dir="$(agent_dir_for "$agent")"
  [[ -n "$agent_dir" ]] || continue
  target="$scope_root/$agent_dir/skills"
  if [[ -L "$target" && ( ! -e "$target" || "$target" -ef "$canonical_dir" ) ]]; then
    rm -f "$target"
  elif [[ -d "$target" ]]; then
    # The agent already has its own skills directory: link each skill into it.
    for skill_path in "$canonical_dir"/*/; do
      name="$(basename "$skill_path")"
      [[ -d "$SKILLS_SRC/$name" ]] && wanted "$name" || continue
      link="$target/$name"
      if [[ -e "$link" && ! -L "$link" ]]; then
        echo "skip    $link exists and is not a symlink" >&2
        continue
      fi
      ln -sfn "$canonical_dir/$name" "$link"
      echo "aliased $link -> $canonical_dir/$name"
    done
    continue
  fi
  mkdir -p "$scope_root/$agent_dir"
  ln -s "../.agents/skills" "$target"   # relative, so that it survives a commit or a moved project
  echo "aliased $target -> $canonical_dir"
done

echo "Done. $installed skill(s) installed under $canonical_dir"
echo "Next: connect the Future AGI MCP server (https://api.futureagi.com/mcp); see skills/futureagi/references/mcp-setup.md"
