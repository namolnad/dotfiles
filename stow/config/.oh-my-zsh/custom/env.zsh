#   ---------------------------
#   ENVIRONMENT VARIABLES
#   ---------------------------

export DEFAULT_USER='danloman'
export CODE_DIR="$HOME/Developer"
export DOTFILES="$HOME/Developer/dotfiles"
export XDG_CONFIG_HOME="${HOME}/.config"

#   ---------------------------
#   KEY BINDINGS
#   ---------------------------

if [ "$0" != "bash" ]; then
  bindkey '^ ' forward-word
  bindkey '^[[[CE' end-of-line
fi

# Updates editor information when the keymap changes.
function zle-keymap-select zle-line-init {
    # change cursor shape in iTerm2
    case $KEYMAP in
        vicmd) print -n -- "\E]50;CursorShape=0\C-G";; # block cursor
        viins|main) print -n -- "\E]50;CursorShape=1\C-G";; # line cursor
    esac

    zle reset-prompt
    zle -R
}

function zle-line-finish {
    print -n -- "\E]50;CursorShape=0\C-G" # block cursor
}

zle -N zle-line-init
zle -N zle-line-finish
zle -N zle-keymap-select

#   ---------------------------
#   PATH
#   ---------------------------

export PATH="$PATH:/usr/local/opt"

#   ---------------------------
#   BREW
#   ---------------------------
eval "$(/opt/homebrew/bin/brew shellenv)"
# brew shellenv puts Homebrew first; user-installed tools go back ahead of it.
[[ -d $HOME/.local/bin ]] && path=("$HOME/.local/bin" $path)

#   ---------------------------
#   GO
#   ---------------------------
export GOPATH="${HOME}/.go"
export GOROOT="$(brew --prefix golang)/libexec"
export PATH="$PATH:${GOPATH}/bin:${GOROOT}/bin"

mkdir -p "${GOPATH}"


#   ---------------------------
#   1Password
#   ---------------------------
# eval "$(op signin)"

#   ---------------------------
#   Github CLI completion
#   ---------------------------
_evalcache gh completion -s zsh

#   ---------------------------
#   RIPGREP
#   ---------------------------
export RIPGREP_CONFIG_PATH="${XDG_CONFIG_HOME}/ripgrep/config"

iterm2_print_user_vars() {
  iterm2_set_user_var pwd $(pwd)
}

#   ---------------------------
#   ZSH
#   ---------------------------

setopt nocorrectall; setopt correct

#   ---------------------------
#   EDITORS
#   ---------------------------

# Preferred editor for local and remote sessions
if [[ -n $SSH_CONNECTION ]]; then
  export EDITOR='vim'
else
  export EDITOR='nvim'
fi
# This seems to be required to make `v` delegate to nvim
export vim='nvim'

#   ---------------------------
#   FZF SETUP
#   ---------------------------

[ -f ~/.fzf.zsh ] && source ~/.fzf.zsh
export FZF_DEFAULT_OPS='--extended'
# Every fzf entry point (fzf, Ctrl-T, Alt-C, **<Tab>) lists files the way nvim's
# telescope does: gitignored files still show up (.env, CLAUDE.local.md, ...)
# and only this junk is skipped. Keep the list in step with
# ~/.config/nvim/lua/config/modules/telescope/ignore.lua.
_fzf_fd=(fd --hidden --follow --no-ignore-vcs
  --exclude .git --exclude node_modules --exclude .DS_Store --exclude tmp
  --exclude .vim/undodir --exclude .local/share/mise
  --exclude Alfred.alfredpreferences --exclude app/assets/builds
  --exclude .build --exclude '*.app' --exclude /build)
export FZF_DEFAULT_COMMAND="${(j: :)${(@q)_fzf_fd}} --type f"
export FZF_CTRL_T_COMMAND="${(j: :)${(@q)_fzf_fd}}"
export FZF_ALT_C_COMMAND="${(j: :)${(@q)_fzf_fd}} --type d"
# **<Tab> completion; without these it uses fzf's walker, which skips nothing
_fzf_compgen_path() { "${_fzf_fd[@]}" . "$1" }
_fzf_compgen_dir() { "${_fzf_fd[@]}" --type d . "$1" }

#   ---------------------------
#   YAZI
#   ---------------------------

function y() {
	local tmp="$(mktemp -t "yazi-cwd.XXXXXX")"
	yazi "$@" --cwd-file="$tmp"
	if cwd="$(cat -- "$tmp")" && [ -n "$cwd" ] && [ "$cwd" != "$PWD" ]; then
		builtin cd -- "$cwd"
	fi
	rm -f -- "$tmp"
}

#   ---------------------------
#   CLAUDECODE
#   ---------------------------
# Effort defaults live in ~/.claude/settings.json (modelSettings), not here: an
# exported CLAUDE_CODE_EFFORT_LEVEL overrides /effort for a whole session, and a
# long-running shell keeps whatever value it started with.
