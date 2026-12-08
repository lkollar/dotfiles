"""Print tab-separated title and subtitle rows for Rex's usage picker."""
import fcntl
import json
import math
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import termios
import tty
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

# Rex may launch with a shorter PATH than an interactive shell.
CLI = (shutil.which("codexbar") or
       shutil.which("codexbar", path="/opt/homebrew/bin:/usr/local/bin"))
PROVIDERS = ("codex", "claude")


def countdown(window, now):
    stamp = window.get("resetsAt")
    if stamp:
        reset = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        minutes = max(0, math.ceil((reset - now).total_seconds() / 60))
        hours, minutes = divmod(minutes, 60)
        days, hours = divmod(hours, 24)
        duration = f"{days}d {hours}h" if days else f"{hours}h {minutes}m" if hours else f"{minutes}m"
        return f"Resets in {duration}"
    return window.get("resetDescription") or "Reset time unavailable"


def rows(provider):
    name = provider.title()
    command = [CLI, "usage", "--provider", provider, "--format", "json"]
    if provider == "claude":
        command.extend(["--source", "cli"])
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=25)
        payload = next(p for p in json.loads(result.stdout) if p.get("provider") == provider)
        usage = payload.get("usage") or {}
        labels = payload.get("rateWindowLabels") or {}
        report = []
        now = datetime.now(timezone.utc)
        for key, default in (("primary", "Session"), ("secondary", "Weekly"), ("tertiary", "Additional limit")):
            window = usage.get(key) or {}
            if window.get("usedPercent") is None:
                continue
            left = min(100, max(0, 100 - window["usedPercent"]))
            filled = math.floor(left / 5 + 0.5)
            bar = list("█" * filled + "░" * (20 - filled))
            detail = countdown(window, now)
            pace = ((payload.get("pace") or {}).get(key) or {}).get("expectedUsedPercent")
            if pace is not None:
                expected_left = min(100, max(0, 100 - pace))
                bar.insert(round(expected_left / 5), "│")
                detail += f" · Pace mark {expected_left:.0f}% left"
            label = labels.get(key) or default
            report.append((f"{name} · {label} · {left:.0f}% left", "".join(bar) + "   " + detail))
        credits = (payload.get("resetCredits") or {}).get("available")
        if credits is not None:
            report.append((f"{name} · Reset credits", f"{credits} available"))
        if report:
            return report
    except (OSError, ValueError, TypeError, StopIteration, subprocess.TimeoutExpired):
        pass
    return [(f"{name} · Unavailable", "CodexBar returned no quota data")]


def refresh():
    cache = Path.home() / "Library/Caches/rex-ai-usage"
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    report_file = cache / "report"
    with (cache / "refresh.lock").open("a") as lock:
        # A second panel must wait for the in-flight writer before reading the report.
        fcntl.flock(lock, fcntl.LOCK_EX)
        if report_file.exists() and time.time() - report_file.stat().st_mtime < 60:
            return
        with ThreadPoolExecutor(max_workers=len(PROVIDERS)) as pool:
            reports = list(pool.map(rows, PROVIDERS))
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=cache, delete=False) as out:
            print(int(time.time()), file=out)
            for report in reports:
                for title, subtitle in report:
                    print(title, subtitle, sep="\t", file=out)
        os.replace(out.name, report_file)


def show_pane():
    report = Path.home() / "Library/Caches/rex-ai-usage/report"

    def draw(status):
        try:
            stamp, *rows = report.read_text().splitlines()
            updated = time.strftime("%H:%M", time.localtime(int(stamp)))
        except (FileNotFoundError, ValueError):
            rows, updated = [], ""
        lines = []
        previous_provider = None
        for row in rows:
            label, _, detail = row.partition("\t")
            provider = label.partition(" · ")[0]
            if previous_provider and provider != previous_provider:
                lines.append("")
            previous_provider = provider
            if detail.startswith(("█", "░", "│")):
                detail = detail.replace("Resets in ", "Reset ").replace("Pace mark ", "Pace ")
                lines.extend([label, detail])
            else:
                lines.append(f"{label} · {detail}")
        lines.append("")
        lines.append(" · ".join(filter(None, [updated, status, "Esc to close"])))
        print("\033[H\033[2J" + "\n".join(lines), end="", flush=True)

    stale = CLI is not None and (not report.exists() or time.time() - report.stat().st_mtime >= 60)
    if CLI is None:
        print("\033[H\033[2JCodexBar CLI not found\n\nEsc to close", end="", flush=True)
    else:
        draw("Refreshing…" if stale else "")
    worker = None
    if stale:
        worker = subprocess.Popen([sys.executable, __file__], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  start_new_session=True)
    fd = sys.stdin.fileno()
    previous = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        while True:
            if worker is not None and worker.poll() is not None:
                draw("Refresh failed" if worker.returncode else "")
                worker = None
            ready, _, _ = select.select([fd], [], [], 0.2 if worker else None)
            if ready and os.read(fd, 1) in (b"", b"\x1b", b"q"):
                return
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, previous)


if __name__ == "__main__":
    if sys.argv[1:] == ["--pane"]:
        show_pane()
    elif CLI is None:
        sys.exit("CodexBar CLI not found")
    else:
        refresh()
