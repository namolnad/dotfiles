# `stow/config/.zshenv`: incidents and measurements

The rules and their reasons live in the comments of `stow/config/.zshenv`.
This file keeps the evidence behind them: what was observed, when, and how to
check it again. Each entry is one observation at one time, not a standing
fact. If one is in doubt, re-run it rather than citing it.

## Incidents

### Homebrew missing from PATH over ssh (recorded 2026-09-18, aebd267)

A setup script run as `ssh host 'cmd'` reported "ollama: NOT INSTALLED" about
a machine with Ollama installed and running, because `/opt/homebrew/bin` was
missing from the PATH of a shell that was neither interactive nor a login
shell. That shell reads `~/.zshenv` and nothing else. Fixed in aebd267 by
putting Homebrew on PATH in `.zshenv`.

### `/usr/local/bin` missing from PATH over ssh (recorded 2026-09-18, d40bbfd)

`ssh mini 'ollama list'` came back "command not found" about a machine with
Ollama running and 35GB of models on it. Ollama.app's CLI is
`/usr/local/bin/ollama`; `/usr/local/bin` is on `/etc/paths`, but
`path_helper` only runs from `/etc/zprofile`, which a non-login shell never
sources. Fixed in d40bbfd by adding `/usr/local/bin` in `.zshenv`.

## Startup cost of `brew shellenv` (recorded 2026-09-18, aebd267)

- `eval "$(brew shellenv)"` cost about 14ms, because it runs `brew`, a bash
  script, as a subprocess.
- With it, zsh startup went from about 4ms to about 16ms: four times over.

That is why `.zshenv` writes out the exports `brew shellenv` emits instead of
calling it. The numbers are one machine on one day; they will vary with
hardware and Homebrew version.

### Re-measuring

Time the shell as scripts and ssh commands get it (non-interactive, non-login):

```sh
# Quick check
time zsh -c exit

# Better, if hyperfine is installed
hyperfine --warmup 5 'zsh -c exit'

# The cost of the alternative, for comparison
hyperfine --warmup 5 'zsh -c exit' 'zsh -c "eval \"\$(brew shellenv)\"; exit"'
```

To check the PATH a remote command sees:

```sh
ssh <host> 'echo $PATH'
```

and that the written-out exports still match Homebrew's own:

```sh
brew shellenv
```
