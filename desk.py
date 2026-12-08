"""Market Desk command line.

  desk.py serve              start the service and dashboard (does nothing if already running)
  desk.py collect [name]     fetch data once (all feeds, or one)
  desk.py run <job>          run one Claude job now: morning, hourly, close, gold, review
  desk.py preview <job>      show what that job would be told, without running Claude
  desk.py status             feeds, usage and recent runs
  desk.py browser-script     write the read-only Marwadi tab script, with this PC's token in it
"""
import os
import sys
from pathlib import Path

if sys.stdout is None:  # pythonw has no console
    sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
else:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from desk import analyst, core, engine, server, service, sources  # noqa: E402


def main(argv: list[str]) -> int:
    what, arg = (argv + ["serve", ""])[:2] if argv else ("serve", "")
    if what == "serve":
        service.serve()
    elif what == "collect":
        for name in [arg] if arg in sources.COLLECTORS else sources.COLLECTORS:
            count = sources.collect(name)
            print(f"{name:10} {'FAILED (see data/desk.log)' if count is None else count}")
    elif what == "run" and arg in core.config()["claude"]["jobs"]:
        print(analyst.run_job(arg, forced=True))
        last = core.one("SELECT * FROM runs ORDER BY id DESC LIMIT 1")
        print(last["note"] or "", "| tokens", last["tokens"], "| usage", analyst.usage())
    elif what == "preview" and arg in core.config()["claude"]["jobs"]:
        print(analyst.scorecard() if arg == "review" else analyst.context(arg))
    elif what == "status":
        for feed in engine.feed_health():
            print(f"feed {feed['name']:10} {'STALE ' + str(feed['error'] or '') if feed['stale'] else 'ok'}")
        print("usage", analyst.usage())
        for r in core.rows("SELECT * FROM runs ORDER BY id DESC LIMIT 8"):
            print(core.now_ist(r["started"]).strftime("%d %b %H:%M"), r["job"], r["status"], r["note"] or "")
    elif what == "browser-script":
        template = (core.ROOT / "browser" / "marwadi-capture.template.js").read_text(encoding="utf-8")
        target = core.DATA / "marwadi-capture.user.js"
        target.write_text(template.replace("__TOKEN__", server.capture_token())
                          .replace("__PORT__", str(core.config()["port"])), encoding="utf-8")
        print(target)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
