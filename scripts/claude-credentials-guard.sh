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

# A path inside a credentials folder is allowed only if it's an encrypted file.
check_path() {
  local path="${1%\"}"
  path="${path#\"}"
  path="${path%\'}"
  path="${path#\'}"
  case "$path" in
    *credentials/*|*credentials) ;;
    *) return 0 ;;
  esac
  case "$path" in
    *.enc) return 0 ;;
  esac
  return 1
}

case "$tool" in
  Read|Edit|Write|NotebookEdit)
    path=$(jq -r '.tool_input.file_path // .tool_input.notebook_path // empty' <<<"$input")
    check_path "$path" || deny "Only encrypted *.enc files may be touched inside a credentials folder."
    ;;
  Grep|Glob)
    path=$(jq -r '.tool_input.path // empty' <<<"$input")
    pattern=$(jq -r '.tool_input.pattern // empty' <<<"$input")
    [[ "$path" == *credentials* || ( "$tool" == "Glob" && "$pattern" == *credentials/* ) ]] &&
      deny "Searching inside a credentials folder isn't allowed."
    ;;
  Bash)
    command=$(jq -r '.tool_input.command // empty' <<<"$input")
    [[ "$command" == *credentials:* || "$command" == *RAILS_MASTER_KEY* ]] &&
      deny "Decrypting Rails credentials isn't allowed."
    first_word=$(awk '{print $1}' <<<"$command")
    # Split on whitespace and shell operators, then check each word that names
    # a credentials path. A bare folder is allowed only as a cp/mv/git target.
    for word in $(tr ';|&<>()' '      ' <<<"$command"); do
      case "$word" in
        *credentials/*|*credentials) ;;
        *) continue ;;
      esac
      check_path "$word" && continue
      if [[ "$word" == */credentials/ || "$word" == */credentials ]] &&
         [[ "$first_word" == cp || "$first_word" == mv || "$first_word" == git ]]; then
        continue
      fi
      deny "Only encrypted *.enc files may be touched inside a credentials folder (blocked: $word)."
    done
    ;;
esac
exit 0
