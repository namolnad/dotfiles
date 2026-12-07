-- Python types, definitions, references and hover. basedpyright finds the
-- project's .venv on its own; lint diagnostics come from ruff (lsp/ruff.lua).
---@type vim.lsp.Config
return {
  cmd = { 'basedpyright-langserver', '--stdio' },
  filetypes = { 'python' },
  root_markers = {
    'pyrightconfig.json',
    'pyproject.toml',
    'setup.py',
    'setup.cfg',
    'requirements.txt',
    'Pipfile',
    '.git',
  },
  settings = {
    basedpyright = {
      analysis = {
        -- basedpyright's own default ('recommended') reports so much on
        -- untyped code that the diagnostics drown out the ones that matter
        typeCheckingMode = 'standard',
        autoSearchPaths = true,
        useLibraryCodeForTypes = true,
        diagnosticMode = 'openFilesOnly',
      },
    },
  },
}
