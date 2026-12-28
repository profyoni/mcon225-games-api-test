"""Checker for your API (Project 5). Run it from your project folder, with the environment active:

    python tests/check_api.py

It reads contract.json to learn what your API is about. Then it loads app.py the way
"flask run" does, and sends it requests without starting a server. Nothing goes over the
network and none of your files is changed. Every run starts from the items written in app.py.

The first 50 checks are Project 4's. The API has to keep every promise it made there. The
checks after them are this project's, from Chapter 10. Before it loads app.py, the checker puts
a name of its own into the environment variable API_OWNER, for this one run.
"""
import importlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
os.chdir(PROJECT)
sys.path.insert(0, PROJECT)
CHECKER_OWNER = "the checker"
os.environ["API_OWNER"] = CHECKER_OWNER

CHECKS = []      # (group, label, function), in the order they run
S = {}           # what earlier checks found out, for later checks to use
SENT = []        # every request sent: (method, path, status, note)
BANNED = {"notices": "the book's subject", "snacks": "the subject from class"}
NO_BODY = object()


class Cannot(Exception):
    """Raised by a check that depends on an earlier one that did not pass."""


def need(condition, reason):
    if not condition:
        raise Cannot(reason)


def check(group, label):
    def register(function):
        CHECKS.append((group, label, function))
        return function
    return register


def kind(value):
    if isinstance(value, bool):
        return "true/false"
    if isinstance(value, int):
        return "whole number"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "text"
    return "something else"


def is_whole(value):
    return isinstance(value, int) and not isinstance(value, bool)


def show(value):
    text = json.dumps(value)
    return text if len(text) <= 70 else text[:67] + "..."


class Answer:
    def __init__(self, status, content_type, text, data):
        self.status = status
        self.content_type = content_type or ""
        self.text = text
        self.data = data
        self.headers = {}

    def is_json(self):
        return self.content_type.startswith("application/json")

    def error_text(self):
        if isinstance(self.data, dict) and isinstance(self.data.get("error"), str):
            return self.data["error"]
        return ""


def send(method, path, body=NO_BODY, raw=None, content_type="application/json", query=None):
    """Send one request to the application; never raises."""
    need("client" in S, "app.py has to load first.")
    options = {"method": method}
    if query is not None:
        options["query_string"] = query
        path_shown = path + "?" + "&".join(name + "=" + value for name, value in query.items())
    else:
        path_shown = path
    if body is not NO_BODY:
        options["data"] = json.dumps(body)
        options["content_type"] = "application/json"
    elif raw is not None:
        options["data"] = raw
        options["content_type"] = content_type
    try:
        response = S["client"].open(path, **options)
        text = response.get_data(as_text=True)
        data = response.get_json(silent=True) if response.is_json else None
        answer = Answer(response.status_code, response.content_type, text, data)
        answer.headers = response.headers
        note = ""
    except Exception as error:      # the view function raised, and Flask passed it on
        note = type(error).__name__ + ": " + str(error)
        answer = Answer(500, "", note, None)
    SENT.append((method, path_shown, answer.status, note))
    return answer


def items_now():
    need("path" in S, "The collection in contract.json has to be right first.")
    answer = send("GET", S["path"])
    need(answer.status == 200 and isinstance(answer.data, list),
         "GET " + S["path"] + " has to answer 200 with a list first.")
    return answer.data


def json_error(answer, status, what):
    """None when the answer has this status and a JSON body with an "error" text; else advice."""
    if answer.status != status:
        return what + " answered " + str(answer.status) + ", and " + str(status) + " was expected."
    if not answer.is_json() or answer.error_text() == "":
        return what + " answered " + str(status) + ', but the body is not JSON with an "error" text in it.'
    return None


# ----------------------------------------------------------------------------- contract.json

@check("contract.json", "it is valid JSON, with collection, good, changed, bad and extra")
def _():
    try:
        with open("contract.json", encoding="utf-8-sig") as handle:
            S["contract"] = json.load(handle)
    except FileNotFoundError:
        return "There is no contract.json in this folder."
    except (ValueError, UnicodeError) as error:
        return "Python cannot read it as JSON: " + str(error)
    if not isinstance(S["contract"], dict):
        S.pop("contract")
        return "The file has to hold one JSON object: { ... }"
    missing = [key for key in ["collection", "good", "changed", "bad", "extra"] if key not in S["contract"]]
    if missing:
        return "Missing: " + ", ".join(missing)


@check("contract.json", "collection is a plural noun in lower-case letters, and a subject of your own")
def _():
    need("contract" in S, "contract.json has to be readable first.")
    name = S["contract"].get("collection")
    if not isinstance(name, str) or not re.fullmatch("[a-z]+", name):
        return 'Write one word in lower-case letters, such as "plants". No slash, no spaces. Found: ' + show(name)
    if name in BANNED:
        return '"' + name + '" is ' + BANNED[name] + ". Choose one of your own."
    S["path"] = "/" + name


@check("contract.json", "good has at least 3 fields, with at least one text and one whole number")
def _():
    need("contract" in S, "contract.json has to be readable first.")
    good = S["contract"].get("good")
    if not isinstance(good, dict):
        return "good has to be a JSON object: the body a client sends to add one item."
    had_id = "id" in good
    good = {name: value for name, value in good.items() if name != "id"}
    odd = [name for name in good if kind(good[name]) == "something else"]
    if odd:
        return "Each value has to be text, a number, or true/false. Not so: " + ", ".join(odd)
    kinds = [kind(value) for value in good.values()]
    texts = [name for name in good if kind(good[name]) == "text" and good[name].strip() != ""]
    if len(good) < 3 or not texts or "whole number" not in kinds:
        return "Found " + str(len(good)) + " field(s): " + ", ".join(n + " (" + kind(good[n]) + ")" for n in good)
    S["good"] = good
    S["kinds"] = {name: kind(good[name]) for name in good}
    if had_id:
        return 'Take "id" out of good. The server chooses the id.'


@check("contract.json", "changed has the same fields as good, and at least one different value")
def _():
    need("good" in S, "good has to be right first.")
    changed = S["contract"].get("changed")
    if not isinstance(changed, dict) or sorted(changed) != sorted(S["good"]):
        return "changed needs exactly these fields: " + ", ".join(S["good"])
    wrong = [name for name in changed if kind(changed[name]) != S["kinds"][name]]
    if wrong:
        return "In changed, these are not the same kind of value as in good: " + ", ".join(wrong)
    if changed == S["good"]:
        return "changed is the same as good. Change at least one value."
    S["changed"] = changed


@check("contract.json", 'bad has at least 4 entries, each with a body, a field and a why')
def _():
    need("good" in S, "good has to be right first.")
    bad = S["contract"].get("bad")
    if not isinstance(bad, list) or len(bad) == 0:
        return "bad has to be a list of at least 4 entries."
    for number, entry in enumerate(bad, 1):
        where = "Entry " + str(number) + ": "
        if not isinstance(entry, dict) or not isinstance(entry.get("body"), dict):
            return where + "it needs a body, and the body has to be a JSON object."
        if entry.get("field") not in S["good"]:
            return where + "field has to be one of: " + ", ".join(S["good"]) + ". Found: " + show(entry.get("field"))
        if not isinstance(entry.get("why"), str) or len(entry["why"].split()) < 3:
            return where + "why has to say, in a few words, what is wrong with the body."
    S["bad"] = bad
    if len(bad) < 4:
        return "bad has " + str(len(bad)) + " entries, and needs at least 4."


@check("contract.json", "bad has a missing field, a field with a wrong value, and names 2 fields or more")
def _():
    need("bad" in S, "bad has to be right first.")
    missing = [entry for entry in S["bad"] if entry["field"] not in entry["body"]]
    present = [entry for entry in S["bad"] if entry["field"] in entry["body"]]
    fields = {entry["field"] for entry in S["bad"]}
    if not missing:
        return "Add a body that leaves its field out."
    if not present:
        return "Add a body whose field is there, with a value your API must refuse."
    if len(fields) < 2:
        return "Every entry blames " + ", ".join(fields) + ". Add one that blames another field."


# ----------------------------------------------------------------------------- the table of routes

def rules_for(pattern):
    return [rule for rule in S["app"].url_map.iter_rules() if re.fullmatch(pattern, rule.rule)]


def methods_of(rules):
    found = set()
    for rule in rules:
        found |= set(rule.methods or [])
    return found


@check("The table of routes", "app.py loads, and has a Flask application named app")
def _():
    if not os.path.exists("app.py"):
        return "There is no app.py in this folder yet."
    with open("app.py", encoding="utf-8-sig", errors="replace") as handle:
        source = handle.read()
    if re.search(r"^app\.run\(", source, re.M):
        return "app.py starts a server by itself, with app.run(...). Remove that line: this course starts the server with 'flask run'."
    try:
        module = importlib.import_module("app")
    except SystemExit:
        return "app.py stopped Python while it was loading (sys.exit or exit)."
    except ModuleNotFoundError as error:
        if error.name == "flask":
            return "This Python has no Flask. Activate the project's environment, then run the checker again (Section 7.1)."
        return "Python could not load app.py. ModuleNotFoundError: " + str(error)
    except Exception as error:
        return "Python could not load app.py. " + type(error).__name__ + ": " + str(error)
    app = getattr(module, "app", None)
    if app is None or not hasattr(app, "test_client"):
        return "app.py needs the line  app = Flask(__name__)"
    app.config["PROPAGATE_EXCEPTIONS"] = True     # so that send() can report what a crash was
    S["app"] = app
    S["client"] = app.test_client()


@check("The table of routes", "the collection's path answers GET and POST")
def _():
    need("app" in S and "path" in S, "app.py and the collection in contract.json have to be right first.")
    found = methods_of(rules_for(re.escape(S["path"])))
    lacking = [method for method in ["GET", "POST"] if method not in found]
    if lacking:
        return "No route for " + " or ".join(lacking) + " " + S["path"] + ". Run 'flask routes' to see your table."


@check("The table of routes", "the path of one item answers GET, PUT and DELETE")
def _():
    need("app" in S and "path" in S, "app.py and the collection in contract.json have to be right first.")
    S["item_rules"] = rules_for(re.escape(S["path"]) + "/<[^/<>]+>")
    found = methods_of(S["item_rules"])
    lacking = [method for method in ["GET", "PUT", "DELETE"] if method not in found]
    if lacking:
        return "No route for " + ", ".join(lacking) + " " + S["path"] + "/<an id>. Run 'flask routes' to see your table."


@check("The table of routes", "the id in the path uses the int converter")
def _():
    need(S.get("item_rules"), "There is no rule with an id in it yet.")
    plain = [rule.rule for rule in S["item_rules"]
             if not re.fullmatch(re.escape(S["path"]) + r"/<int:[A-Za-z_][A-Za-z0-9_]*>", rule.rule)]
    if plain:
        return "Write the blank as <int:...> (Section 8.1). Found: " + ", ".join(sorted(set(plain)))


@check("The table of routes", "no path has a verb in it")
def _():
    need("app" in S, "app.py has to load first.")
    verbs = r"(get|add|create|new|delete|remove|update|edit|list|show|make|set)([A-Z_\-].*)?"
    guilty = []
    for rule in S["app"].url_map.iter_rules():
        if rule.endpoint == "static":
            continue
        for segment in rule.rule.split("/"):
            if segment and not segment.startswith("<") and re.fullmatch(verbs, segment):
                guilty.append(rule.rule)
    if guilty:
        return "The method is the verb (Section 8.7). Rename: " + ", ".join(sorted(set(guilty)))


# ----------------------------------------------------------------------------- reading

@check("Reading", "GET the collection: 200")
def _():
    need("path" in S, "The collection in contract.json has to be right first.")
    S["listing"] = send("GET", S["path"])
    if S["listing"].status != 200:
        return "GET " + S["path"] + " answered " + str(S["listing"].status) + "."


@check("Reading", "... and the Content-Type is application/json")
def _():
    need("listing" in S, "GET on the collection has to be sent first.")
    if not S["listing"].is_json():
        return "The Content-Type was " + show(S["listing"].content_type) + ". Return the list itself, and Flask writes the JSON (Section 8.2)."


@check("Reading", "... and the body is a list of at least 3 items")
def _():
    need("listing" in S, "GET on the collection has to be sent first.")
    data = S["listing"].data
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        return "The body has to be a JSON list of objects. Found: " + show(data)
    S["start"] = data
    if len(data) < 3:
        return "Start the list in app.py with three items or more. Found " + str(len(data)) + "."


@check("Reading", "every item has a whole-number id of its own, and every field of good")
def _():
    need("start" in S and "good" in S, "The list and good in contract.json have to be right first.")
    ids = [item.get("id") for item in S["start"]]
    if not all(is_whole(value) for value in ids) or len(set(ids)) != len(ids):
        return "The ids found: " + show(ids)
    for item in S["start"]:
        for name in S["good"]:
            fits = name in item and (kind(item[name]) == S["kinds"][name] or
                                     (S["kinds"][name] == "number" and is_whole(item[name])))
            if not fits:
                return "Item " + str(item["id"]) + ": the field " + name + " should be " + S["kinds"][name] + ", as in good. Found: " + show(item.get(name, "(missing)"))
    S["start_ids"] = ids


@check("Reading", "GET one item: 200, and the same item the list shows")
def _():
    need("start_ids" in S and S["start"], "The list has to be right first.")
    first = S["start"][0]
    answer = send("GET", S["path"] + "/" + str(first["id"]))
    if answer.status != 200 or answer.data != first:
        return "GET " + S["path"] + "/" + str(first["id"]) + " answered " + str(answer.status) + " with " + show(answer.data)


@check("Reading", 'GET an id that does not exist: 404, with a JSON "error"')
def _():
    need("start_ids" in S, "The list has to be right first.")
    S["missing"] = max(S["start_ids"] + [0]) + 1000
    return json_error(send("GET", S["path"] + "/" + str(S["missing"])), 404, "GET " + S["path"] + "/" + str(S["missing"]))


@check("Reading", "GET with a word where the id goes: 404")
def _():
    need("path" in S, "The collection in contract.json has to be right first.")
    answer = send("GET", S["path"] + "/abc")
    if answer.status != 404:
        return "GET " + S["path"] + "/abc answered " + str(answer.status) + "."


# ----------------------------------------------------------------------------- creating

@check("Creating", "POST good: 201")
def _():
    need("good" in S and "start_ids" in S, "Reading has to work first.")
    S["post1"] = send("POST", S["path"], S["good"])
    if S["post1"].status != 201:
        return "POST " + S["path"] + " answered " + str(S["post1"].status) + ". " + S["post1"].error_text()


@check("Creating", "... the body is the item as it was stored, with every value of good")
def _():
    need("post1" in S, "POST good has to be sent first.")
    data = S["post1"].data
    if not isinstance(data, dict) or any(data.get(name) != S["good"][name] for name in S["good"]):
        return "The answer's body was " + show(data)
    S["created"] = data


@check("Creating", "... with an id the server chose, that no other item has")
def _():
    need("created" in S, "The body of the answer has to be right first.")
    new_id = S["created"].get("id")
    if not is_whole(new_id) or new_id in S["start_ids"]:
        return "The id was " + show(new_id) + ", and the list already had " + show(S["start_ids"])
    S["new_id"] = new_id


@check("Creating", "GET the new item: 200, and the same item")
def _():
    need("new_id" in S, "The new item needs its id first.")
    answer = send("GET", S["path"] + "/" + str(S["new_id"]))
    if answer.status != 200 or answer.data != S["created"]:
        return "GET " + S["path"] + "/" + str(S["new_id"]) + " answered " + str(answer.status) + " with " + show(answer.data)


@check("Creating", "the list is one item longer")
def _():
    need("new_id" in S, "The new item needs its id first.")
    now = items_now()
    if len(now) != len(S["start"]) + 1:
        return "The list had " + str(len(S["start"])) + " items, and now has " + str(len(now)) + "."


@check("Creating", "POST good again: 201, and a different id")
def _():
    need("new_id" in S, "The new item needs its id first.")
    answer = send("POST", S["path"], S["good"])
    second = answer.data.get("id") if isinstance(answer.data, dict) else None
    if answer.status != 201 or not is_whole(second) or second == S["new_id"] or second in S["start_ids"]:
        return "The second POST answered " + str(answer.status) + " with " + show(answer.data)
    S["second_id"] = second


@check("Creating", "an id and an unknown field sent by the client are not stored")
def _():
    need("new_id" in S, "The new item needs its id first.")
    body = dict(S["good"])
    body["id"] = 987654
    body["zz_not_a_field"] = "x"
    answer = send("POST", S["path"], body)
    if answer.status != 201 or not isinstance(answer.data, dict):
        return "A good body with two extra keys answered " + str(answer.status) + ". Ignore what you did not ask for."
    if answer.data.get("id") == 987654:
        return "The client sent id 987654, and the server used it. The server chooses the id."
    if "zz_not_a_field" in answer.data:
        return "The client sent a field named zz_not_a_field, and it was stored. Build the item from your own fields (Section 8.4)."


@check("Creating", "a body without the JSON label, and a body of broken JSON, are refused and not stored")
def _():
    need("good" in S and "start" in S, "Reading has to work first.")
    before = len(items_now())
    text = json.dumps(S["good"])
    unlabelled = send("POST", S["path"], raw=text, content_type="application/x-www-form-urlencoded")
    broken = send("POST", S["path"], raw=text[:-1])
    after = len(items_now())
    if unlabelled.status not in (415, 400):
        return "A body labelled as a form (what 'curl -d' sends) answered " + str(unlabelled.status) + ". Read the body with request.get_json() and Flask answers 415."
    if broken.status != 400:
        return "JSON with its closing brace missing answered " + str(broken.status) + ". Read the body with request.get_json() and Flask answers 400."
    if after != before:
        return "One of the two was stored: the list grew from " + str(before) + " to " + str(after) + "."


# ----------------------------------------------------------------------------- refusing

@check("Refusing", "every body in bad: 400")
def _():
    need("bad" in S and "start" in S, "bad in contract.json, and reading, have to be right first.")
    S["before_bad"] = len(items_now())
    S["bad_answers"] = [send("POST", S["path"], entry["body"]) for entry in S["bad"]]
    S["after_bad"] = len(items_now())
    wrong = [str(n) + " (answered " + str(a.status) + ")" for n, a in enumerate(S["bad_answers"], 1) if a.status != 400]
    if wrong:
        return "Not refused with 400, counting the entries of bad from 1: " + ", ".join(wrong)


@check("Refusing", '... each with a JSON "error"')
def _():
    need("bad_answers" in S, "The bodies in bad have to be sent first.")
    wrong = [str(n) for n, a in enumerate(S["bad_answers"], 1) if not a.is_json() or a.error_text() == ""]
    if wrong:
        return 'No JSON body with an "error" text for entries: ' + ", ".join(wrong)


@check("Refusing", "... and each error names the field at fault")
def _():
    need("bad_answers" in S, "The bodies in bad have to be sent first.")
    for number, (entry, answer) in enumerate(zip(S["bad"], S["bad_answers"]), 1):
        if entry["field"].lower() not in answer.error_text().lower():
            return "Entry " + str(number) + " blames " + entry["field"] + ", and the server said: " + show(answer.error_text())


@check("Refusing", "... and none of them was stored")
def _():
    need("bad_answers" in S, "The bodies in bad have to be sent first.")
    if S["after_bad"] != S["before_bad"]:
        return "The list grew from " + str(S["before_bad"]) + " to " + str(S["after_bad"]) + " items."


@check("Refusing", "good with one field left out, for each field in turn: 400, naming that field")
def _():
    need("good" in S and "start" in S, "Reading has to work first.")
    for name in S["good"]:
        body = {key: value for key, value in S["good"].items() if key != name}
        answer = send("POST", S["path"], body)
        if answer.status != 400 or name.lower() not in answer.error_text().lower():
            return "Without " + name + ": answered " + str(answer.status) + ", error " + show(answer.error_text())


@check("Refusing", "a body that is not an object (a list, a text, a number, null, true): 400")
def _():
    need("good" in S and "start" in S, "Reading has to work first.")
    for raw in ["[]", '"hello"', "5", "null", "true"]:
        answer = send("POST", S["path"], raw=raw)
        if answer.status != 400:
            return "The body " + raw + " answered " + str(answer.status) + ". Test isinstance(data, dict) first (Section 8.5)."


@check("Refusing", "a number where text belongs, and text where a number belongs: 400")
def _():
    need("good" in S and "start" in S, "Reading has to work first.")
    for name, sort in S["kinds"].items():
        body = dict(S["good"])
        body[name] = 5 if sort == "text" else "12"
        answer = send("POST", S["path"], body)
        if answer.status != 400:
            return "With " + name + " set to " + show(body[name]) + ": answered " + str(answer.status) + ". Check the type of each value."


@check("Refusing", "true where a whole number belongs: 400")
def _():
    need("good" in S and "start" in S, "Reading has to work first.")
    for name, sort in S["kinds"].items():
        if sort != "whole number":
            continue
        body = dict(S["good"])
        body[name] = True
        answer = send("POST", S["path"], body)
        if answer.status != 400:
            return "With " + name + " set to true: answered " + str(answer.status) + ". In Python, isinstance(True, int) is True."


# ----------------------------------------------------------------------------- replacing

def item_path():
    need("new_id" in S and "changed" in S, "Creating, and changed in contract.json, have to be right first.")
    return S["path"] + "/" + str(S["new_id"])


@check("Replacing", "PUT changed on the new item: 200")
def _():
    S["put1"] = send("PUT", item_path(), S["changed"])
    if S["put1"].status != 200:
        return "PUT " + item_path() + " answered " + str(S["put1"].status) + ". " + S["put1"].error_text()


@check("Replacing", "... the body has every value of changed, and the id it had")
def _():
    need("put1" in S, "The PUT has to be sent first.")
    S["expected"] = dict(S["changed"])
    S["expected"]["id"] = S["new_id"]
    if S["put1"].data != S["expected"]:
        return "Expected " + show(S["expected"]) + ", and the answer was " + show(S["put1"].data)


@check("Replacing", "... and GET shows the item as changed")
def _():
    need("expected" in S, "The PUT has to be sent first.")
    answer = send("GET", item_path())
    if answer.status != 200 or answer.data != S["expected"]:
        return "GET " + item_path() + " answered " + str(answer.status) + " with " + show(answer.data)


@check("Replacing", "the same PUT again: the same answer, and the list is no longer")
def _():
    need("expected" in S, "The PUT has to be sent first.")
    before = len(items_now())
    answer = send("PUT", item_path(), S["changed"])
    after = len(items_now())
    if answer.status != 200 or answer.data != S["expected"] or after != before:
        return "The second PUT answered " + str(answer.status) + " with " + show(answer.data) + "; the list went from " + str(before) + " to " + str(after) + " items."


@check("Replacing", "an id in the body does not move the item: the address decides")
def _():
    need("expected" in S, "The PUT has to be sent first.")
    body = dict(S["changed"])
    body["id"] = 987654
    answer = send("PUT", item_path(), body)
    again = send("GET", item_path())
    if answer.status != 200 or again.status != 200 or again.data != S["expected"]:
        return "After a PUT whose body carried id 987654, GET " + item_path() + " answered " + str(again.status) + " with " + show(again.data)


@check("Replacing", 'PUT on an id that does not exist: 404, with a JSON "error"')
def _():
    need("missing" in S and "changed" in S, "Reading, and changed in contract.json, have to be right first.")
    return json_error(send("PUT", S["path"] + "/" + str(S["missing"]), S["changed"]), 404, "PUT " + S["path"] + "/" + str(S["missing"]))


@check("Replacing", "PUT with the first body of bad: 400, and the item is not touched")
def _():
    need("expected" in S and "bad" in S, "The PUT, and bad in contract.json, have to be right first.")
    answer = send("PUT", item_path(), S["bad"][0]["body"])
    advice = json_error(answer, 400, "PUT with a bad body")
    if advice:
        return advice
    again = send("GET", item_path())
    if again.data != S["expected"]:
        return "The PUT was refused, and the item changed anyway. It is now " + show(again.data)


@check("Replacing", "PUT with a list for a body: 400")
def _():
    answer = send("PUT", item_path(), raw="[]")
    if answer.status != 400:
        return "PUT with the body [] answered " + str(answer.status) + "."


# ----------------------------------------------------------------------------- deleting

def second_path():
    need("second_id" in S, "Creating has to work first.")
    return S["path"] + "/" + str(S["second_id"])


@check("Deleting", "DELETE an item: 204, and no body")
def _():
    S["before_delete"] = len(items_now())
    answer = send("DELETE", second_path())
    S["deleted"] = True
    if answer.status != 204 or answer.text != "":
        return "DELETE " + second_path() + " answered " + str(answer.status) + " with a body of " + str(len(answer.text)) + " characters."


@check("Deleting", "GET the deleted item: 404")
def _():
    need(S.get("deleted"), "The DELETE has to be sent first.")
    answer = send("GET", second_path())
    if answer.status != 404:
        return "GET " + second_path() + " answered " + str(answer.status) + " after the DELETE."


@check("Deleting", 'DELETE it again: 404, with a JSON "error"')
def _():
    need(S.get("deleted"), "The DELETE has to be sent first.")
    return json_error(send("DELETE", second_path()), 404, "The second DELETE")


@check("Deleting", "the list is one item shorter, and every other item is still there")
def _():
    need(S.get("deleted") and "new_id" in S, "The DELETE has to be sent first.")
    now = items_now()
    ids = [item.get("id") for item in now if isinstance(item, dict)]
    if len(now) != S["before_delete"] - 1 or S["second_id"] in ids or S["new_id"] not in ids:
        return "Before: " + str(S["before_delete"]) + " items. Now: " + str(len(now)) + ", with ids " + show(ids)


# ----------------------------------------------------------------------------- the rest

@check("The rest", "PATCH on an item: 405, from the table of routes")
def _():
    need(S.get("start_ids"), "Reading has to work first.")
    path = S["path"] + "/" + str(S["start_ids"][0])
    answer = send("PATCH", path, S["good"])
    if answer.status != 405:
        return "PATCH " + path + " answered " + str(answer.status) + "."


@check("The rest", "DELETE on the whole collection: 405")
def _():
    need("start_ids" in S, "Reading has to work first.")
    answer = send("DELETE", S["path"])
    if answer.status != 405:
        return "DELETE " + S["path"] + " answered " + str(answer.status) + ". Nobody should be able to empty the collection with one request."


@check("The rest", "the route of your own design (extra in contract.json): 200, with JSON")
def _():
    need("path" in S and "client" in S, "app.py and the collection in contract.json have to be right first.")
    extra = S["contract"].get("extra")
    if not isinstance(extra, str) or not extra.startswith(S["path"] + "/") or "<" in extra or extra == S["path"] + "/":
        return "extra has to be a path that begins " + S["path"] + "/ and has no blank in it. Found: " + show(extra)
    answer = send("GET", extra)
    if answer.status != 200 or not answer.is_json():
        return "GET " + extra + " answered " + str(answer.status) + " with Content-Type " + show(answer.content_type)


@check("The rest", "not one request in this whole run was answered with a 5xx")
def _():
    need("start_ids" in S, "Reading has to work first.")
    crashed = [m + " " + p + " -> " + str(s) + (" (" + note + ")" if note else "") for m, p, s, note in SENT if s >= 500]
    if crashed:
        return str(len(crashed)) + " of " + str(len(SENT)) + " requests. The first: " + crashed[0][:200]


# ----------------------------------------------------------------------------- the query string

TIMING = re.compile(r"app;dur=\d+(\.\d+)?")
SEEN_HEADERS = []    # (what was asked, the Server-Timing header or None), for the check of the header


def seen(what, answer):
    SEEN_HEADERS.append((what, answer.headers.get("Server-Timing")))
    return answer


def search_text(item):
    return str(item.get(S["search"], ""))


@check("contract.json, for Project 5", "search names a field of good that holds text")
def _():
    S["FIRST_NEW"] = len(SENT)
    need("good" in S, "good has to be right first.")
    name = S["contract"].get("search")
    if not isinstance(name, str) or name not in S["good"]:
        return 'Add a line such as  "search": "title"  with the name of one of your fields. Found: ' + show(name)
    if S["kinds"][name] != "text":
        return "The field " + name + " holds a " + S["kinds"][name] + ". Choose a field that holds text."
    S["search"] = name


@check("The query string", "?q= with a piece of one item's text, in other capitals: 200, and a list with that item in it")
def _():
    need("search" in S and "start" in S, "search in contract.json, and Reading, have to be right first.")
    target = None
    for item in S["start"]:
        text = search_text(item).strip()
        if len(text) >= 3:
            target = item
            break
    need(target is not None, "No item written in app.py has 3 characters or more in its field " + S["search"] + ".")
    piece = search_text(target).strip()[:4].swapcase()
    S["piece"] = piece
    answer = seen("a search", send("GET", S["path"], query={"q": piece}))
    if answer.status != 200 or not isinstance(answer.data, list):
        return "GET " + S["path"] + "?q=" + piece + " answered " + str(answer.status) + ", and 200 with a list was expected."
    if target.get("id") not in [item.get("id") for item in answer.data if isinstance(item, dict)]:
        return "GET " + S["path"] + "?q=" + piece + " did not return item " + str(target.get("id")) + ", whose " + S["search"] + " is " + show(search_text(target)) + ". Compare in lower case on both sides (Section 10.2)."
    S["found"] = answer.data


@check("The query string", "... and every item in that list has the text, and the list without ?q= is as long as before")
def _():
    need("found" in S, "The search above has to work first.")
    wrong = [item for item in S["found"] if not isinstance(item, dict) or S["piece"].lower() not in search_text(item).lower()]
    if wrong:
        return "?q=" + S["piece"] + " also returned " + show(wrong[0]) + ", which does not have that text in its " + S["search"] + "."
    if len(items_now()) < len(S["found"]):
        return "The plain list is shorter than the search's answer."
    if len(S["found"]) == len(items_now()) and len(S["found"]) > 1:
        texts = [search_text(item).lower() for item in items_now()]
        if not all(S["piece"].lower() in text for text in texts):
            return "The search returned every item."


@check("The query string", "?q= with a text that no item has: 200, and an empty list")
def _():
    need("found" in S, "The search above has to work first.")
    answer = seen("a search that finds nothing", send("GET", S["path"], query={"q": "zqxjv-no-such-text"}))
    if answer.status != 200 or answer.data != []:
        return "It answered " + str(answer.status) + " with " + show(answer.data) + ". Finding nothing is not an error: 200 and []."


@check("The query string", "?limit=1: one item, the first of the list. ?limit=1000: all of them")
def _():
    need("start" in S, "Reading has to work first.")
    everything = items_now()
    one = seen("a limit", send("GET", S["path"], query={"limit": "1"}))
    if one.status != 200 or not isinstance(one.data, list) or len(one.data) != 1:
        return "?limit=1 answered " + str(one.status) + " with " + show(one.data) + ". A slice does it: found[:limit]."
    if one.data[0] != everything[0]:
        return "?limit=1 returned " + show(one.data[0]) + ", and the first item of the list is " + show(everything[0]) + "."
    many = send("GET", S["path"], query={"limit": "1000"})
    if many.status != 200 or many.data != everything:
        return "?limit=1000 answered " + str(many.status) + " with " + str(len(many.data) if isinstance(many.data, list) else 0) + " items, and the list has " + str(len(everything)) + "."
    S["limit_ok"] = True


@check("The query string", "?q= and ?limit= together: the search first, then the limit")
def _():
    need("found" in S and S.get("limit_ok") and "good" in S, "The search and the limit have to work first, each alone.")
    made = []
    for _ in range(2):
        answer = send("POST", S["path"], S["good"])
        need(answer.status == 201 and isinstance(answer.data, dict), "POST good has to answer 201 first.")
        made.append(answer.data.get("id"))
    text = str(S["good"][S["search"]]).strip()
    try:
        both = send("GET", S["path"], query={"q": text, "limit": "1"})
        alone = send("GET", S["path"], query={"q": text})
    finally:
        for number in made:
            send("DELETE", S["path"] + "/" + str(number))
    if alone.status != 200 or not isinstance(alone.data, list) or len(alone.data) < 2:
        return "After two items like good were added, ?q=" + text + " found " + show(alone.data) + "."
    if both.status != 200 or not isinstance(both.data, list) or len(both.data) != 1:
        return "?q=" + text + "&limit=1 answered " + str(both.status) + " with " + show(both.data) + ", and one item was expected: the first that the search finds."
    if both.data[0] != alone.data[0]:
        return "?q=" + text + "&limit=1 returned " + show(both.data[0]) + ", and the first item the search finds is " + show(alone.data[0]) + "."


@check("The query string", 'a limit that is not a whole number above 0 (abc, 0, -1, 1.5, and the character ²): 400, with a JSON "error" that names limit')
def _():
    need(S.get("limit_ok"), "The limit has to work first.")
    for value in ["abc", "0", "-1", "1.5", "\u00b2"]:
        answer = send("GET", S["path"], query={"limit": value})
        shown = "?limit=" + ("the character ² (a small raised 2)" if value == "\u00b2" else value)
        advice = json_error(answer, 400, "GET " + S["path"] + shown)
        if advice:
            if answer.status == 500:
                advice += " Python said: " + answer.text[:120]
            elif answer.status == 200:
                advice += " request.args.get(\"limit\", type=int) gives None for a bad value, the same as for no limit at all. Read the text, and check it yourself."
            return advice
        if "limit" not in answer.error_text():
            return shown + " was refused with " + show(answer.error_text()) + ", which does not name limit."


# ----------------------------------------------------------------------------- building the response

@check("Building the response", "GET / : a redirect to the list")
def _():
    need("path" in S and "client" in S, "app.py and the collection in contract.json have to be right first.")
    answer = seen("the redirect", send("GET", "/"))
    where = answer.headers.get("Location", "")
    if answer.status not in (301, 302, 303, 307, 308):
        return "GET / answered " + str(answer.status) + ". Section 10.5: return redirect(url_for(...)) with the name of the view of your list."
    if where.split("?")[0].rstrip("/") not in (S["path"], "http://localhost" + S["path"]):
        return "GET / redirects to " + show(where) + ", and " + S["path"] + " was expected."


@check("Building the response", "POST good: 201, with a Location header that is the address of the new item")
def _():
    need("good" in S and "start" in S, "Reading has to work first.")
    answer = seen("a 201", send("POST", S["path"], S["good"]))
    need(answer.status == 201 and isinstance(answer.data, dict), "POST good has to answer 201 first.")
    S["made_id"] = answer.data.get("id")
    where = answer.headers.get("Location")
    if where is None:
        return "The 201 has no Location header. Section 10.4: return the item, 201, and a dict with the header."
    expected = S["path"] + "/" + str(S["made_id"])
    if where not in (expected, "http://localhost" + expected):
        return "Location is " + show(where) + ", and " + expected + " was expected."
    S["made_at"] = expected


@check("Building the response", "... and a GET of that address returns the item")
def _():
    need("made_at" in S, "The Location header has to be right first.")
    answer = send("GET", S["made_at"])
    if answer.status != 200 or not isinstance(answer.data, dict) or answer.data.get("id") != S["made_id"]:
        return "GET " + S["made_at"] + " answered " + str(answer.status) + " with " + show(answer.data) + "."


@check("Building the response", "app.py builds its addresses from the table: url_for for the Location and for the redirect")
def _():
    need("client" in S, "app.py has to load first.")
    with open("app.py", encoding="utf-8-sig", errors="replace") as handle:
        source = handle.read()
    count = len(re.findall(r"\burl_for\(", source))
    if count < 2:
        return "url_for( appears " + str(count) + " times in app.py, and 2 or more were expected: once for the Location, once for the redirect (Section 10.5)."
    if re.search(r"""["']Location["']\s*:\s*["']/""", source):
        return "The Location header is built from a path typed as text. Build it with url_for and the name of the view."


# ----------------------------------------------------------------------------- errors in JSON

@check("Errors in JSON", 'an address that no rule matches: 404, with a JSON "error"')
def _():
    need("client" in S, "app.py has to load first.")
    answer = seen("a 404", send("GET", "/zqxjv/no/such/place"))
    S["no_place"] = answer.error_text()
    return json_error(answer, 404, "GET /zqxjv/no/such/place")


@check("Errors in JSON", "an item that does not exist: 404, with a sentence of your own that has the id in it")
def _():
    need("missing" in S and "no_place" in S, "Reading, and the check above, have to work first.")
    answer = send("GET", S["path"] + "/" + str(S["missing"]))
    advice = json_error(answer, 404, "GET " + S["path"] + "/" + str(S["missing"]))
    if advice:
        return advice
    if str(S["missing"]) not in answer.error_text():
        return "The sentence is " + show(answer.error_text()) + ". Say which item is missing: abort(404, description=...) carries your sentence to the handler (Section 10.6)."
    if answer.error_text() == S["no_place"]:
        return "A missing item and a missing address get the same sentence."


@check("Errors in JSON", 'broken JSON: 400, with a JSON "error". A body without the JSON label: 415, with a JSON "error"')
def _():
    need("good" in S and "start" in S, "Reading has to work first.")
    text = json.dumps(S["good"])
    broken = send("POST", S["path"], raw=text[:-1])
    advice = json_error(broken, 400, "A body with its closing brace missing")
    if advice:
        return advice + " Flask raises this 400 itself, so only a handler can put it into JSON: @app.errorhandler(400)."
    unlabelled = send("POST", S["path"], raw=text, content_type="application/x-www-form-urlencoded")
    advice = json_error(unlabelled, 415, "A body labelled as a form")
    if advice:
        return advice + " Add @app.errorhandler(415) to the stack."


@check("Errors in JSON", 'the wrong method for a path: 405, with a JSON "error", and still with its Allow header')
def _():
    need(S.get("start_ids"), "Reading has to work first.")
    path = S["path"] + "/" + str(S["start_ids"][0])
    answer = seen("a 405", send("PATCH", path, S["good"]))
    advice = json_error(answer, 405, "PATCH " + path)
    if advice:
        return advice
    allow = [word.strip().upper() for word in answer.headers.get("Allow", "").split(",") if word.strip()]
    missing = [word for word in ("GET", "PUT", "DELETE") if word not in allow]
    if missing:
        return "The 405 for " + path + " has the Allow header " + show(answer.headers.get("Allow")) + ", without " + ", ".join(missing) + ". A handler that returns only a body and a code loses the header: return it as the third value, built from error.valid_methods."


@check("Errors in JSON", 'a view that raises an exception: 500, with a JSON "error", and nothing of the exception in it')
def _():
    need("client" in S and isinstance(S["contract"].get("extra"), str), "app.py has to load, and extra has to be in contract.json.")
    app = S["app"]
    endpoint = None
    try:
        endpoint, _values = app.url_map.bind("localhost").match(S["contract"]["extra"], method="GET")
    except Exception:
        pass
    need(endpoint is not None, "The table of routes has no rule for " + show(S["contract"]["extra"]) + ".")
    kept = app.view_functions[endpoint]

    def broken_view(**_values):
        return {"answer": 1 / 0}

    app.view_functions[endpoint] = broken_view
    app.config["PROPAGATE_EXCEPTIONS"] = False
    quiet = app.logger.disabled
    app.logger.disabled = True            # Flask writes the traceback of a 500 to its log; this one is the checker's doing
    try:
        response = S["client"].get(S["contract"]["extra"])
        data = response.get_json(silent=True) if response.is_json else None
        text = response.get_data(as_text=True)
        SEEN_HEADERS.append(("a 500", response.headers.get("Server-Timing")))
    except Exception as error:
        return "With a view that divides by zero, the exception came out of the application: " + type(error).__name__ + "."
    finally:
        app.view_functions[endpoint] = kept
        app.config["PROPAGATE_EXCEPTIONS"] = True
        app.logger.disabled = quiet
    if response.status_code != 500:
        return "With a view that divides by zero, the answer was " + str(response.status_code) + "."
    if not isinstance(data, dict) or not isinstance(data.get("error"), str) or data["error"] == "":
        return 'The 500 is not JSON with an "error" text: it is Flask\'s own page. Add @app.errorhandler(500) to the stack (Section 10.6).'
    if "ZeroDivisionError" in text or "division by zero" in text:
        return "The 500 tells the client what went wrong inside: " + show(data["error"]) + ". A client gets a general sentence, and the details go to the log."


# ----------------------------------------------------------------------------- every response

@check("Every response", "GET /about: 200, with the owner from the environment and the version of the Python that runs the application")
def _():
    need("client" in S, "app.py has to load first.")
    import platform
    answer = seen("/about", send("GET", "/about"))
    if answer.status != 200 or not isinstance(answer.data, dict):
        return "GET /about answered " + str(answer.status) + " with " + show(answer.data) + "."
    if answer.data.get("python") != platform.python_version():
        return 'In /about, "python" is ' + show(answer.data.get("python")) + ", and this Python is " + platform.python_version() + ". platform.python_version() gives it."
    if answer.data.get("owner") != CHECKER_OWNER:
        return 'In /about, "owner" is ' + show(answer.data.get("owner")) + ". The checker put " + show(CHECKER_OWNER) + " into the environment variable API_OWNER before app.py was loaded. Read it with os.environ.get(\"API_OWNER\", \"not set\") (Section 6.2)."


@check("Every response", "... and without the variable, the owner is \"not set\", and nothing stops")
def _():
    need("client" in S, "app.py has to load first.")
    with open("app.py", encoding="utf-8-sig", errors="replace") as handle:
        source = handle.read()
    if "API_OWNER" not in source:
        return "app.py never mentions API_OWNER."
    if re.search(r"""os\.environ\[\s*["']API_OWNER["']\s*\]""", source):
        return "os.environ[\"API_OWNER\"] stops the application on a computer where the variable is not set. Use os.environ.get(\"API_OWNER\", \"not set\")."
    if not re.search(r"""["']not set["']""", source):
        return "The value for a computer without the variable should be the text  not set."
    if "load_dotenv" in source or os.path.exists(".env"):
        return "This project needs no .env file and no load_dotenv: the variable is set on the host's Environment page, and nowhere else."


@check("Every response", "every answer carries Server-Timing: app;dur= and a number, the 404, the 405 and the 500 too")
def _():
    need(len(SEEN_HEADERS) >= 6, "The checks above have to run first.")
    without = [what for what, header in SEEN_HEADERS if header is None]
    if without:
        return "No Server-Timing header on: " + ", ".join(without) + ". An after_request function sets it on every response, whatever the view did (Section 10.7)."
    odd = [what + " (" + header + ")" for what, header in SEEN_HEADERS if not TIMING.fullmatch(header.strip())]
    if odd:
        return "The header should look like  app;dur=0.08 . Found on " + odd[0]


@check("Every response", "the requests of this project's checks: none was answered with a 5xx, apart from the one the checker caused")
def _():
    need("start_ids" in S and "FIRST_NEW" in S, "Reading has to work first.")
    crashed = [m + " " + p + " -> " + str(s) + (" (" + note + ")" if note else "") for m, p, s, note in SENT[S["FIRST_NEW"]:] if s >= 500]
    if crashed:
        return str(len(crashed)) + " requests. The first: " + crashed[0][:200]


# ----------------------------------------------------------------------------- run them

passed = 0
group_now = None
for group, label, function in CHECKS:
    if group != group_now:
        print()
        print(group)
        group_now = group
    try:
        advice = function()
    except Cannot as reason:
        advice = "Not checked. " + str(reason)
    if advice:
        print("    FAIL " + label)
        print("         " + advice)
    else:
        passed += 1
        print("    ok   " + label)

print()
print(str(passed) + " of " + str(len(CHECKS)) + " checks passed")
if passed != len(CHECKS):
    sys.exit(1)
