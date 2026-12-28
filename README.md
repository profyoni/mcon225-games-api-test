# Game shelf API

A small JSON API for the board games on a lounge shelf, built with Flask for MCON 225, Project 4.
Each game has a title, the most players it seats, and the minutes one game takes. The server
chooses the ids. The games live in a Python list, so they go back to the first three whenever
the server starts again.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/games` | lists every game |
| `POST` | `/games` | adds a game |
| `GET` | `/games/<id>` | shows one game |
| `PUT` | `/games/<id>` | replaces one game |
| `DELETE` | `/games/<id>` | removes one game |
| `GET` | `/games/quickest` | shows the game that takes the least time |

To run it: create an environment, `pip install -r requirements.txt`, then `flask run --debug`.
`python client.py` takes the running API on a tour. `python tests/check_api.py` and
`python tests/check_repo.py` check the work.
