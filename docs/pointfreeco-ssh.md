# pointfreeco over its own SSH key

`stow/config/.config/git/pointfreeco/` lets a Mac fetch `github.com/pointfreeco`
(the private TCA26 package among them) with one dedicated key,
`~/.ssh/pointfreeco_m4_ed25519`, that is offered nowhere else, and offers
nothing else to pointfreeco.

## How it fits together

- `gitconfig` rewrites `git@github.com:pointfreeco/`, `ssh://git@github.com/pointfreeco/`
  and `https://github.com/pointfreeco/TCA26` to `ssh://git@github-pointfreeco/pointfreeco/…`,
  and sets `core.sshCommand` to the `ssh` wrapper. Public pointfreeco packages
  over https are left alone, anonymous as before. The TCA26 rule is a prefix, so
  it would also catch a repo named `TCA26-something`.
- `ssh` (the wrapper) sends only the alias host `github-pointfreeco` to
  `/usr/bin/ssh -F ssh_config -o UserKnownHostsFile=known_hosts`; every other
  host gets plain `ssh` with git's arguments untouched. Any URL can name the
  alias directly (a dependency, a submodule, a remote), and the key
  authenticates as the whole account, so for the alias the wrapper lets
  through only `git-upload-pack` (fetch, ls-remote) of one repo under
  `pointfreeco/`. A push, `git-upload-archive`, another owner, a path with `..`
  or no remote command is refused on stderr, exit 1, before ssh starts.
  `scripts/test-pointfreeco-ssh` checks those cases against a stub ssh.
- `ssh_config` offers the one key, with no agent, keychain, PKCS#11 or
  certificate, and checks the host key strictly against `known_hosts`, GitHub's
  published keys from `https://api.github.com/meta`.
- It's off until `scripts/bootstrap` (step "pointfreeco over its own SSH key")
  finds the key and links `~/.config/git/pointfreeco.gitconfig`, which git's
  config includes and skips while it's missing. The same step turns
  `IDEPackageSupportUseBuiltinSCM` off, so Xcode and xcodebuild resolve packages
  with system git and therefore with these rules. Without the key the step does
  nothing, and if the key goes away it removes the link and that setting.
- `stow/config/.zshenv` also exports `GIT_SSH_COMMAND=~/.config/git/pointfreeco/ssh`
  when the `~/.config/git/pointfreeco.gitconfig` link exists and the variable
  isn't already set. SwiftPM (`swift package resolve`, and xcodebuild with
  system git) runs git with its own `GIT_SSH_COMMAND='ssh -oBatchMode=yes'`
  unless one is already set, and git prefers that variable over
  `core.sshCommand`, so without the export they bypass the wrapper and fail on
  the unknown host `github-pointfreeco`. `core.sshCommand` stays for git run
  outside zsh. Two consequences: on a Mac with the routing on, the variable
  overrides any per-repo `core.sshCommand`; and Xcode launched from the Dock
  doesn't get it (it isn't started from zsh), so fetching TCA26 from the Xcode
  GUI fails, while agents running xcodebuild from a shell work. No LaunchAgent
  sets it for GUI apps.
- That Xcode setting applies to every Xcode project on the Mac, not only the
  ones using pointfreeco: they all resolve packages with system git, so Xcode's
  Accounts https credentials no longer apply and `.gitconfig.private`'s
  rewrites do. Acceptable while Xcode on the M4 is used mainly by agents with
  xcodebuild. Undo with `defaults delete com.apple.dt.Xcode IDEPackageSupportUseBuiltinSCM`;
  the bootstrap step also deletes it when the key is gone.

## Checking it

Once the routing is on:

```sh
git ls-remote --get-url git@github.com:pointfreeco/TCA26.git   # ssh://git@github-pointfreeco/…
/usr/bin/ssh -F ~/.config/git/pointfreeco/ssh_config -G github-pointfreeco | grep -E '^identit'
scripts/test-pointfreeco-ssh                                   # wrapper allows/refuses, stub ssh
GIT_SSH_COMMAND= git -c core.sshCommand='~/.config/git/pointfreeco/ssh -v' \
  ls-remote https://github.com/pointfreeco/TCA26 HEAD 2>&1 | grep -E 'Reading configuration|Offering'
```

The last should read only `pointfreeco/ssh_config` and offer only
`pointfreeco_m4_ed25519`. The same with `git@github.com:apple/swift-collections`
should read `~/.ssh/config` and never mention that key.

For xcodebuild, `-scmProvider system` forces system git whatever the Xcode
setting is.

A push through the alias must be refused by the wrapper, with no ssh output:

```sh
git push ssh://git@github-pointfreeco/pointfreeco/TCA26.git HEAD:refs/heads/x
git ls-remote ssh://git@github-pointfreeco/namolnad/dotfiles.git
```
