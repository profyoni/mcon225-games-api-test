"""Checker for your API (Project 4). Run it from your project folder, with the environment active:

    python tests/check_api.py

It reads contract.json to learn what your API is about. Then it loads app.py the way
"flask run" does, and sends it requests without starting a server. Nothing goes over the
network and none of your files is changed. Every run starts from the items written in app.py.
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

    def is_json(self):
        return self.content_type.startswith("application/json")

    def error_text(self):
        if isinstance(self.data, dict) and isinstance(self.data.get("error"), str):
            return self.data["error"]
        return ""


def send(method, path, body=NO_BODY, raw=None, content_type="application/json"):
    """Send one request to the application; never raises."""
    need("client" in S, "app.py has to load first.")
    options = {"method": method}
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
        note = ""
    except Exception as error:      # the view function raised, and Flask passed it on
        note = type(error).__name__ + ": " + str(error)
        answer = Answer(500, "", note, None)
    SENT.append((method, path, answer.status, note))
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
