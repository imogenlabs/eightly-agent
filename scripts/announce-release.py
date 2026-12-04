#!/usr/bin/env python3
"""Announce an Eight.ly Agent release in the Imogen Labs Discord.

Copied from Eight.ly OS and the Eight.ly Backup Server (scripts/announce-release.py). Posts one message per
release, built from the release's customer notes (docs/release-notes/<tag>.txt).

    announce-release.py --tag v2.1.2         post it (webhook in DISCORD_WEBHOOK_URL)
    announce-release.py --tag v2.1.2 --print
                                             print the message, post nothing
    announce-release.py --self-test

A missing webhook is a failure, never a skip: a skip that exits 0 is how the
OS went a month with no announcements and nothing red. The webhook URL is never
printed.

Exit status: 0 posted (or printed), 1 not announced.
"""
import argparse
import http.server
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEBHOOK_SETTING = "DISCORD_IMOGENLABS_WEBHOOK"
REPO = "imogenlabs/eightly-agent"
GUIDE_URL = "https://imogenlabs.github.io/eightly-agent/"
STABLE_TAG = re.compile(r"^v[0-9]+\.[0-9]+\.[0-9]+$")
NOTES_URL = "https://github.com/" + REPO + "/blob/main/docs/release-notes/{tag}.txt"
DISCORD_LIMIT = 2000


def notes_checker():
    """The customer-words rules, from scripts/check-release-notes.py."""
    spec = importlib.util.spec_from_file_location(
        "check_release_notes", ROOT / "scripts" / "check-release-notes.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def compose(tag, notes):
    notes_url = NOTES_URL.format(tag=tag)
    head = f"**Eight.ly Agent {tag} is out.**\n\nWhat changed:\n"
    tail = (f"\n\nUpdate the agent on each of your hosts. "
            f"Install and upgrade guide: {GUIDE_URL}")
    lines = [f"- {n}" for n in notes]
    # Discord refuses a message over 2000 characters. Drop whole notes from the
    # end rather than cut one in half, and say how many are left out.
    for keep in range(len(lines), -1, -1):
        body = lines[:keep]
        if keep < len(lines):
            body = body + [f"- And {len(lines) - keep} more: {notes_url}"]
        text = head + "\n".join(body) + tail
        if len(text) <= DISCORD_LIMIT:
            return text
    raise ValueError("the message cannot fit in one Discord post")


def message_problems(text, checker):
    """Anything in the message a customer should not read."""
    # The two links are ours and are checked by being constants, not by words.
    words = re.sub(r"https?://\S+", "", text)
    found = [k.group(0) for k in checker.TICKET_KEY.finditer(words)
             if k.group("project") not in checker.NOT_TICKETS]
    found += checker.COMMIT_HASH.findall(words)
    found += checker.developer_words_in(words)
    return sorted(set(found))


def build(tag, notes_dir):
    """Return (message, None) or (None, reason it cannot be announced)."""
    if not STABLE_TAG.match(tag):
        return None, f"{tag!r} is not a release tag like v2.3.69"
    path = Path(notes_dir) / f"{tag}.txt"
    if not path.is_file():
        return None, f"{path} does not exist, so there is nothing to tell customers"
    checker = notes_checker()
    text = path.read_text(encoding="utf-8")
    found = checker.problems_in(text)
    if found:
        return None, f"{path} is not in customer words: " + "; ".join(
            f"line {n}: {reason}" for n, _, reason in found)
    notes = [line[2:].strip() for _, line in checker.note_lines(text)]
    message = compose(tag, notes)
    bad = message_problems(message, checker)
    if bad:
        return None, "the message carries words a customer should not read: " + ", ".join(bad)
    return message, None


def post(url, message):
    payload = json.dumps({"content": message, "allowed_mentions": {"parse": []}}).encode()
    sep = "&" if "?" in url else "?"
    req = urllib.request.Request(
        url + sep + "wait=true", data=payload, method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "eightly-release-announcer"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read() or b"{}")
            return resp.status, body.get("id", "")
    except urllib.error.HTTPError as e:
        return e.code, e.read(300).decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, ValueError) as e:
        # str(e) can carry the URL's host; the reason's type is enough.
        return 0, type(e).__name__


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tag")
    ap.add_argument("--print", action="store_true", dest="print_only")
    ap.add_argument("--notes-dir", default=str(ROOT / "docs" / "release-notes"))
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if not args.tag:
        ap.error("--tag is required")

    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not url and not args.print_only:
        print(f"::error::{args.tag} was NOT announced: the {WEBHOOK_SETTING} secret is not set on "
              f"{REPO}. Create a webhook in the Imogen Labs announcements channel, add it as "
              f"that repository secret, then run the 'Announce release' workflow with this tag.",
              file=sys.stderr)
        return 1

    message, reason = build(args.tag, args.notes_dir)
    if reason:
        print(f"::error::{args.tag} was NOT announced: {reason}", file=sys.stderr)
        return 1
    if args.print_only:
        print(message)
        return 0

    status, detail = post(url, message)
    if status == 0:
        # No answer is not a refusal: Discord may have saved the message and
        # the confirmation been lost. A blind re-run would post it twice.
        print(f"::error::{args.tag} may or may not have been announced: Discord did not answer "
              f"({detail}). Look in the announcements channel before running this again. If the "
              f"message is there, add <!-- announced in Discord: message ID --> to the {args.tag} "
              f"release body by hand; if it is not, run the workflow again.", file=sys.stderr)
        return 1
    if not 200 <= status < 300:
        print(f"::error::{args.tag} was NOT announced: Discord answered "
              f"{status or 'nothing'} ({detail}). The webhook may have been deleted; "
              f"check the {WEBHOOK_SETTING} secret.", file=sys.stderr)
        return 1
    print(f"Announced {args.tag} in the Imogen Labs announcements channel (message {detail}).")
    # The workflow reads this line to write the receipt into the release.
    print(f"message-id={detail}")
    return 0


class _FakeDiscord(http.server.BaseHTTPRequestHandler):
    status = 200
    seen = []

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        type(self).seen.append((self.path, json.loads(body)))
        self.send_response(type(self).status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"id": "123"}' if type(self).status == 200 else b'{"message": "Unknown Webhook"}')

    def log_message(self, *_):
        pass


def self_test():
    """Run the real script against a fake Discord, and against no secret at all."""
    server = http.server.HTTPServer(("127.0.0.1", 0), _FakeDiscord)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    hook = f"http://127.0.0.1:{server.server_port}/api/webhooks/1/token"
    notes = tempfile.mkdtemp(prefix="announce-notes-")
    good = ("# What changed in v9.9.9\n"
            "- The console keeps working when a host restarts the container it is attached to.\n"
            "- Installs under the app data folder are checked before a container is created.\n")
    Path(notes, "v9.9.9.txt").write_text(good, encoding="utf-8")
    Path(notes, "v9.9.9-rc1.txt").write_text(good, encoding="utf-8")
    Path(notes, "v9.9.8.txt").write_text("- EA-195: wire the release announcer\n", encoding="utf-8")
    Path(notes, "v9.9.5.txt").write_text("- Warns before installing a test build.\n", encoding="utf-8")
    long_note = "- " + "The agent keeps answering while it restarts after an update. " * 6 + "\n"
    Path(notes, "v9.9.7.txt").write_text(long_note * 12, encoding="utf-8")

    bad = 0
    cases = 0

    def run(tag, webhook, status=200):
        _FakeDiscord.status = status
        _FakeDiscord.seen = []
        env = {k: v for k, v in os.environ.items() if k != "DISCORD_WEBHOOK_URL"}
        if webhook is not None:
            env["DISCORD_WEBHOOK_URL"] = webhook
        p = subprocess.run([sys.executable, __file__, "--tag", tag, "--notes-dir", notes],
                           env=env, capture_output=True, text=True)
        return p, list(_FakeDiscord.seen)

    def expect(label, ok, detail):
        nonlocal bad, cases
        cases += 1
        if not ok:
            print(f"::error::self-test {label}: {detail}")
            bad += 1

    for label, webhook in (("no secret", None), ("an empty secret", ""), ("a blank secret", "  ")):
        p, seen = run("v9.9.9", webhook)
        expect(label, p.returncode != 0 and WEBHOOK_SETTING in p.stderr and "NOT announced" in p.stderr
               and not seen, f"exit {p.returncode}, {len(seen)} posts, stderr {p.stderr!r}")

    p, seen = run("v9.9.9", hook)
    msg = seen[0][1] if len(seen) == 1 else {}
    content = msg.get("content", "")
    expect("a release is announced once", p.returncode == 0 and len(seen) == 1,
           f"exit {p.returncode}, {len(seen)} posts, stderr {p.stderr!r}")
    expect("the posted message id is printed for the receipt", "message-id=123" in p.stdout.splitlines(),
           repr(p.stdout))
    expect("the post names the version and links where to get it",
           "Eight.ly Agent v9.9.9 is out" in content and GUIDE_URL in content,
           repr(content))
    expect("the post carries the customer notes",
           all(line[2:] in content for line in good.splitlines() if line.startswith("- ")),
           repr(content))
    expect("the post has no ticket keys, hashes or developer words",
           bool(content) and not message_problems(content, notes_checker()), repr(content))
    expect("the post cannot ping anyone", msg.get("allowed_mentions") == {"parse": []}, repr(msg))
    expect("Discord is asked to confirm the post", bool(seen) and "wait=true" in seen[0][0],
           repr(seen))
    expect("the webhook never reaches the log", hook not in p.stdout + p.stderr,
           repr(p.stdout + p.stderr))

    # The notes are screened before the message is built, so the message's own
    # screen only matters for what the template adds; drive it directly.
    checker = notes_checker()
    for label, text in (("a ticket key", "Fixed in EA-195."), ("a commit hash", "Built from 5c1d7e2f9a."),
                        ("a developer word", "See the pull request."), ("a capitals word", "Faster CI for everyone.")):
        expect(f"the message screen catches {label}", bool(message_problems(text, checker)), text)
    expect("the message screen passes plain words",
           not message_problems(compose("v9.9.9", ["Consoles open again."]), checker), "")
    expect("the message screen passes an ordinary number",
           not message_problems(compose("v9.9.9", ["Hosts with 1048576 files in a volume now list quickly."]), checker), "")

    p, seen = run("v9.9.8", hook)
    expect("notes with a ticket key are refused", p.returncode != 0 and not seen
           and "ticket key" in p.stderr, f"exit {p.returncode}, {len(seen)} posts, {p.stderr!r}")
    p, seen = run("v9.9.6", hook)
    expect("a release with no notes is refused", p.returncode != 0 and not seen,
           f"exit {p.returncode}, {len(seen)} posts")
    p, seen = run("v9.9.9-rc1", hook)
    expect("a prerelease tag is refused", p.returncode != 0 and not seen
           and "not a release tag" in p.stderr, f"exit {p.returncode}, {len(seen)} posts, {p.stderr!r}")
    p, seen = run("v9.9.9", hook, status=404)
    expect("a deleted webhook goes red", p.returncode != 0 and "404" in p.stderr
           and hook not in p.stderr, f"exit {p.returncode}, {p.stderr!r}")
    p, seen = run("v9.9.5", hook)
    expect("a note the release gate accepts can be announced", p.returncode == 0 and len(seen) == 1,
           f"exit {p.returncode}, {len(seen)} posts, {p.stderr!r}")
    dead = "http://127.0.0.1:1/api/webhooks/1/token"
    p, seen = run("v9.9.9", dead)
    expect("no answer from Discord is reported as uncertain, not as a refusal",
           p.returncode != 0 and "may or may not have been announced" in p.stderr
           and dead not in p.stdout + p.stderr, f"exit {p.returncode}, {p.stderr!r}")
    p, seen = run("v9.9.7", hook)
    content = seen[0][1]["content"] if seen else ""
    expect("long notes fit one post and say what was left out",
           p.returncode == 0 and 0 < len(content) <= DISCORD_LIMIT and "more: " + NOTES_URL.format(tag="v9.9.7") in content,
           f"exit {p.returncode}, length {len(content)}")

    server.shutdown()
    if bad:
        return 1
    print(f"release-announcer self-test OK ({cases} cases against a fake Discord, "
          "including a missing secret going red without posting)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
