import os
import platform
import time

from flask import Flask, abort, g, redirect, request, url_for

app = Flask(__name__)

GAMES = [
    {"id": 1, "title": "Catan", "players": 4, "minutes": 90},
    {"id": 2, "title": "Codenames", "players": 8, "minutes": 15},
    {"id": 3, "title": "Chess", "players": 2, "minutes": 40},
]


def find_game(game_id):
    for game in GAMES:
        if game["id"] == game_id:
            return game
    return None


def next_id():
    if len(GAMES) == 0:
        return 1
    return GAMES[-1]["id"] + 1


def is_whole_number(value):
    if isinstance(value, bool):
        return False
    return isinstance(value, int)


def problem_with(data):
    if not isinstance(data, dict):
        return "A game is a JSON object with a title, players and minutes."
    for field in ["title", "players", "minutes"]:
        if field not in data:
            return "The field " + field + " is missing."
    if not isinstance(data["title"], str) or data["title"].strip() == "":
        return "The field title has to be text, and not empty."
    if not is_whole_number(data["players"]) or data["players"] < 1 or data["players"] > 12:
        return "The field players has to be a whole number from 1 to 12."
    if not is_whole_number(data["minutes"]) or data["minutes"] < 1:
        return "The field minutes has to be a whole number, 1 or more."
    return None


def not_found(game_id):
    abort(404, description="There is no game " + str(game_id) + ".")


def limit_asked():
    text = request.args.get("limit")
    if text is None:
        return None
    try:
        limit = int(text)
    except ValueError:
        limit = 0
    if limit < 1:
        abort(400, description="The parameter limit has to be a whole number, 1 or more.")
    return limit


@app.before_request
def start_clock():
    g.start = time.perf_counter()


@app.after_request
def add_timing(response):
    elapsed = (time.perf_counter() - g.start) * 1000
    response.headers["Server-Timing"] = "app;dur=" + str(round(elapsed, 2))
    return response


@app.errorhandler(400)
@app.errorhandler(404)
@app.errorhandler(415)
@app.errorhandler(500)
def json_error(error):
    return {"error": error.description}, error.code


@app.errorhandler(405)
def wrong_method(error):
    return {"error": error.description}, 405, {"Allow": ", ".join(error.valid_methods)}


@app.route("/")
def home():
    return redirect(url_for("list_games"))


@app.route("/about")
def about():
    return {
        "owner": os.environ.get("API_OWNER", "not set"),
        "python": platform.python_version(),
    }


@app.route("/games")
def list_games():
    limit = limit_asked()
    q = request.args.get("q")
    found = []
    for game in GAMES:
        if q is None or q.lower() in game["title"].lower():
            found.append(game)
    if limit is not None:
        found = found[:limit]
    return found


@app.route("/games", methods=["POST"])
def add_game():
    data = request.get_json()
    problem = problem_with(data)
    if problem is not None:
        abort(400, description=problem)
    game = {
        "id": next_id(),
        "title": data["title"],
        "players": data["players"],
        "minutes": data["minutes"],
    }
    GAMES.append(game)
    return game, 201, {"Location": url_for("show_game", game_id=game["id"])}


@app.route("/games/quickest")
def quickest_game():
    if len(GAMES) == 0:
        abort(404, description="The shelf is empty.")
    quickest = GAMES[0]
    for game in GAMES:
        if game["minutes"] < quickest["minutes"]:
            quickest = game
    return quickest


@app.route("/games/<int:game_id>")
def show_game(game_id):
    game = find_game(game_id)
    if game is None:
        not_found(game_id)
    return game


@app.route("/games/<int:game_id>", methods=["PUT"])
def replace_game(game_id):
    game = find_game(game_id)
    if game is None:
        not_found(game_id)
    data = request.get_json()
    problem = problem_with(data)
    if problem is not None:
        abort(400, description=problem)
    game["title"] = data["title"]
    game["players"] = data["players"]
    game["minutes"] = data["minutes"]
    return game


@app.route("/games/<int:game_id>", methods=["DELETE"])
def delete_game(game_id):
    game = find_game(game_id)
    if game is None:
        not_found(game_id)
    GAMES.remove(game)
    return "", 204
