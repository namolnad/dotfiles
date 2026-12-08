-- Rex configuration, migrated from tmux, WezTerm and iTerm2.

-- tmux (~/.config/tmux/tmux.conf), prefix ctrl+space
rex.bind("ctrl+space>ctrl+space", "pane.send_key", { key = "ctrl+space" })
rex.bind("alt+[", "client.tab.previous")
rex.bind("alt+]", "client.tab.next")
rex.bind("ctrl+space>shift+\\", "pane.split", { direction = "right" })
rex.bind("ctrl+space>-", "pane.split", { direction = "down" })
rex.bind("ctrl+space>h", "pane.focus", { direction = "left" })
rex.bind("ctrl+space>j", "pane.focus", { direction = "down" })
rex.bind("ctrl+space>k", "pane.focus", { direction = "up" })
rex.bind("ctrl+space>l", "pane.focus", { direction = "right" })
rex.bind("ctrl+space>r", "client.config.reload")

-- WezTerm (~/.config/wezterm/wezterm.lua)
rex.bind("ctrl+enter", "pane.send_key", { key = "ctrl+e" })
rex.bind("shift+cmd+r", "client.config.reload")

-- iTerm2 GlobalKeyMap
rex.bind("cmd+right", "pane.focus_next")
rex.bind("cmd+left", "pane.focus_previous")
rex.bind("shift+cmd+right", "client.tab.move", { direction = "forward" })
rex.bind("shift+cmd+left", "client.tab.move", { direction = "backward" })

-- iTerm2 profile Keyboard Map: VT220-style control characters on ctrl+digit
rex.bind("ctrl+2", "pane.send_key", { key = "ctrl+space" })
rex.bind("ctrl+3", "pane.send_key", { key = "esc" })
rex.bind("ctrl+4", "pane.send_key", { key = "ctrl+\\" })
rex.bind("ctrl+5", "pane.send_key", { key = "ctrl+]" })
rex.bind("ctrl+6", "pane.send_key", { key = "ctrl+shift+6" })
rex.bind("ctrl+7", "pane.send_key", { key = "ctrl+/" })
rex.bind("ctrl+8", "pane.send_key", { key = "backspace" })
rex.bind("ctrl+-", "pane.send_key", { key = "ctrl+/" })
