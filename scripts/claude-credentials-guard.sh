#!/bin/bash

# PreToolUse guard for Claude Code: inside any `credentials` folder, only
# encrypted `*.enc` files may be touched, so Claude can copy or move an
# encrypted Rails credentials file but never read a key or a plaintext secret.
# Permission deny rules can't express "everything but *.enc", which is why
# this is a hook. Prints a deny decision as JSON; prints nothing to allow.

set -f
input=$(cat)
tool=$(jq -r '.tool_name // empty' <<<"$input")

deny() {
  jq -n --arg reason "$1" '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: $reason}}'
  exit 0
}

# True if one of the path's components is exactly `credentials`, so names
# like `integration_credentials/` don't count.
in_credentials_dir() {
  case "/$1/" in
    */credentials/*) return 0 ;;
  esac
  return 1
}

# A path inside a credentials folder is allowed only if it's an encrypted file.
check_path() {
  local path="${1%\"}"
  path="${path#\"}"
  path="${path%\'}"
  path="${path#\'}"
  in_credentials_dir "$path" || return 0
  case "$path" in
    *.enc) return 0 ;;
  esac
  return 1
}

deny_path() {
  deny "Only encrypted *.enc files may be touched inside a credentials folder (blocked: $1)."
}

# Refuses a command whose text mentions an unencrypted credentials path
# anywhere. Only words with a slash count as paths.
scan_text() {
  local word
  for word in $(tr ';|&<>()' '       ' <<<"$1"); do
    [[ "$word" == */* ]] || continue
    check_path "$word" || deny_path "$word"
  done
}

case "$tool" in
  Read|Edit|Write|NotebookEdit)
    path=$(jq -r '.tool_input.file_path // .tool_input.notebook_path // empty' <<<"$input")
    check_path "$path" || deny "Only encrypted *.enc files may be touched inside a credentials folder."
    ;;
  Grep|Glob)
    path=$(jq -r '.tool_input.path // empty' <<<"$input")
    pattern=$(jq -r '.tool_input.pattern // empty' <<<"$input")
    if in_credentials_dir "$path" || { [[ "$tool" == Glob ]] && in_credentials_dir "$pattern"; }; then
      deny "Searching inside a credentials folder isn't allowed."
    fi
    ;;
  Bash)
    command=$(jq -r '.tool_input.command // empty' <<<"$input")
    [[ "$command" =~ credentials:(show|edit|diff|fetch) ||"$command" == *RAILS_MASTER_KEY* ]] &&
      deny "Decrypting Rails credentials isn't allowed."
    [[ "$command" == *credentials* ]] || exit 0
    # The parser tells a file argument from a path that is only mentioned.
    # Without a clear answer from it, any mention is refused.
    verdict=$(/usr/bin/python3 -I -S "${BASH_SOURCE[0]%/*}/claude-credentials-guard-command.py" <<<"$command" 2>/dev/null)
    case "$verdict" in
      allow) ;;
      "deny "*) deny_path "${verdict#deny }" ;;
      *) scan_text "$command" ;;
    esac
    ;;
esac
exit 0
