"""Checker for the repository itself (Project 5, Part 8). Standard library only.

Run it from your project folder, after you have committed and pushed:

    python tests/check_repo.py

It only reads: it runs "git" commands that look, and never changes anything.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
os.chdir(PROJECT)

PLACEHOLDER = "(your answer here)"
FILES = ["app.py", "client.py", "contract.json", "requirements.txt", "README.md",
         "DESIGN.md", "NOTES.md", "HOST_NOTES.md", "CHALLENGES.md"]
WRITTEN = ["DESIGN.md", "NOTES.md", "HOST_NOTES.md", "CHALLENGES.md"]

passed = 0
failed = 0


def git(*arguments):
    """Run one git command in the project folder; return (exit_code, output_text)."""
    try:
        result = subprocess.run(["git"] + list(arguments), capture_output=True, text=True,
                                encoding="utf-8", errors="replace")
    except FileNotFoundError:
        print("Git is not installed, or this terminal cannot find it. See Chapter 2, Section 2.5.")
        sys.exit(1)
    return result.returncode, (result.stdout + result.stderr).strip()


def report(ok, label, advice=""):
    global passed, failed
    if ok:
        passed += 1
        print("    ok   " + label)
    else:
        failed += 1
        print("    FAIL " + label)
        if advice:
            print("         " + advice)
    return ok


def read(name):
    if not os.path.exists(name):
        return ""
    with open(name, encoding="utf-8-sig", errors="replace") as handle:
        return handle.read()


print("Part 9 - the repository")

# 1. This folder is the top of a Git repository.
code, top = git("rev-parse", "--show-toplevel")
is_repo = code == 0
is_top = is_repo and os.path.normcase(os.path.realpath(top)) == os.path.normcase(os.path.realpath(PROJECT))
if not report(is_top, "this folder is the top of a Git repository",
              "Run 'git init' in the folder that contains contract.json - not in a folder above it."
              if not is_repo else
              "The repository starts in a different folder: " + top):
    print()
    print("Nothing else can be checked until that is fixed.")
    sys.exit(1)

code, count_text = git("rev-list", "--count", "HEAD")
commit_count = int(count_text) if code == 0 and count_text.isdigit() else 0

# 2. At least eight commits.
report(commit_count >= 14, "at least 14 commits: Project 4's 8, and 6 or more for this project (found " + str(commit_count) + ")",
       "Commit after each finished part: the search, the limit, the Location, the errors, the header, each document.")

# 3. Commit messages say what changed.
code, log_text = git("log", "--format=%s")
messages = [line.strip() for line in log_text.splitlines() if line.strip()] if commit_count else []
VAGUE = {"update", "updates", "updated", "stuff", "changes", "change", "fix", "fixes", "fixed",
         "final", "done", "wip", "commit", "work", "more", "test", "asdf", "save", "edit", "edits"}
weak = [m for m in messages if len(m) < 10 or m.lower().strip(" .!") in VAGUE]
report(commit_count > 0 and not weak, "every commit message says what changed",
       "Too vague or too short: " + ", ".join('"' + m + '"' for m in weak[:4]))

# 4. No two commits share a message.
repeated = sorted({m for m in messages if messages.count(m) > 1})
report(commit_count > 0 and not repeated, "no two commits have the same message",
       "Repeated: " + ", ".join('"' + m + '"' for m in repeated[:3]))

# 5. app.py grew over several commits.
code, touched = git("log", "--format=%h", "--", "app.py")
touched_count = len(touched.split()) if code == 0 and touched else 0
report(touched_count >= 8, "app.py changed in at least 8 commits: Project 4's 4, and 4 or more for this project (found " + str(touched_count) + ")",
       "Commit after each part works, not once at the end.")

# 6. The design was written, and committed, before the first line of app.py.
code, added = git("log", "--diff-filter=A", "--format=%H", "--reverse", "--", "app.py")
first_app = added.splitlines()[0].strip() if code == 0 and added else ""
design_before = ""
if first_app:
    code, design_before = git("show", first_app + "^:DESIGN.md")
    if code != 0:
        design_before = ""
if not first_app:
    advice = "app.py is not committed yet."
elif not design_before:
    advice = "DESIGN.md was not in the history before the commit that added app.py."
else:
    advice = ("When app.py was first committed, DESIGN.md still had " +
              str(design_before.count(PLACEHOLDER)) + " unanswered place(s). Part 1 comes before Part 2.")
report(bool(design_before) and PLACEHOLDER not in design_before,
       "DESIGN.md was filled in and committed before app.py existed", advice)

code, tracked_text = git("ls-files")
tracked = tracked_text.splitlines() if code == 0 else []

# 7. The files that must be in the history.
absent = [name for name in FILES if name not in tracked]
report(not absent, "all nine files are committed (" + ", ".join(FILES[:3]) + ", ...)",
       "Not committed: " + ", ".join(absent))

# 8. requirements.txt is a text file that pins Flask and requests.
raw = b""
if os.path.exists("requirements.txt"):
    with open("requirements.txt", "rb") as handle:
        raw = handle.read()
if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in raw:
    pinned, advice = False, ("requirements.txt is not plain text. PowerShell's '>' wrote it. " +
                             "Delete it, and create it in your editor (Section 4.6).")
else:
    lines = [line.strip().lower() for line in raw.decode("utf-8", errors="replace").splitlines()]
    lacking = [name for name in ["flask", "requests", "gunicorn"]
               if not any(re.fullmatch(name + r"==[0-9][0-9a-z.]*", line) for line in lines)]
    pinned = not lacking
    advice = "Add a line with the exact version, as 'pip freeze' prints it, for: " + ", ".join(lacking)
report(pinned, "requirements.txt pins flask, requests and gunicorn", advice)

# 9. README has something in it.
readme_words = len(read("README.md").split())
report(readme_words >= 60, "README.md has at least 60 words (found " + str(readme_words) + ")",
       "Say what the API keeps, list its routes, and say how to start it and how to check it.")

# 10. Nothing in the three written documents is still waiting for an answer.
waiting = [name + " (" + str(read(name).count(PLACEHOLDER)) + ")" for name in WRITTEN
           if not os.path.exists(name) or PLACEHOLDER in read(name)]
report(not waiting, 'no "' + PLACEHOLDER + '" is left in the four documents',
       "Still to write: " + ", ".join(waiting))

# 11. The environment and Python's cache folder are ignored.
code_venv, _ = git("check-ignore", "-q", ".venv/pyvenv.cfg")
code_cache, _ = git("check-ignore", "-q", "__pycache__/app.cpython-312.pyc")
report(code_venv == 0 and code_cache == 0, ".gitignore ignores .venv/ and __pycache__/",
       "Section 4.6: .gitignore needs the two lines  .venv/  and  __pycache__/")

# 12. Neither was ever committed.
junk = [name for name in tracked if name.startswith(".venv/") or "__pycache__" in name or name.endswith(".pyc")]
report(not junk, "no .venv or __pycache__ files are committed",
       str(len(junk)) + " such files are in the history, starting with " + ", ".join(junk[:2]) +
       ". Run 'git rm -r --cached .venv __pycache__' and commit.")

# 13. Nothing is left uncommitted.
code, dirty = git("status", "--porcelain")
report(code == 0 and dirty == "", "nothing is left uncommitted (git status is clean)",
       "Run 'git status' and commit what it lists.")

# 14. A GitHub remote named origin.
code, remote = git("config", "--get", "remote.origin.url")
report(code == 0 and "github.com" in remote, "a remote named origin points at GitHub",
       "Section 2.7: git remote add origin <the URL GitHub shows you>")

# 15. Everything has been pushed.
code, branch = git("rev-parse", "--abbrev-ref", "HEAD")
code_up, ahead = git("rev-list", "--count", "origin/" + branch + "..HEAD")
report(code_up == 0 and ahead == "0", "every commit has been pushed",
       "Run 'git push'. (The first time: git push -u origin " + branch + ")")

# 16. contract.json has its three new lines.
import json
try:
    contract = json.loads(read("contract.json"))
except ValueError:
    contract = {}
if not isinstance(contract, dict):
    contract = {}
live = str(contract.get("live", ""))
lines_ok = (isinstance(contract.get("search"), str) and contract.get("search") != ""
            and re.fullmatch(r"3\.\d+\.\d+", str(contract.get("python", ""))) is not None
            and live.startswith("https://") and "benji-games" not in live)
report(lines_ok, 'contract.json has "search", "python" with three numbers, and "live" with the https address of your service',
       "Found search " + repr(contract.get("search")) + ", python " + repr(contract.get("python")) + ", live " + repr(contract.get("live")) + ".")

# 17. The client asks the service on the host, and follows the Location header.
client = read("client.py")
host_name = live.replace("https://", "").strip("/")
client_ok = lines_ok and host_name in client and "127.0.0.1" not in client and re.search(r"headers\[\s*[\"']Location[\"']\s*\]", client) is not None
report(client_ok, "client.py asks the address in \"live\", and builds the new item's address from the Location header",
       "client.py should begin with BASE = \"" + (live or "https://...") + "\", and read response.headers[\"Location\"] after its POST (Part 8).")

# 18. CHALLENGES.md has a part for this project.
lacking = [name for name in ["CHALLENGES.md"]
           if re.search(r"^#+ *Project 5\b", read(name), re.MULTILINE) is None]
report(not lacking, "CHALLENGES.md has a heading  ## Project 5  with this project's answers under it",
       "No such heading in: " + ", ".join(lacking))

print()
print(str(passed) + " of " + str(passed + failed) + " checks passed")
if failed:
    sys.exit(1)
