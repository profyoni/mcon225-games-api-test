# Project 4 — notes

**Name:** Benji

## Part 6 · Nine kinds of answer

Each row is one request to your own server. Copy the command exactly as you typed it, and the
status line and `Content-Type` exactly as they came back. Under **Who answered**, write the name
of one of your functions, or "Flask".

| # | The answer to collect | The command | Status line | Content-Type | Who answered |
|---|---|---|---|---|---|
| 1 | `200`, with the whole list | `curl -i http://127.0.0.1:5000/games` | `HTTP/1.1 200 OK` | `application/json` | `list_games` |
| 2 | `201` | `curl -i --json "@bodies/good.json" http://127.0.0.1:5000/games` | `HTTP/1.1 201 CREATED` | `application/json` | `add_game` |
| 3 | `204` | `curl -i -X DELETE http://127.0.0.1:5000/games/4` | `HTTP/1.1 204 NO CONTENT` | `text/html; charset=utf-8`, with no body under it | `delete_game` |
| 4 | `400`, written by your code | `curl -i --json "@bodies/bad.json" http://127.0.0.1:5000/games` | `HTTP/1.1 400 BAD REQUEST` | `application/json` | `add_game`, after `problem_with` found 40 players |
| 5 | `400`, written by Flask | `curl -i --json "@bodies/broken.json" http://127.0.0.1:5000/games` | `HTTP/1.1 400 BAD REQUEST` | `text/html; charset=utf-8` | Flask, inside `request.get_json()` |
| 6 | `404`, written by your code | `curl -i http://127.0.0.1:5000/games/99` | `HTTP/1.1 404 NOT FOUND` | `application/json` | `show_game` |
| 7 | `404`, written by Flask | `curl -i http://127.0.0.1:5000/games/abc` | `HTTP/1.1 404 NOT FOUND` | `text/html; charset=utf-8` | Flask: `abc` does not fit `<int:game_id>`, so no rule matched |
| 8 | `405` | `curl -i -X PATCH http://127.0.0.1:5000/games/1` | `HTTP/1.1 405 METHOD NOT ALLOWED` | `text/html; charset=utf-8` | Flask, from the table of routes |
| 9 | `415` | `curl -i -d "@bodies/good.json" http://127.0.0.1:5000/games` | `HTTP/1.1 415 UNSUPPORTED MEDIA TYPE` | `text/html; charset=utf-8` | Flask, inside `request.get_json()` |

Rows 4 and 5 have the same status, and so have rows 6 and 7. A client program cannot read
English. What in each response tells it which of the two it has received? The `Content-Type`
header. Everything my own functions send is `application/json`, with an `error` key the client
can read. The pages Flask writes by itself are `text/html`. That is true of this API, and not
of HTTP in general.

## Part 7 · Three experiments

### a. Stop and start

What `GET` on your collection listed before you stopped the server, and what it listed after you
started it again: four games before (Catan, Codenames, Chess, and Azul with id 4), and three
after. Azul was gone.

Why, in one or two sentences. Name the line of `app.py` that explains it. The games live in the
list that `GAMES = [` builds near the top of `app.py`. A new server reads the file from the top
and builds that list again, with the three games written there. Nothing kept the fourth one.

### b. Twice

| The request | How many items the list has afterwards |
|---|---|
| `POST` with your good body | 4 |
| the same `POST` again | 5 |
| `PUT` with your changed body, on the first new item | 5 |
| the same `PUT` again | 5 |

A client sent a request, and the connection dropped before any answer came. For which of your
five routes is it safe to send the same request again without asking first, and for which one is
it not? What goes wrong in that one? The two `GET` routes, `PUT` and `DELETE` are safe to send
again: the shelf ends up the same whether the request arrived once or twice. (A second `DELETE`
is answered `404`, and the game is gone either way.) `POST` is not safe. If the first one did
arrive, the second puts another copy of the game on the shelf, with a new id.

### c. One that still gets through

Find a request body that your API accepts with `201`, and that a reasonable person would say
should not be in the collection. Paste it:

```json
{
  "title": "Catan",
  "players": 4,
  "minutes": 90
}
```

The shelf already had a Catan with exactly these values, and now it lists two.

What rule would refuse it? Would you add that rule? Why, or why not? The rule would be "no two
games with the same title", checked by looking through `GAMES` before adding. I would not add
it. A lounge can own two boxes of one game, and the API cannot tell a mistake from a second box.
I would sooner have the client ask "there is already a Catan, add another?" before it sends.
