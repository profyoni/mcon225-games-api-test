# What was hard

**1. The bug that cost you the most time.** What did you see: a status, the last line of a
traceback, or a line from a checker? What did you try that did not help? What was the cause?
`GET /games/quickest` answered `404` with Flask's HTML page, although the function was in the
file. I restarted the server and retyped the address, and neither helped. `flask routes` showed
no `quickest` row at all: I had written the function and forgotten the `@app.route` line above
it. The table of routes is the first place to look, not the last.

**2. One line of `tests/check_api.py`'s output that said FAIL at first, and taught you
something.** Copy the line, and say what you changed because of it.
`FAIL true where a whole number belongs: 400`. My check used `isinstance(value, int)`, and
`True` passed it. I added a small function that says no to a `bool` before it asks about `int`.

**3. If you started this project again tomorrow, what would you do in a different order?**
I would write the bodies in `contract.json` before the checking function, and not after. The bad
bodies are a list of what the function has to refuse, so they are the plan for it.
