# Runs for EVERY zsh — login, interactive, and, the case this file exists
# for, neither.
#
# `ssh host 'some command'` gets a shell that is neither interactive nor a
# login shell, so it reads this file and nothing else: not ~/.zshrc, not
# ~/.zprofile. Anything a remote script needs on PATH has to be set here, or
# it is simply not there — and the failure is quiet. Incidents and startup
# measurements behind this file: docs/zshenv.md.
#
# This file must stay cheap, and that rules out the obvious spelling. Every
# zsh a script spawns pays for it: `eval "$(brew shellenv)"` runs brew, a
# bash script, as a subprocess, which costs several times zsh's own startup,
# in a loop, on every host. The exports below are exactly what
# `brew shellenv` emits, written out, and the prefix is the only thing that
# ever changes between machines.
#
# **No aliases, functions or completions here. Ever.** They belong in
# ~/.oh-my-zsh/custom/aliases.zsh, behind the `$CLAUDECODE` guard where the
# ones that misbehave already live.
#
# Being in ~/.zshrc is not by itself what keeps an alias away from an agent:
# Claude Code snapshots the interactive aliases and functions and sources
# them into its own non-interactive shell deliberately, which is why that
# guard had to exist at all. But this file is read by *every* zsh with no
# snapshotting involved, so anything put here reaches every script, every
# ssh command and every tool on every machine, with no guard in front of it
# and no way to opt out.
#
# The line to hold: PATH is a fact about the machine and belongs everywhere.
# An alias is a convenience for a person at a keyboard and belongs only
# where there is one.

# Keep PATH free of duplicates. zsh keeps the *first* occurrence of a
# repeated entry, which is what lets ~/.zprofile put Homebrew back at the
# front rather than appending a second copy.
typeset -U path PATH fpath

# /usr/local/bin is on /etc/paths, and that is not enough. path_helper reads
# /etc/paths from /etc/zprofile, which only a *login* shell sources, so the
# shell `ssh host 'cmd'` gets never sees it: it starts from zsh's compiled-in
# /usr/bin:/bin:/usr/sbin:/sbin and nothing adds the rest. Casks and hand-made
# symlinks live there — Ollama.app's CLI is /usr/local/bin/ollama — and
# without this line they are quietly missing over ssh. The same class of
# quiet failure this file was written for, one directory over.
#
# Added ahead of the system directories but behind Homebrew, which the loop
# below prepends: on an Intel Mac /usr/local/bin *is* the Homebrew prefix and
# `typeset -U` keeps the first occurrence, so the order stays right there too.
[[ -d /usr/local/bin ]] && export PATH="/usr/local/bin${PATH+:$PATH}"

# Apple Silicon first, then Intel, so one file serves both machines.
for _brew_prefix in /opt/homebrew /usr/local; do
  if [[ -x $_brew_prefix/bin/brew ]]; then
    export HOMEBREW_PREFIX="$_brew_prefix"
    export HOMEBREW_CELLAR="$_brew_prefix/Cellar"
    export HOMEBREW_REPOSITORY="$_brew_prefix"
    export PATH="$_brew_prefix/bin:$_brew_prefix/sbin${PATH+:$PATH}"
    export INFOPATH="$_brew_prefix/share/info:${INFOPATH:-}"
    fpath[1,0]="$_brew_prefix/share/zsh/site-functions"
    break
  fi
done
unset _brew_prefix

# If any of the above ever drifts from what Homebrew actually wants, the
# authoritative version is `brew shellenv` — diff against it rather than
# guessing.

# User-installed tools, ahead of Homebrew so a local build wins over a brewed
# one of the same name. Login and interactive shells put Homebrew back in
# front later (~/.zprofile, env.zsh), and each re-asserts this entry after it,
# so the order holds in every shell. Here rather than in ~/.zshrc so agent
# shells and `ssh host 'cmd'` find them too.
[[ -d $HOME/.local/bin ]] && path=("$HOME/.local/bin" $path)

# vips.pc requires libarchive, which Homebrew installs keg-only, so pkg-config
# cannot resolve vips unless libarchive's own pkgconfig directory is searched.
if [[ -n ${HOMEBREW_PREFIX-} && -d ${HOMEBREW_PREFIX-}/opt/libarchive/lib/pkgconfig ]]; then
  typeset -TUx PKG_CONFIG_PATH pkg_config_path
  pkg_config_path=(${pkg_config_path:#} "$HOMEBREW_PREFIX/opt/libarchive/lib/pkgconfig")
fi

# Where pointfreeco routing is on (scripts/bootstrap made this link), point
# GIT_SSH_COMMAND at its ssh wrapper too, not only core.sshCommand. SwiftPM,
# and xcodebuild with system git, run git with their own plain ssh in
# GIT_SSH_COMMAND unless the variable is already set, and git prefers the
# variable over core.sshCommand, so without this they bypass the wrapper. The
# wrapper passes other hosts through unchanged. A value already in the
# environment is left alone. See docs/pointfreeco-ssh.md.
if [[ -z ${GIT_SSH_COMMAND-} && -e $HOME/.config/git/pointfreeco.gitconfig ]]; then
  export GIT_SSH_COMMAND="$HOME/.config/git/pointfreeco/ssh"
fi
