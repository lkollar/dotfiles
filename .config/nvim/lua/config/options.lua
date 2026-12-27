-- Options are automatically loaded before lazy.nvim startup
-- Default options that are always set: https://github.com/LazyVim/LazyVim/blob/main/lua/lazyvim/config/options.lua
-- Add any additional options here
vim.g.snacks_animate = false

vim.o.tabstop = 4
vim.o.expandtab = true
vim.o.shiftwidth = 4
vim.o.softtabstop = 4
vim.o.conceallevel = 0

-- Open archives with zip and tar
vim.api.nvim_create_autocmd("BufReadCmd", {
  pattern = {"*.whl", "*.tar.gz", "*.tgz"},
  callback = function()
    local file = vim.fn.expand('<amatch>')

    -- Handle .whl files
    if file:match("%.whl$") then
      vim.cmd("call zip#Browse(expand('<amatch>'))")
    -- Handle .tar.gz and .tgz files
    elseif file:match("%.tar%.gz$") or file:match("%.tgz$") then
      vim.cmd("call tar#Browse(expand('<amatch>'))")
    end
  end,
})

-- Rex can start remote shells without SSH variables.
local use_osc52 = not vim.g.neovide
  and (vim.env.SSH_CONNECTION ~= nil or vim.env.SSH_CLIENT ~= nil or (vim.env.REX_BLOCK or "") ~= "")

local function detect_clipboard_tool()
  local function has(bin)
    return vim.fn.executable(bin) == 1
  end

  if has("pbcopy") and has("pbpaste") then
    return "pbcopy"
  elseif has("win32yank.exe") then
    return "win32yank"
  elseif has("wl-copy") and has("wl-paste") then
    return "wl-clipboard"
  elseif has("xclip") then
    return "xclip"
  elseif has("xsel") then
    return "xsel"
  end

  return nil
end

local function make_paste_fn(tool)
  local function parse_clipboard_text(text)
    local linewise = text:sub(-1) == "\n"
    if linewise then
      text = text:sub(1, -2)
    end

    local lines
    if text == "" then
      lines = { "" }
    else
      lines = vim.split(text, "\n", { plain = true })
    end

    return lines, linewise and "V" or "v"
  end

  if tool == "pbcopy" then
    return function()
      local text = vim.fn.system("pbpaste")
      return parse_clipboard_text(text)
    end
  elseif tool == "win32yank" then
    return function()
      local text = vim.fn.system({ "win32yank.exe", "-o", "--lf" })
      return parse_clipboard_text(text)
    end
  elseif tool == "wl-clipboard" then
    return function()
      local text = vim.fn.system({ "wl-paste", "-n" })
      return parse_clipboard_text(text)
    end
  elseif tool == "xclip" then
    return function()
      local text = vim.fn.system({ "xclip", "-selection", "clipboard", "-o" })
      return parse_clipboard_text(text)
    end
  elseif tool == "xsel" then
    return function()
      local text = vim.fn.system({ "xsel", "--clipboard", "--output" })
      return parse_clipboard_text(text)
    end
  end

  return function()
    return { "" }, "v"
  end
end

local function make_copy_fn(tool)
  local function format_clipboard_text(lines, regtype)
    local text = table.concat(lines, "\n")
    if regtype == "V" then
      text = text .. "\n"
    end
    return text
  end

  if tool == "pbcopy" then
    return function(lines, regtype)
      vim.fn.system("pbcopy", format_clipboard_text(lines, regtype))
    end
  elseif tool == "win32yank" then
    return function(lines, regtype)
      vim.fn.system({ "win32yank.exe", "-i", "--crlf" }, format_clipboard_text(lines, regtype))
    end
  elseif tool == "wl-clipboard" then
    return function(lines, regtype)
      vim.fn.system({ "wl-copy" }, format_clipboard_text(lines, regtype))
    end
  elseif tool == "xclip" then
    return function(lines, regtype)
      vim.fn.system({ "xclip", "-selection", "clipboard" }, format_clipboard_text(lines, regtype))
    end
  elseif tool == "xsel" then
    return function(lines, regtype)
      vim.fn.system({ "xsel", "--clipboard", "--input" }, format_clipboard_text(lines, regtype))
    end
  end

  return nil
end

local tool = detect_clipboard_tool()
local paste_fn = make_paste_fn(tool)
local copy_fn
if use_osc52 then
  -- Keep deletes local. Explicit clipboard registers already use the provider below.
  vim.opt.clipboard = ""
  copy_fn = require("vim.ui.clipboard.osc52").copy("+")
  vim.api.nvim_create_autocmd("TextYankPost", {
    group = vim.api.nvim_create_augroup("Osc52Yank", { clear = true }),
    callback = function()
      local event = vim.v.event
      if event.operator == "y" and event.regname ~= "+" and event.regname ~= "*" then
        copy_fn(event.regcontents)
      end
    end,
  })
else
  copy_fn = make_copy_fn(tool)
end

if copy_fn then
  vim.g.clipboard = {
    name = use_osc52 and "osc52" or tool,
    copy = {
      ["+"] = copy_fn,
      ["*"] = copy_fn,
    },
    paste = {
      ["+"] = paste_fn,
      ["*"] = paste_fn,
    },
  }
else
  vim.notify("No clipboard tool found (pbcopy, win32yank, wl-clipboard, xclip, xsel)", vim.log.levels.WARN)
end

-- Allow clipboard copy paste in neovide
vim.g.neovide_input_use_logo = 1
vim.api.nvim_set_keymap('', '<D-v>', '+p<CR>', { noremap = true, silent = true})
vim.api.nvim_set_keymap('!', '<D-v>', '<C-R>+', { noremap = true, silent = true})
vim.api.nvim_set_keymap('t', '<D-v>', '<C-R>+', { noremap = true, silent = true})
vim.api.nvim_set_keymap('v', '<D-v>', '<C-R>+', { noremap = true, silent = true})

-- Disable all cursor animations
vim.g.neovide_cursor_animation_length = 0
vim.g.neovide_cursor_trail_size = 0
vim.g.neovide_cursor_animate_in_insert_mode = false
vim.g.neovide_cursor_animate_command_line = false

-- Also disable position + scroll animations (optional but recommended)
vim.g.neovide_position_animation_length = 0
vim.g.neovide_scroll_animation_length = 0
vim.g.neovide_scroll_animation_far_lines = 0
