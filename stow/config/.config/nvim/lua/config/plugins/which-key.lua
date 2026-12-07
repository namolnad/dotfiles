return function()
  local wk = require('which-key')
  wk.setup {}
  wk.add({
    { '<leader>l', group = 'Plugins (vim.pack)' },
    { '<leader>c', group = 'Code' },
    { '<leader>f', group = 'Find' },
  })
  vim.keymap.set('n', '<leader>?', function()
    wk.show({ global = false })
  end, { desc = 'WhichKey: Buffer Local Keymaps' })
end
