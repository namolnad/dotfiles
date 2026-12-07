-- :SwiftBuildServer [scheme] writes a buildServer.json beside the nearest
-- .xcworkspace or .xcodeproj, through `xcode-build-server config`, so
-- sourcekit-lsp can index an Xcode project. Without a scheme it offers the
-- project's schemes to pick from.
--
-- xcode-build-server reads compiler flags from Xcode's build logs, so the
-- scheme has to be built once afterwards (in Xcode or with xcodebuild) before
-- definitions and references work across files.
local M = {}

--- The nearest Xcode bundle above `path`: a workspace when there is one beside
--- the project, since it carries the project's package dependencies too.
---@param path string
---@return { flag: string, bundle: string, dir: string }?
local function find_bundle(path)
  local dir = vim.fs.root(path, function(name)
    return name:match '%.xcodeproj$' ~= nil or name:match '%.xcworkspace$' ~= nil
  end)
  if not dir then
    return nil
  end
  for _, kind in ipairs { { 'xcworkspace', '-workspace' }, { 'xcodeproj', '-project' } } do
    local found = vim.fn.glob(vim.fs.joinpath(dir, '*.' .. kind[1]), false, true)
    if #found > 0 then
      return { flag = kind[2], bundle = vim.fs.basename(found[1]), dir = dir }
    end
  end
end

---@param target { flag: string, bundle: string, dir: string }
---@param scheme string
local function write_config(target, scheme)
  vim.system(
    { 'xcode-build-server', 'config', '-scheme', scheme, target.flag, target.bundle },
    { cwd = target.dir, text = true },
    vim.schedule_wrap(function(out)
      if out.code ~= 0 then
        vim.notify('xcode-build-server failed:\n' .. (out.stderr or ''), vim.log.levels.ERROR)
        return
      end
      vim.notify(('Wrote %s/buildServer.json for %s. Build the scheme once, then :lsp restart'):format(target.dir, scheme))
    end)
  )
end

---@param target { flag: string, bundle: string, dir: string }
---@param on_choice fun(scheme: string)
local function pick_scheme(target, on_choice)
  vim.system(
    { 'xcodebuild', '-list', '-json', target.flag, target.bundle },
    { cwd = target.dir, text = true },
    vim.schedule_wrap(function(out)
      if out.code ~= 0 then
        vim.notify('xcodebuild -list failed:\n' .. (out.stderr or ''), vim.log.levels.ERROR)
        return
      end
      local ok, list = pcall(vim.json.decode, out.stdout or '')
      local info = ok and (list.workspace or list.project) or nil
      local schemes = info and info.schemes or {}
      if #schemes == 0 then
        vim.notify('No schemes found in ' .. target.bundle, vim.log.levels.ERROR)
        return
      end
      vim.ui.select(schemes, { prompt = 'Scheme for buildServer.json' }, function(scheme)
        if scheme then
          on_choice(scheme)
        end
      end)
    end)
  )
end

function M.setup()
  vim.api.nvim_create_user_command('SwiftBuildServer', function(args)
    local start = vim.api.nvim_buf_get_name(0)
    local target = find_bundle(start ~= '' and start or vim.fn.getcwd())
    if not target then
      vim.notify('No .xcodeproj or .xcworkspace above this file', vim.log.levels.ERROR)
      return
    end
    if args.args ~= '' then
      write_config(target, args.args)
    else
      pick_scheme(target, function(scheme)
        write_config(target, scheme)
      end)
    end
  end, {
    nargs = '?',
    desc = 'Write buildServer.json so sourcekit-lsp can index an Xcode project',
  })
end

return M
