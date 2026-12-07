-- Python lint diagnostics and fixes. Formatting on save goes through conform,
-- and only where the project configures ruff (plugins/conform.lua).
---@type vim.lsp.Config
return {
  cmd = { 'ruff', 'server' },
  filetypes = { 'python' },
  root_markers = { 'pyproject.toml', 'ruff.toml', '.ruff.toml', '.git' },
  on_attach = function(client)
    -- basedpyright's hover has the types; ruff's only explains lint codes
    client.server_capabilities.hoverProvider = false
  end,
}
