# Proposal: a simpler AeroSpace setup

Status: proposal only, nothing here is built. Written 2026-12-16 against
AeroSpace 0.22.2. Background and sources: the window-manager research report
of the same date (in `namolnad/control`, `state/files/window-managers-2026-12-16.md`).

Today's config has four contexts (P, W, L, D). Each is a binding mode that
repeats the whole binding block, giving 12 context workspaces plus 12 global
ones, with about 40 `on-window-detected` rules. Every rule can also move a
window you didn't mean to move, and every copied block can drift. The aim is
fewer workspaces, fewer rules, and one key that leads to everything else, with
the keys shown on screen.

## 1. About five workspaces

| Option | Shape | For | Against |
|---|---|---|---|
| A. Five by purpose (recommended) | `T` terminal, `B` browsers, `C` comms (Mail, Calendar, Slack, Messages, Zoom, FaceTime), `N` notes and AI, `S` everything else (1Password, dev tools, Finder, media) | One binding block, no modes; about 10 rules; letters you already use | Browser profiles share `B` |
| B. Five, keep contexts for browsers only | As A, but `B` becomes `P-B`/`W-B`/`L-B`/`D-B` behind a `B` then letter step | Profiles stay apart | Brings back one 4x block, smaller than today's |
| C. Numbered 1 to 5 | `alt-1`..`alt-5`, no fixed meaning | Simplest to configure | Loses the letter names; context keys `alt-1`..`alt-4` would need moving |

**Recommendation: A.** Inside `B`, use accordion layout so each profile window
is one title-bar's width away, and use the `alt-w` hints to jump straight to
one. Keep the Safari and Chrome title rules, all sending to `B`, so a profile
window still lands in the browser workspace. If after a week the profiles are
too mixed, move to B. Keep `alt-tab` (back and forth) and `alt-w` as the main
ways around.

## 2. A leader key with a which-key overlay

| Option | How | For | Against |
|---|---|---|---|
| A. AeroSpace mode plus our own overlay (recommended) | `alt-space` enters a `leader` mode (and sub-modes). A small Swift panel, a sibling of `window-hints.swift`, runs `aerospace subscribe mode-changed`, reads the mode's bindings from `aerospace config --get mode --json`, and lists them while the mode is not `main` | Bindings live in one place (`aerospace.toml`); no new app or permission; the hints code already reads modes and draws panels | We build and keep a small tool (a few hundred lines) |
| B. Leader Key app (mikker/LeaderKey) | Its own key tree that runs `aerospace …` commands | Ready-made, shows the next keys at each level | A second config to keep in step with AeroSpace's; its author has moved on to a successor (Tuna) |
| C. Hammerspoon RecursiveBinder | Lua key tree with a helper bar | Flexible | A whole new runtime for one feature |
| D. Karabiner sublayers (like Tab+W today) | Hyper sublayers | Already installed | Can't draw an overlay, so nothing to show the keys |

**Recommendation: A.** Suggested tree, all one key after `alt-space`:
`w` hints, `p` place next window (section 3), `c` center stage (section 4),
`l` layouts (`l 3` three across, `l 1` one right plus two stacked left, `l b`
balance), `r` resize, `f` fullscreen, `esc` back to main. The overlay waits
about a third of a second before drawing, so a key sequence you already know
never flashes a panel.

## 3. "Place the next window" mode in window-hints.swift

0.22.0 added `layout floating --for-next-detected-window`. The scheduled layout
applies before the `on-window-detected` callbacks run, so with the floating
guard at the top of those callbacks (added in this PR) the new window is not
routed anywhere. It opens floating over the tiles without reflowing them.

| Option | Trigger | For | Against |
|---|---|---|---|
| A. On request (recommended) | `leader p` runs `layout floating --for-next-detected-window` and starts `window-hints place`, which waits on `aerospace subscribe window-detected` for the window | Only prompts when you asked; dialogs and popups never prompt | One key before opening the app |
| B. Every new tiled window | A catch-all `on-window-detected` callback runs `window-hints.sh place "$AEROSPACE_WINDOW_ID"` | Never forget to place | Prompts for every window, including ones the rules already place well; a prompt when you're typing |
| C. Don't build it | Open, then move with `alt-shift-w` swap | Nothing to build | Every new window reflows first, which is the thing to avoid |

**Recommendation: A.** The `place` mode, once the window arrives: letters on the
visible tiles, as the swap mode draws them, plus a ring for "other workspace"
(the existing shift-ring) and `space` for "leave it floating". Pressing a tile's
letter tiles the new window (`layout tiling --window-id`), then uses the
existing swap planning to move it into that tile's slot. A timeout, or `esc`,
tiles it where AeroSpace would have put it. If no window arrives within about
ten seconds, the mode gives up and clears the scheduled layout by scheduling
`tiling`.

## 4. Center stage: float and center

AeroSpace has no scratchpad yet (issue #272 is open). A floated window sits
above the tiles and leaves them where they are, and floating it again tiles it
back where it was.

| Option | How | For | Against |
|---|---|---|---|
| A. Float, then Rectangle centers it (recommended) | `leader c` = `['layout floating tiling', 'exec-and-forget open -g rectangle://execute-action?name=almost-maximize']` | Works today; one key toggles in and out; Rectangle is already installed | Rectangle stays installed, for this one job |
| B. Float, then window-hints sets the frame | The Swift tool sets the window's frame through the Accessibility API | No Rectangle | window-hints would need Accessibility permission, which it avoids on purpose today |
| C. Fullscreen instead | `aerospace fullscreen` | Built in | Covers the whole screen; no margin to see the tiles behind |

**Recommendation: A**, with `center-half` on a second key for a narrower stage.
As written, the binding also runs Rectangle when toggling back to tiled. A
short script that runs the Rectangle action only when
`aerospace list-windows --focused --format '%{window-layout}'` says `floating`
keeps Rectangle off tiled windows. With this, Rectangle
only ever acts on windows that were floated on purpose, which keeps it out of
the way of AeroSpace's tiled frames, where it caused the wrong-window maximize.

## Order of work

1. Workspaces (section 1). It mostly deletes config, and makes the rest smaller.
2. Leader mode without the overlay, then the overlay.
3. Center stage (a binding and a small script).
4. Place mode (the most code; builds on the hints tool).

Each step is its own PR, and each can be tried for a few days before the next.
