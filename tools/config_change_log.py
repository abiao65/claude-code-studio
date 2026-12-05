"""ConfigChange hook from the studio review (Owner, 20 Nov 2026: "Yes, build"; DETAILS.md step 1, item 8).

Logs every settings change Claude Code sees during a chat (the time, which kind of settings, the file and the chat),
never the file's content, to tools/config_changes.log (ignored by git). It never blocks a change and is silent on
any error. Owner reads the log to see when settings changed under a running chat."""
import json, os, sys, time

LOG = os.environ.get("CONFIG_CHANGE_LOG") or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  "config_changes.log")  # tests point it elsewhere


def main():
    try:
        data = json.loads(sys.stdin.read())
        line = "\t".join([time.strftime("%Y-%m-%d %H:%M:%S"), str(data.get("source", "?")),
                          str(data.get("file_path", "")), str(data.get("session_id", ""))[:8]])
        with open(LOG, "a") as f:
            f.write(line + "\n")
    except Exception:
        return


if __name__ == "__main__":
    main()
