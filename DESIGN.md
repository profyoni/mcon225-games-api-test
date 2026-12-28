# Project 4 — design

**Name:** Benji

Write this file before `app.py` exists, and commit it. Your history shows the order, and
`tests/check_repo.py` looks at it. A design may change later. When it does, change this file in
the same commit as the code.

## 1 · The thing

My API keeps a collection of: board games on the shelf in the student lounge.

Who would use it, and for what, in one or two sentences: a page on the lounge's site that lists
what there is to play, and a small program at the front desk that adds a game when one is donated
and takes it off when the box goes missing.

## 2 · The fields of one item

The server adds `id`. Do not list it. Kind of value: text, whole number, number, or true/false.

| Field | Kind of value | What is allowed | A value that must be refused |
|---|---|---|---|
| `title` | text | any text that is not empty and not only spaces | `"   "` |
| `players` | whole number | the most people who can play: 1 to 12 | `40` |
| `minutes` | whole number | how long one game takes: 1 or more | `0`, and `"35"` |

## 3 · The routes

One row for each of the five routes. In the last column, name every way the request can fail,
with the status for each.

| Method | Path | What it does | Status when it works | What can go wrong, and the status |
|---|---|---|---|---|
| `GET` | `/games` | lists every game | `200` | nothing |
| `POST` | `/games` | adds a game; the server chooses the id | `201` | the body is not labelled JSON: `415`. It is not valid JSON: `400`. It is not a game: `400`, and the error names the field |
| `GET` | `/games/<int:game_id>` | shows one game | `200` | no game has that id: `404`. The id is not a number: `404`, from Flask |
| `PUT` | `/games/<int:game_id>` | replaces one game | `200` | no game has that id: `404`. The body is refused as for `POST`: `415` or `400` |
| `DELETE` | `/games/<int:game_id>` | takes one game off the shelf | `204` | no game has that id: `404` |

## 4 · The route of your own

Its path: `/games/quickest`

The question it answers about the whole collection: which game takes the least time? It answers
with that one game. If two games tie, it answers with the one that was on the shelf first.

What it answers when the collection is empty, and with which status: `404`, with
`{"error": "The shelf is empty."}`. There is no quickest game to show.

## 5 · Three items to start with

The three items that `app.py` will hold when the server starts, written as JSON:

```json
[
  {"id": 1, "title": "Catan", "players": 4, "minutes": 90},
  {"id": 2, "title": "Codenames", "players": 8, "minutes": 15},
  {"id": 3, "title": "Chess", "players": 2, "minutes": 40}
]
```

## 6 · One thing you left out

Name one field, or one rule, that you considered and decided against. Say why. I wanted a
`min_players` field as well as `players`, with the rule that the smaller number cannot be above
the larger one. That is a rule about two fields at once, and I could not say which field the
error should name. I kept one number, the most who can play, and wrote down what it means.
