return {
  cmd = { 'mise', 'exec', '--', 'srb', 'tc', '--lsp' },
  filetypes = { 'ruby' },
  root_dir = function(bufnr, on_dir)
    -- Only projects that use sorbet: srb exits with an error anywhere else.
    -- Checked at the buffer's root, so it doesn't depend on where nvim started
    local root = vim.fs.root(bufnr, { 'Gemfile', '.git' })
    if root and vim.uv.fs_stat(vim.fs.joinpath(root, 'sorbet', 'config')) then
      on_dir(root)
    end
  end,
}
