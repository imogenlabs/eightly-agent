#!/usr/bin/env python3
"""Customer release notes: check them, and build the release body from them.

Copied from Eight.ly OS and the Eight.ly Backup Server (scripts/check-release-notes.py). A GitHub release made
with generate_release_notes lists pull request titles, ticket keys and all, and
the release announcement would post them to customers.

The notes are written for each release in docs/release-notes/<tag>.txt: one
"- " line per change a customer can notice, in the words a customer uses.
Lines starting with # are comments. See https://wiki.eight.ly/guides/agent/development/.

    check-release-notes.py              check every notes file in the tree
    check-release-notes.py --tag vX     check vX's file and print the
                                        "What's Changed" section built from it
    check-release-notes.py --self-test

Three outcomes: 0 clean, 1 a problem, 2 nothing examined (which is not the
same as clean).
"""
import glob
import os
import re
import sys

NOTES_DIR = "docs/release-notes"

TICKET_KEY = re.compile(r"\b(?P<project>[A-Z][A-Z0-9]*)-[0-9]+\b")
# GO-2026-1234 and CVE-2026-1234 are published advisory numbers, which a
# customer may read; they are not ticket keys.
NOT_TICKETS = {"SHA", "UTF", "RAID", "ISO", "GO", "CVE"}

# Words that belong to the people building the product, not the people using
# it. Matched as whole words, case-insensitive except where the short form is
# only a developer word in capitals.
DEVELOPER_WORDS = re.compile(
    r"\b(vitest|playwright|jest|runners?|pull requests?|commits?|merged?|refactor(ed|s)?|"
    r"lint(er|ing)?|gofmt|go vet|tsc|npm|workflows?|flak(y|e|es)|tests?|harness|"
    r"stubs?|mocks?|goroutines?|mutex(es)?|regex(es)?|structs?|endpoints?|handlers?|"
    r"github|repo(sitory)?|branch(es)?)\b",
    re.IGNORECASE)
DEVELOPER_CAPS = re.compile(r"\b(CI|PR|API)\b")
GENERATED_SHAPE = re.compile(r"\sby\s+@[\w.-]+|https?://")
# A hash has letters and digits; a plain number such as 1048576 is not one.
COMMIT_HASH = re.compile(r"\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{7,40}\b")


def developer_words_in(text):
    """The developer words in text. A "test build" warns customers about a
    candidate release; it is not a unit test. The release gate and the
    announcer both use this, so a note one accepts the other can post."""
    plain = re.sub(r"\btest build\b", "", text, flags=re.IGNORECASE)
    return sorted({m.group(0) for m in DEVELOPER_WORDS.finditer(plain)} |
                  {m.group(0) for m in DEVELOPER_CAPS.finditer(text)})


def note_lines(text):
    """Return [(line number, note text)] for the "- " lines of a notes file."""
    notes = []
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        notes.append((n, s))
    return notes


def problems_in(text):
    """Return [(line number, line, reason)] for everything wrong with a notes file."""
    found = []
    notes = note_lines(text)
    for n, line in notes:
        if not line.startswith("- ") or not line[2:].strip():
            found.append((n, line, 'a note is one line starting with "- "'))
            continue
        note = line[2:].strip()
        keys = [k.group(0) for k in TICKET_KEY.finditer(note) if k.group("project") not in NOT_TICKETS]
        if keys:
            found.append((n, line, "ticket key " + ", ".join(keys)))
        words = developer_words_in(note)
        if words:
            found.append((n, line, "developer words: " + ", ".join(words)))
        hashes = COMMIT_HASH.findall(note)
        if hashes:
            found.append((n, line, "commit hash " + ", ".join(hashes)))
        if GENERATED_SHAPE.search(note):
            found.append((n, line, "an author or link, the shape of a generated note"))
    if not notes:
        found.append((0, "", "the file has no notes"))
    return found


def body_section(text):
    lines = ["## What's Changed"]
    lines += ["* " + line[2:].strip() for _, line in note_lines(text)]
    return "\n".join(lines) + "\n"


def self_test():
    """Fire the rules at notes this repository's releases were given, and at notes that must pass."""
    shipped = [
        "fix: EA-65 build with Go 1.26.11 to close GO-2026-6859",
        "ci: EA-67 scope workflow GITHUB_TOKEN to least privilege",
        "docs: EA-40 move the README's reference sections into the docs",
        "fix: EA-69 pin gorilla/websocket to the fix for GO-2026-6278",
        "ci: EA-71 announce every release in the Imogen Labs Discord channel",
    ]
    bad = 0
    cases = 0

    def expect(label, text, want_problems):
        nonlocal bad, cases
        cases += 1
        got = problems_in(text)
        if bool(got) != want_problems:
            print(f"::error::self-test {label!r}: problems {got}, want {'some' if want_problems else 'none'}")
            bad += 1

    for line in shipped:
        expect("a pull request title: " + line, "- " + line + "\n", True)
    # With the key stripped, the developer words must still be caught.
    expect("a title with its key stripped", "- scope workflow tokens to least privilege\n", True)
    expect("a title with its key stripped", "- pin the library, and add a mutex around the handler\n", True)
    expect("a generated line",
           "- Clear five alerts by @smashingtags in https://github.com/x/y/pull/1\n", True)
    expect("a note in capitals CI", "- Faster CI for everyone\n", True)
    expect("a line without the dash", "Consoles open again\n", True)
    expect("a commit hash", "- Includes revision 0123456789abcdef0123456789abcdef01234567.\n", True)
    expect("a short commit hash", "- Built from d67f418.\n", True)
    expect("a plain number is not a hash", "- Volumes with 1048576 files list quickly.\n", False)
    expect("a test build is not a developer word", "- Warns before installing a test build.\n", False)
    expect("a published advisory number is not a ticket key", "- Fixes a weakness (GO-2026-6278).\n", False)
    expect("comments only", "# notes for v9.9.9\n\n", True)
    good = ("# Customer notes for v9.9.9\n"
            "- The console keeps working when a host restarts the container it is attached to.\n"
            "- Installs under the app data folder are checked before a container is created.\n"
            "- Downloads are checked against their SHA-256 sums.\n")
    expect("plain notes", good, False)

    section = body_section(good)
    want = ["* " + line[2:].strip() for _, line in note_lines(good)]
    cases += 1
    if section.splitlines() != ["## What's Changed"] + want:
        print(f"::error::self-test: the release body would be {section!r}")
        bad += 1

    if bad:
        return 1
    print(f"release-notes self-test OK ({cases} cases, including titles this repository's "
          "releases were given)")
    return 0


def report(path, found, out=sys.stdout):
    print(f"::error::{path} is not ready for customers. Write each change the way a "
          "customer would say it, with no ticket keys and no developer words:", file=out)
    for n, line, reason in found:
        print(f"  {path}:{n}: {reason}: {line}", file=out)


def main(argv):
    if "--self-test" in argv:
        return self_test()
    if "--tag" in argv:
        i = argv.index("--tag")
        tag = argv[i + 1] if i + 1 < len(argv) else ""
        path = os.path.join(NOTES_DIR, tag + ".txt")
        if not tag or not os.path.isfile(path):
            print(f"::error::{path} does not exist. A release cannot be cut until its customer notes "
                  "are written; see https://wiki.eight.ly/guides/agent/development/.", file=sys.stderr)
            return 1
        text = open(path, encoding="utf-8").read()
        found = problems_in(text)
        if found:
            # stdout is the body, and release.yml captures it; the reason has
            # to reach the log.
            report(path, found, sys.stderr)
            return 1
        sys.stdout.write(body_section(text))
        return 0

    paths = sorted(glob.glob(os.path.join(NOTES_DIR, "*.txt")))
    examined = 0
    failed = False
    for path in paths:
        text = open(path, encoding="utf-8").read()
        examined += len(note_lines(text))
        found = problems_in(text)
        if found:
            report(path, found)
            failed = True
    if examined == 0:
        print(f"::error::CANNOT CHECK: no notes found in {len(paths)} files under {NOTES_DIR}. "
              "This is not a clean result.")
        return 2
    if failed:
        return 1
    print(f"customer release notes are in plain words ({examined} notes in {len(paths)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
