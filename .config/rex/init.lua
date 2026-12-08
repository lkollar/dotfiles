local SHELL = "com.superlogical.terminal.shell"
local AGENTS = { claude = "claude", codex = "codex" }

local function resume_action(name, title, command)
  rex.action{
    name = name,
    title = title,
    category = "Coding Agents",
    description = "Pick a saved conversation from the focused terminal's directory.",
    run = function(ctx)
      assert(ctx.block_id, "Focus a terminal in the worktree first.")
      local process = assert(rex.block.call("com.superlogical.terminal", "process"))
      local cwd = process.foreground and process.foreground.cwd
      assert(cwd, "Cannot read this terminal's directory. Focus its shell tab and retry.")

      return assert(rex.session.new_window{
        window_label = title,
        layout = rex.layout.block{
          flavor = SHELL,
          options = { cwd = cwd, command = command },
        },
      })
    end,
  }
end

resume_action("resume_claude", "Resume Claude Code", { AGENTS.claude, "--resume" })
resume_action("resume_codex", "Resume Codex", { AGENTS.codex, "resume" })

-- Use the focused session's host. With no session open, start locally.
local function host_command(ctx, argv, opts)
  local exec = rex.exec
  if ctx.session_id then
    exec = assert(rex.exec.session, "This Rex version cannot run commands on the session host.")
  end
  local result = assert(exec(argv, opts))
  local output = result.output or result.stdout
  if not result.ok then
    local detail = result.stderr or ""
    if detail == "" then detail = output end
    if detail == "" then detail = argv[1] .. " exited with status " .. result.code end
    error(detail, 0)
  end
  return output
end

local function host_home(ctx)
  local home = host_command(ctx, { "printenv", "HOME" }):gsub("[\r\n]+$", "")
  assert(home:match("^/[^\r\n]*$"), "Cannot read HOME on the Rex host.")
  return home
end

local function git_repos(ctx, home)
  local output = host_command(ctx, { "find", home .. "/src", "-mindepth", "2", "-maxdepth", "2", "-name", ".git" })
  local items = {}
  for path in output:gmatch("[^\r\n]+") do
    local dir = path:gsub("/%.git$", "")
    table.insert(items, { id = dir, title = dir:match("[^/]+$"), subtitle = "~" .. dir:sub(#home + 1), icon = "folder" })
  end
  table.sort(items, function(a, b) return a.title < b.title end)
  return items
end

local function slug(s)
  return (s:lower():gsub("[^%w]+", "-"):gsub("^-+", ""):gsub("-+$", ""))
end

local function thread_layout(cwd, agent)
  return rex.layout.horizontal(0.65,
    rex.layout.block{ flavor = SHELL, label = "Agent", options = { cwd = cwd, command = { AGENTS[agent] } } },
    rex.layout.vertical(0.6,
      rex.layout.block{ flavor = SHELL, label = "Diff", options = { cwd = cwd, command = { "lazygit" } } },
      rex.layout.block{ flavor = SHELL, label = "Terminal", options = { cwd = cwd } }))
end

rex.action{
  name = "new_thread",
  title = "New Agent Thread…",
  category = "Coding Agents",
  description = "Pick a repo, name the thread, open an agent in a fresh worktree.",
  run = function(ctx)
    local home = host_home(ctx)
    local repo = rex.ui.pick{ title = "Project", placeholder = "Filter repos", items = git_repos(ctx, home) }
    if repo == nil then return end
    local name = rex.ui.input{ title = "Thread name", placeholder = "fix-login-redirect", confirm = "Next" }
    if name == nil or name == "" then return end
    local branch = slug(name)
    assert(branch:find("%w"), "Use a thread name with letters or numbers.")
    local where = rex.ui.pick{
      title = "Where",
      items = {
        { id = "worktree", title = "New worktree", subtitle = "branch " .. branch, icon = "branch" },
        { id = "local", title = "Local checkout", subtitle = repo, icon = "folder" },
      },
    }
    if where == nil then return end
    local agent = rex.ui.pick{ title = "Agent", items = { "claude", "codex" } }
    if agent == nil then return end

    local project = repo:match("[^/]+$")
    local cwd = repo
    if where == "worktree" then
      cwd = home .. "/.rex-worktrees/" .. project .. "/" .. branch
      host_command(ctx, { "git", "worktree", "add", "-b", branch, cwd }, { cwd = repo, timeout = 120 })
    end

    local s, err = rex.call("session.create", {
      label = project .. "/" .. branch,
      initial_windows = { { window_label = branch, layout = thread_layout(cwd, agent) } },
    })
    if err ~= nil then error(err, 0) end
    rex.client.queue("session.select", { session_id = s.session_id })
    return { session_id = s.session_id, cwd = cwd }
  end,
}

rex.action{
  name = "close_thread",
  title = "Close Agent Thread…",
  category = "Coding Agents",
  description = "Close this session and remove its worktree (branch kept).",
  run = function(ctx)
    local p = rex.block.call("com.superlogical.terminal", "process")
    local cwd = p and p.foreground and p.foreground.cwd
    local ok = rex.ui.pick{ title = "Close thread " .. (cwd or "") .. "?", items = { "Close", "Cancel" } }
    if ok ~= "Close" then return end
    if cwd then
      local worktrees = host_home(ctx) .. "/.rex-worktrees/"
      if cwd:sub(1, #worktrees) == worktrees then
        local root = host_command(ctx, { "git", "rev-parse", "--show-toplevel" }, { cwd = cwd })
        root = root:gsub("[\r\n]+$", "")
        assert(root:sub(1, #worktrees) == worktrees, "Worktree is outside " .. worktrees)
        host_command(ctx, { "git", "worktree", "remove", root }, { cwd = root, timeout = 120 })
      end
    end
    local _, err = rex.call("session.destroy", { session_id = ctx.session_id })
    if err then error(err, 0) end
  end,
}

rex.bind("shift+cmd+n", "new_thread")

rex.action{
  name = "ai_usage",
  title = "Show AI Usage…",
  category = "Coding Agents",
  description = "Show remaining Codex and Claude quota from CodexBar.",
  run = function(ctx)
    local script = os.getenv("HOME") .. "/.config/rex/ai-usage.py"
    return assert(rex.session.new_layer{
      window_id = ctx.window_id,
      bounds = { 0.29, 0.365, 0.42, 0.27 },
      focus = true,
      layout = rex.layout.block{
        flavor = SHELL, label = "AI usage",
        options = { command = { "/usr/bin/python3", script, "--pane" }, shell = "none",
                    exit = { on_completion = true } },
      },
    })
  end,
}

rex.bind("cmd+u", "ai_usage")

-- Match Herdr Desktop's pane shortcuts.
rex.bind("cmd+h", "pane.focus.left")
rex.bind("cmd+j", "pane.focus.down")
rex.bind("cmd+k", "pane.focus.up")
rex.bind("cmd+l", "pane.focus.right")
rex.bind("shift+cmd+[Minus]", "pane.split.down")
rex.bind("shift+cmd+[Backslash]", "pane.split.right")
rex.bind("shift+cmd+w", "pane.close")

-- Keep the session picker accessible after assigning Cmd-K to pane focus.
rex.bind("alt+cmd+k", "session.switch")
