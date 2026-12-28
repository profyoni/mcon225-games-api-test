"""Checker for your API on the host (Project 5). Standard library only.

Run it from your project folder:

    python tests/check_live.py

It needs the internet. It reads contract.json, and sends about twenty requests to the address
in its line "live", and to nobody else. It adds one item to your list and deletes it again. A
free service that is asleep takes up to a minute to answer the first request, and the checker
waits for it.
"""
import http.client
import json
import os
import re
import socket
import ssl
import sys
import time
import urllib.parse

sys.stdout.reconfigure(errors="backslashreplace")

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
os.chdir(PROJECT)

TIMING = re.compile(r"app;dur=\d+(\.\d+)?")
SENT = []          # (method, address, status)
passed = 0
failed = 0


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


def show(value):
    text = json.dumps(value)
    return text if len(text) <= 70 else text[:67] + "..."


class Answer:
    def __init__(self, status=0, headers=None, text="", problem=""):
        self.status = status
        self.headers = headers or {}
        self.text = text
        self.problem = problem
        self.data = None
        if self.header("Content-Type").startswith("application/json"):
            try:
                self.data = json.loads(text)
            except ValueError:
                pass

    def header(self, name):
        return self.headers.get(name.lower(), "")

    def error_text(self):
        if isinstance(self.data, dict) and isinstance(self.data.get("error"), str):
            return self.data["error"]
        return ""

    def said(self):
        if self.problem:
            return self.problem
        return str(self.status) + " with " + (show(self.data) if self.data is not None else "a body that is not JSON")


def ask(method, url, body=None, raw=None, content_type="application/json"):
    """One request, redirects not followed. Never raises."""
    parts = urllib.parse.urlsplit(url)
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    headers = {"User-Agent": "mcon225-check_live", "Accept": "*/*"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif raw is not None:
        data = raw.encode("utf-8")
        headers["Content-Type"] = content_type
    try:
        if parts.scheme == "https":
            connection = http.client.HTTPSConnection(parts.netloc, timeout=120, context=ssl.create_default_context())
        else:
            connection = http.client.HTTPConnection(parts.netloc, timeout=120)
        connection.request(method, path, body=data, headers=headers)
        response = connection.getresponse()
        text = response.read(500000).decode("utf-8", errors="replace")
        found = {name.lower(): value for name, value in response.getheaders()}
        connection.close()
        answer = Answer(response.status, found, text)
    except socket.gaierror:
        answer = Answer(problem="DNS has no address for " + parts.netloc + " (Section 3.4)")
    except ssl.SSLCertVerificationError as problem:
        answer = Answer(problem="the certificate was refused: " + str(getattr(problem, "verify_message", problem)))
    except (socket.timeout, TimeoutError):
        answer = Answer(problem="no answer within two minutes")
    except Exception as problem:
        answer = Answer(problem=type(problem).__name__ + ": " + str(problem))
    SENT.append((method, url, answer.status))
    return answer


def json_error(answer, status, what):
    """"" when the answer has this status and a JSON body with an "error" text; else advice."""
    if answer.problem:
        return what + ": " + answer.problem
    if answer.status != status:
        return what + " answered " + str(answer.status) + ", and " + str(status) + " was expected."
    if answer.error_text() == "":
        return what + " answered " + str(status) + ', but the body is not JSON with an "error" text in it.'
    return ""


# ----------------------------------------------------------------------------- contract.json

try:
    with open("contract.json", encoding="utf-8-sig") as handle:
        contract = json.load(handle)
except Exception as problem:
    print("contract.json cannot be read: " + str(problem))
    sys.exit(1)

live = str(contract.get("live", "")).strip().rstrip("/")
collection = str(contract.get("collection", ""))
good = contract.get("good")
bad = contract.get("bad")
PATH = "/" + collection

print()
print("The address")
parts = urllib.parse.urlsplit(live)
address_ok = report(parts.scheme == "https" and "." in parts.netloc and parts.path == "" and parts.query == ""
                    and parts.netloc != "benji-games.onrender.com",
                    'contract.json: "live" is the https address of your own service, with nothing after the name',
                    "Found: " + show(contract.get("live")) + ". It looks like https://yourname-games.onrender.com , copied from the top of your service's page.")
if not address_ok or not isinstance(good, dict) or not isinstance(bad, list) or len(bad) == 0 or collection == "":
    print()
    print("Nothing was sent. Fill in contract.json first: live, and Project 4's collection, good and bad.")
    print()
    print("1 of 17 checks passed" if address_ok else "0 of 17 checks passed")
    sys.exit(1)

print()
print("    (asking " + live + PATH + " . If the service is asleep, this takes up to a minute.)")
started = time.perf_counter()
first = ask("GET", live + PATH)
if first.status in (500, 502, 503) or first.problem.startswith("no answer"):
    time.sleep(20)                    # a service that is waking up may answer once before its program is ready
    first = ask("GET", live + PATH)
    del SENT[:-1]
waited = time.perf_counter() - started
print("    (answered after " + str(round(waited)) + " seconds)")

# ----------------------------------------------------------------------------- the host

print()
print("On the host")
alive = report(first.status == 200 and isinstance(first.data, list),
               "GET " + PATH + " over https: 200, and a JSON list",
               "It answered " + first.said() + "." +
               (" A 502 with x-render-routing: no-deploy means that no deploy of yours is running: read the newest deploy's log from the bottom (Section 9.4)."
                if first.status == 502 else "") +
               (" A 404 from the host means that no service has this name: compare \"live\" with the address on your service's page."
                if first.status == 404 and first.data is None else ""))
server = first.header("x-render-origin-server")
report(alive and "gunicorn" in server.lower(),
       "the program behind the host's front door is gunicorn",
       "Not checked." if not alive else
       "The header x-render-origin-server says " + show(server) + ". The start command is  gunicorn app:app  (Section 9.3).")
plain = ask("GET", "http://" + parts.netloc + PATH)
report(plain.status in (301, 308) and plain.header("Location").startswith("https://"),
       "the same address over http:// is answered with a redirect to https://",
       "It answered " + plain.said() + ".")

about = ask("GET", live + "/about") if alive else Answer(problem="not asked")
owner = about.data.get("owner") if isinstance(about.data, dict) else None
report(about.status == 200 and isinstance(owner, str) and owner.strip() not in ("", "not set", "the checker"),
       "GET /about: the owner comes from the host's Environment page",
       "Not checked." if not alive else
       "/about answered " + about.said() + ". On the service's Environment page, add the variable API_OWNER with your first name, and choose Save and deploy (Section 9.7).")
wanted = str(contract.get("python", "")).strip()
running = about.data.get("python") if isinstance(about.data, dict) else None
report(about.status == 200 and re.fullmatch(r"3\.\d+\.\d+", wanted) is not None and running == wanted,
       'GET /about: the host runs the Python of your own computer, the one in contract.json\'s "python"',
       "Not checked." if not alive else
       "contract.json says " + show(contract.get("python")) + ", and the host runs " + show(running) + ". Write the three numbers of  python --version  into contract.json, and the same three into the variable PYTHON_VERSION on the Environment page, with Save, rebuild, and deploy (Section 9.7).")

# ----------------------------------------------------------------------------- the API, in public

print()
print("The API, in public")
home = ask("GET", live + "/") if alive else Answer(problem="not asked")
where = urllib.parse.urlsplit(urllib.parse.urljoin(live + "/", home.header("Location")))
report(home.status in (301, 302, 303, 307, 308) and where.path.rstrip("/") == PATH and where.netloc == parts.netloc,
       "GET / : a redirect to the list",
       "Not checked." if not alive else "It answered " + home.said() + ", with Location " + show(home.header("Location")) + ".")

made = ask("POST", live + PATH, body=good) if alive else Answer(problem="not asked")
made_id = made.data.get("id") if isinstance(made.data, dict) else None
item_url = ""
try:
    created = report(made.status == 201 and made_id is not None, "POST good: 201, and the item with an id",
                     "Not checked." if not alive else "It answered " + made.said() + ".")
    location = made.header("Location")
    if created:
        item_url = live + PATH + "/" + str(made_id)
    report(created and urllib.parse.urljoin(live + "/", location) == item_url,
           "... with a Location header that is the address of the new item",
           "Not checked." if not created else "Location is " + show(location) + ", and " + PATH + "/" + str(made_id) + " was expected.")
    again = ask("GET", item_url) if created else Answer(problem="not asked")
    report(created and again.status == 200 and isinstance(again.data, dict) and again.data.get("id") == made_id,
           "... and a GET of that address returns the item",
           "Not checked." if not created else
           "It answered " + again.said() + ". If it is a 404: with two workers each has a list of its own. Take WEB_CONCURRENCY off the Environment page again (Section 9.8).")

    refused = ask("POST", live + PATH, body=bad[0].get("body")) if alive else Answer(problem="not asked")
    advice = json_error(refused, 400, "POST with the first body of bad") if alive else "Not checked."
    if advice == "" and str(bad[0].get("field")) not in refused.error_text():
        advice = "The sentence " + show(refused.error_text()) + " does not name the field " + show(bad[0].get("field")) + "."
    report(advice == "", 'POST the first body of bad: 400, with a JSON "error" that names the field', advice)

    nowhere = ask("GET", live + "/zqxjv/no/such/place") if alive else Answer(problem="not asked")
    report(alive and json_error(nowhere, 404, "GET /zqxjv/no/such/place") == "",
           'an address that no rule matches: 404, with a JSON "error"',
           "Not checked." if not alive else json_error(nowhere, 404, "GET /zqxjv/no/such/place"))

    patch = ask("PATCH", item_url, body=good) if created else Answer(problem="not asked")
    advice = json_error(patch, 405, "PATCH on the new item") if created else "Not checked."
    if advice == "" and "GET" not in patch.header("Allow").upper():
        advice = "The 405 has the Allow header " + show(patch.header("Allow")) + "."
    report(advice == "", 'the wrong method: 405, with a JSON "error" and its Allow header', advice)

    one = ask("GET", live + PATH + "?limit=1") if alive else Answer(problem="not asked")
    wrong = ask("GET", live + PATH + "?limit=abc") if alive else Answer(problem="not asked")
    report(alive and one.status == 200 and isinstance(one.data, list) and len(one.data) == 1 and json_error(wrong, 400, "x") == "",
           "?limit=1 returns one item, and ?limit=abc is a 400 in JSON",
           "Not checked." if not alive else "?limit=1 answered " + one.said() + ", and ?limit=abc answered " + wrong.said() + ".")

    timed = [("the list", first), ("the redirect", home), ("the 201", made), ("the 404", nowhere), ("the 405", patch)]
    without = [name for name, answer in timed if not TIMING.fullmatch(answer.header("Server-Timing").strip())]
    report(alive and without == [],
           "every answer carries Server-Timing: app;dur= and a number",
           "Not checked." if not alive else "Missing or misshapen on: " + ", ".join(without) + ".")
finally:
    gone = ask("DELETE", item_url) if item_url else Answer(problem="not asked")

after = ask("GET", item_url) if item_url else Answer(problem="not asked")
report(item_url != "" and gone.status == 204 and after.status == 404,
       "DELETE the new item: 204, and a GET of it afterwards: 404. Your list is as it was",
       "Not checked." if item_url == "" else
       "DELETE answered " + gone.said() + ", and the GET afterwards " + after.said() + ". Item " + str(made_id) + " may still be in your list.")

crashed = [method + " " + url + " -> " + str(status) for method, url, status in SENT if status >= 500]
report(alive and crashed == [],
       "not one request of this run was answered with a 5xx",
       "Not checked." if not alive else str(len(crashed)) + " of " + str(len(SENT)) + " requests. The first: " + (crashed[0] if crashed else ""))

print()
print(str(passed) + " of " + str(passed + failed) + " checks passed")
if failed:
    sys.exit(1)
