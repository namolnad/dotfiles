-- Swift through the sourcekit-lsp of the selected Xcode (xcode-select), so it
-- matches the toolchain the project builds with.
--
-- SwiftPM packages index in the background into .build/, which gives
-- cross-file definitions and references without building first. Xcode
-- projects need a buildServer.json from xcode-build-server (:SwiftBuildServer)
-- and one build, since sourcekit-lsp can't read a .xcodeproj itself.

--- vim.fs.root markers are matched by name, not glob, so Xcode bundles need a
--- function marker.
---@param name string
---@return boolean
local function is_xcode_bundle(name)
  return name:match '%.xcodeproj$' ~= nil or name:match '%.xcworkspace$' ~= nil
end

---@type vim.lsp.Config
return {
  cmd = { 'xcrun', 'sourcekit-lsp' },
  filetypes = { 'swift' },
  root_dir = function(bufnr, on_dir)
    -- Tried one at a time rather than as one list, so a buildServer.json higher
    -- up wins over a nested Package.swift, and either wins over .git
    for _, marker in ipairs { 'buildServer.json', 'Package.swift', is_xcode_bundle, '.git' } do
      local root = vim.fs.root(bufnr, marker)
      if root then
        return on_dir(root)
      end
    end
  end,
  capabilities = {
    workspace = {
      -- sourcekit-lsp registers file watchers so files created outside the
      -- editor join the index without restarting the server
      didChangeWatchedFiles = { dynamicRegistration = true },
    },
  },
}
