# dotfiles

Dotfiles/dev environment setup/backup

## Machine setup

On a new Mac:

```sh
curl -fsSL https://raw.githubusercontent.com/namolnad/dotfiles/main/scripts/bootstrap | bash
```

It asks for your password once and waits while you add the SSH key it makes to
GitHub; after that it runs on its own and ends with a summary of anything that
failed or needs doing by hand.

Afterwards, from this repo:

- `make update` brings packages, plugins and dotfiles up to date.
- `make bootstrap` does that and re-applies the macOS settings and login items.
- `scripts/bootstrap --dry-run` (with or without `--update`) prints what would change.

Each run is logged to `~/.local/state/dotfiles/`.

To test a change to bootstrap, run `scripts/test-bootstrap` (or name cases:
`scripts/test-bootstrap stow_empty_home`), and never run bootstrap itself
against your own home to try something out. The harness loads bootstrap
as a library (`BOOTSTRAP_LIB=1`) with `HOME` and `BOOTSTRAP_TEST_HOME` set to a
fresh temporary directory, and replaces brew, sudo, defaults, git's network
commands and the rest with stubs that fail. In that mode bootstrap refuses to
run `main`, to re-exec from the clone, or to run any step unless `HOME` is that
temporary directory and not your real home. New tests go in as `case_*` functions in
the harness.

## Neovim code navigation

Language servers start on their own: sourcekit-lsp (Swift), basedpyright and
ruff (Python), ruby-lsp and rubocop (Ruby, plus sorbet where the project has
`sorbet/config`), and ts_ls (TypeScript, once the project has its own
`node_modules/typescript`).

- `gd` definition, `grr` references, `gI` implementations, `K` hover, `gK`
  signature, `<leader>ci` / `<leader>co` incoming / outgoing calls.
- `<leader>ds` document symbols, `<leader>ws` workspace symbols, `<leader>fS`
  workspace symbols for the word under the cursor.
- `<leader>fd` diagnostics, `<leader>e` the one under the cursor.

Swift packages (`Package.swift`) work as they are: sourcekit-lsp indexes them in
the background into `.build/`. An Xcode project needs a `buildServer.json`
first. In nvim, from a file of that project, run `:SwiftBuildServer` (it offers
the schemes) or `:SwiftBuildServer <scheme>`, build that scheme once in Xcode or
with `xcodebuild`, then `:lsp restart`. The file lands beside the
`.xcodeproj`; whether a repo commits or ignores it is that repo's call.

Format on save leaves Swift and Python alone unless the project opts in: a
`.swiftformat` file for swiftformat, or ruff configuration (`ruff.toml` or
`[tool.ruff]` in `pyproject.toml`) for `ruff format`. The language servers
never format on save for these.

## Herdr

`~/.config/herdr-app` is a real folder holding Herdr's own state; the files
of yours under `stow/config/.config/herdr-app` (`keys.json` and
`settings.json`) are linked into it one by one.
Herdr picks up an edit made through one of those links after a few seconds,
not instantly, because it watches the folder and not the link's target; a
`touch -h <link>` or a restart applies it at once. Herdr writes
`settings.json` through its link, so that change shows up in this checkout:
`make update` still fast-forwards past it, and names the file if
`origin/main` changed it too.

`layouts/cockpit.json`, the `cockpit-*` mods and `mods/inbox-opener` are owned
by namolnad/control (`bin/cockpit`, `bin/install`), not dotfiles: bootstrap's
`STOW_IGNORED` keeps stow from linking them even if a copy lands here.
The same goes for hc's templates in `~/.config/herdr-core/templates`: they come
from `templates/hc` in namolnad/control, written by its `bin/install chief`.

## iTerm customizations

Send Ctrl+Enter escape sequence by adding '[[CE' to Keys -> Escape Sequence
