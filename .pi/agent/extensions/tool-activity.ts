import type {
  ExtensionAPI,
  ExtensionContext,
  Theme,
  ThemeBg,
  ToolRenderers,
  ToolRenderResultOptions,
} from "@earendil-works/pi-coding-agent";
import { Box, Container, Text, type Component } from "@earendil-works/pi-tui";
import { homedir } from "node:os";

/**
 * Replaces per-call tool rows with one calm activity line above the editor that tallies tool
 * calls, elapsed time, failures, and the call currently running. Tool rows stay hidden; ctrl+o
 * (pi's tool-output expansion) reveals every row in the transcript, including earlier ones.
 */

const WIDGET_KEY = "tool-activity";
const TICK_MS = 250;
const MAX_PREVIEW_WIDTH = 48;

type RunningCall = {
  toolName: string;
  preview: string;
  parentToolCallId?: string;
};

function oneLine(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}

function shorten(text: string, max: number): string {
  if (text.length <= max) return text;
  return `${text.slice(0, max - 1)}…`;
}

function shortenHome(text: string): string {
  const home = homedir();
  if (text === home) return "~";
  if (text.startsWith(`${home}/`)) return `~${text.slice(home.length)}`;
  return text;
}

function firstString(input: Record<string, unknown>, keys: string[]): string {
  for (const key of keys) {
    const value = input[key];
    if (typeof value === "string" && value) return value;
  }
  return "";
}

function callPreview(toolName: string, args: unknown): string {
  if (!args || typeof args !== "object") return "";
  const input = args as Record<string, unknown>;
  let raw = "";
  switch (toolName) {
    case "bash":
    case "powershell":
      raw = firstString(input, ["command"]);
      break;
    case "read":
    case "edit":
    case "write":
      raw = firstString(input, ["path", "file_path"]);
      break;
    case "grep":
    case "find":
      raw = firstString(input, ["pattern"]);
      break;
    case "ls":
      raw = firstString(input, ["path"]) || ".";
      break;
    default:
      raw = firstString(input, ["command", "query", "pattern", "path", "file_path"]);
      break;
  }
  if (!raw) return "";
  return shorten(shortenHome(oneLine(raw)), MAX_PREVIEW_WIDTH);
}

function formatElapsed(ms: number, running: boolean): string {
  const safe = Math.max(0, ms);
  if (safe < 1000) return running ? "<1s" : `${Math.max(1, Math.round(safe))}ms`;
  const seconds = safe / 1000;
  return running ? `${Math.floor(seconds)}s` : `${seconds.toFixed(1)}s`;
}

type RenderResultFn = NonNullable<ToolRenderers["renderResult"]>;
type RenderContext = Parameters<RenderResultFn>[3];

type RowState = {
  toolActivity?: {
    box?: Box;
    baseCall?: Component;
    baseResult?: Component;
  };
};

type ResultContent = { type?: string; text?: string };
type ToolResult = { content?: ResultContent[] };

function textOf(result: ToolResult): string {
  const content = Array.isArray(result.content) ? result.content : [];
  return content
    .filter((c) => c && c.type === "text" && typeof c.text === "string")
    .map((c) => c.text as string)
    .join("\n");
}

/** Matches pi's fallback header for tools that define no call renderer. */
function fallbackHeader(toolName: string, args: unknown, theme: Theme): string {
  const header = theme.fg("toolTitle", theme.bold(toolName));
  if (args == null) return header;
  const entries: Array<[string, unknown]> =
    typeof args === "object" && !Array.isArray(args)
      ? Object.entries(args as Record<string, unknown>)
      : [["args", args]];
  if (entries.length === 0) return header;
  const pairs = entries
    .map(([key, value]) => `${key}=${JSON.stringify(value) ?? String(value)}`)
    .join(" ");
  const preview = pairs.length > 72 ? `${pairs.slice(0, 71)}…` : pairs;
  return `${header} ${theme.fg("muted", preview)}`;
}

function createRevealBox(theme: Theme, outputPad: number, bgToken: ThemeBg): Box {
  const box = new Box(1, 1, (text) => theme.bg(bgToken, text));
  box.setPaddingX(outputPad);
  return box;
}

function resultBg(context: RenderContext): ThemeBg {
  if (context.isPartial) return "toolPendingBg";
  if (context.isError) return "toolErrorBg";
  return "toolSuccessBg";
}

/**
 * Shell and codemode renderers keep their `Took`/`Elapsed` interval in `context.state.interval`
 * and only clear it when a final result reaches the base renderer. Hidden rows skip the base
 * renderer, so clear it here when collapsing or while hidden.
 */
function clearBaseTimer(context: RenderContext) {
  const state = context.state as { interval?: ReturnType<typeof setInterval> } | undefined;
  if (state?.interval !== undefined) {
    clearInterval(state.interval);
    state.interval = undefined;
  }
}

export default function (pi: ExtensionAPI) {
  let calls = 0;
  let failed = 0;
  let turnActive = false;
  let runStartedAt: number | undefined;
  let settledAt: number | undefined;
  const running = new Map<string, RunningCall>();
  let ticker: ReturnType<typeof setInterval> | undefined;
  let lastLine: string | undefined;
  let activeCtx: ExtensionContext | undefined;

  pi.registerToolRenderer((toolName, next) => {
    const base = next();
    const baseCall = base?.renderCall;
    const baseResult = base?.renderResult;

    const rowFor = (context: RenderContext) => {
      const state = context.state as RowState;
      return (state.toolActivity ??= {});
    };

    const renderBaseCall = (
      args: any,
      theme: Theme,
      context: RenderContext,
      row: NonNullable<RowState["toolActivity"]>,
    ): Component => {
      if (!baseCall) return new Text(fallbackHeader(toolName, args, theme), 0, 0);
      try {
        return baseCall(args, theme, { ...context, lastComponent: row.baseCall });
      } catch (error) {
        if (row.baseCall === undefined) throw error;
        return baseCall(args, theme, { ...context, lastComponent: undefined });
      }
    };

    const renderBaseResult = (
      result: any,
      options: ToolRenderResultOptions,
      theme: Theme,
      context: RenderContext,
      row: NonNullable<RowState["toolActivity"]>,
    ): Component | undefined => {
      if (baseResult) {
        try {
          return baseResult(result, options, theme, {
            ...context,
            lastComponent: row.baseResult,
          });
        } catch (error) {
          if (row.baseResult === undefined) throw error;
          return baseResult(result, options, theme, {
            ...context,
            lastComponent: undefined,
          });
        }
      }
      const text = textOf(result as ToolResult);
      if (!text) return undefined;
      const color = context.isError ? "error" : "toolOutput";
      return new Text(
        text
          .split("\n")
          .map((line) => theme.fg(color, line))
          .join("\n"),
        0,
        0,
      );
    };

    const renderers: ToolRenderers = {
      // Self shell lets both the hidden row (zero lines) and the revealed row (our Box) bypass
      // pi's hard-coded row frame; hidden rows must render nothing at all.
      renderShell: "self",
      renderCall(args, theme, context) {
        const row = rowFor(context);
        // Each display pass rebuilds the row; a box from an earlier pass must not be mistaken
        // for the current call slot if this pass's call renderer fails.
        row.box = undefined;
        if (!context.expanded) {
          clearBaseTimer(context);
          return new Container();
        }
        const box = createRevealBox(theme, context.outputPad, "toolPendingBg");
        const call = renderBaseCall(args, theme, context, row);
        row.baseCall = call;
        box.addChild(call);
        row.box = box;
        return box;
      },
      renderResult(result, options, theme, context) {
        if (!options.expanded) {
          clearBaseTimer(context);
          return new Container();
        }
        const row = rowFor(context);
        // The TUI renders the call slot first, so its box already exists. HTML export calls
        // renderCall collapsed, so build a box here to keep the header next to the output.
        const hadBox = row.box !== undefined;
        const box = row.box ?? createRevealBox(theme, context.outputPad, resultBg(context));
        if (!hadBox) {
          const call = renderBaseCall(context.args, theme, context, row);
          row.baseCall = call;
          box.addChild(call);
          row.box = box;
        }
        const resultComponent = renderBaseResult(result, options, theme, context, row);
        if (baseResult && resultComponent) row.baseResult = resultComponent;
        box.setBgFn((text) => theme.bg(resultBg(context), text));
        if (resultComponent) box.addChild(resultComponent);
        return hadBox ? new Container() : box;
      },
    };
    return renderers;
  });

  const stopTicker = () => {
    if (ticker !== undefined) {
      clearInterval(ticker);
      ticker = undefined;
    }
  };

  const buildLine = (ctx: ExtensionContext, active: boolean): string | undefined => {
    if (calls === 0) return undefined;
    const theme = ctx.ui.theme;
    const end = active ? Date.now() : (settledAt ?? Date.now());
    const elapsed = runStartedAt === undefined ? 0 : end - runStartedAt;
    const parts: string[] = [];
    parts.push(
      `${theme.fg(active ? "accent" : "success", "●")} ${theme.fg("toolOutput", `${calls} tool ${calls === 1 ? "call" : "calls"}`)}`,
    );
    if (failed > 0) parts.push(theme.fg("error", `${failed} failed`));
    parts.push(theme.fg("muted", formatElapsed(elapsed, active)));
    if (active) {
      const entries = [...running.entries()];
      // Nested calls (codemode children) are not parallel with their waiting parent; only
      // leaf calls count toward the parallel indicator.
      const leaves = entries.filter(
        ([id]) => !entries.some(([, other]) => other.parentToolCallId === id),
      );
      const current = (leaves[leaves.length - 1] ?? entries[entries.length - 1])?.[1];
      if (current) {
        let label = theme.fg("toolTitle", current.toolName);
        if (current.preview) label += theme.fg("muted", `: ${current.preview}`);
        if (leaves.length > 1) label += theme.fg("muted", ` +${leaves.length - 1}`);
        parts.push(label);
      }
    }
    return parts.join(theme.fg("muted", " · "));
  };

  const render = (ctx: ExtensionContext, active: boolean) => {
    if (!ctx.hasUI) return;
    activeCtx = ctx;
    const line = buildLine(ctx, active);
    if (line === lastLine) return;
    lastLine = line;
    ctx.ui.setWidget(WIDGET_KEY, line === undefined ? undefined : [line]);
    if (line !== undefined && active && ticker === undefined) {
      ticker = setInterval(() => {
        if (activeCtx) render(activeCtx, true);
      }, TICK_MS);
    }
  };

  const reset = (ctx?: ExtensionContext) => {
    calls = 0;
    failed = 0;
    turnActive = false;
    runStartedAt = undefined;
    settledAt = undefined;
    running.clear();
    stopTicker();
    lastLine = undefined;
    if (ctx?.hasUI) ctx.ui.setWidget(WIDGET_KEY, undefined);
  };

  pi.on("session_start", async (_event, ctx) => reset(ctx));

  pi.on("agent_start", async (_event, ctx) => {
    reset(ctx);
    turnActive = true;
    runStartedAt = Date.now();
    activeCtx = ctx;
  });

  pi.on("tool_execution_start", async (event, ctx) => {
    // Late nested starts after the turn settled must not pollute a later turn.
    if (!turnActive) return;
    runStartedAt ??= Date.now();
    calls++;
    running.set(event.toolCallId, {
      toolName: event.toolName,
      preview: callPreview(event.toolName, event.args),
      parentToolCallId: event.parentToolCallId,
    });
    render(ctx, true);
  });

  pi.on("tool_execution_end", async (event, ctx) => {
    if (!turnActive || !running.delete(event.toolCallId)) return;
    if (event.isError) failed++;
    render(ctx, true);
  });

  pi.on("agent_settled", async (_event, ctx) => {
    turnActive = false;
    running.clear();
    settledAt = Date.now();
    stopTicker();
    render(ctx, false);
  });

  pi.on("session_shutdown", async (_event, ctx) => {
    stopTicker();
    if (ctx.hasUI) ctx.ui.setWidget(WIDGET_KEY, undefined);
  });
}
