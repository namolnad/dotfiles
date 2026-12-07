--- Whether the project around `bufnr` configures ruff: a ruff.toml, or a
--- [tool.ruff] table in pyproject.toml.
---@param bufnr integer
---@return boolean
local function has_ruff_config(bufnr)
  if vim.fs.root(bufnr, { 'ruff.toml', '.ruff.toml' }) then
    return true
  end
  local root = vim.fs.root(bufnr, 'pyproject.toml')
  if not root then
    return false
  end
  local ok, lines = pcall(vim.fn.readfile, vim.fs.joinpath(root, 'pyproject.toml'))
  if not ok then
    return false
  end
  for _, line in ipairs(lines) do
    if line:match '^%[tool%.ruff[%].]' then
      return true
    end
  end
  return false
end

-- Filetypes that format on save only when the project opts in, and then never
-- through the LSP: otherwise saving any file in a repo that doesn't use the
-- formatter would reformat all of it
local opt_in = {
  swift = function(bufnr)
    return vim.fs.root(bufnr, '.swiftformat') ~= nil
  end,
  python = has_ruff_config,
}

return function()
  require('conform').setup {
    format_on_save = function(bufnr)
      if vim.g.disable_autoformat or vim.b[bufnr].disable_autoformat then
        return
      end
      local project_opts_in = opt_in[vim.bo[bufnr].filetype]
      if project_opts_in then
        if not project_opts_in(bufnr) then
          return
        end
        return { timeout_ms = 500, lsp_format = 'never' }
      end
      return { timeout_ms = 500, lsp_format = 'fallback' }
    end,
    formatters_by_ft = {
      lua = { 'stylua' },
      javascript = { 'prettierd', 'prettier', stop_after_first = true },
      ruby = { 'rubocop' },
      yaml = { 'prettier' },
      eruby = { 'erb_format' },
      go = { 'gofmt' },
      swift = { 'swiftformat' },
      python = { 'ruff_format' },
    },
  }

  -- Same formatters as format-on-save, falling back to the LSP's
  vim.keymap.set('n', '<leader>cf', function()
    require('conform').format { lsp_format = 'fallback' }
  end, { desc = 'Conform: [C]ode [F]ormat' })

  vim.api.nvim_create_user_command('FormatDisable', function(args)
    if args.bang then
      vim.b.disable_autoformat = true
    else
      vim.g.disable_autoformat = true
    end
  end, {
    desc = 'Disable autoformat-on-save',
    bang = true,
  })
  vim.api.nvim_create_user_command('FormatEnable', function()
    vim.b.disable_autoformat = false
    vim.g.disable_autoformat = false
  end, {
    desc = 'Re-enable autoformat-on-save',
  })
  vim.keymap.set('n', '<leader>F', function()
    vim.b.disable_autoformat = not vim.b.disable_autoformat
    -- :FormatDisable (no bang) still wins over this buffer toggle
    local state = vim.b.disable_autoformat and 'disabled'
      or vim.g.disable_autoformat and 'disabled globally (:FormatEnable to undo)'
      or 'enabled'
    print('Format-on-save: ' .. state)
  end, { desc = 'Conform: Toggle format-on-save' })
end
