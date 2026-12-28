# Notes from the host

Write what your own terminal and your own Dashboard showed. Copy lines exactly. A short honest
answer is worth more than a long tidy one.

## Part 0 — before anything changes

**The three numbers of `python --version`, in this project's environment:**
(your answer here)

**The last line that `gunicorn app:app` printed on your own computer.** Then, in one sentence:
is something wrong with your project?
(your answer here)

## Part 6 — the deploy

**The address of your service:**
(your answer here)

**The first deploy.** Did it succeed? Copy the last five lines of its log.
(your answer here)

**One deploy, three acts.** From the log of a deploy that succeeded, copy one line of each act:
the fetch, the build, the start.
(your answer here)

**Which commit is live now?** Copy its seven characters from the Events page, and the line of
`git log --oneline` on your laptop that has the same seven.
(your answer here)

**The headers.** Run `curl -i` with your list's address on the host, and again on your laptop
with `flask run`. Name two headers that only the host's answer has, and say who added each.
(your answer here)

**`/about` on the host.** Copy the body. Where does each of its two values come from?
(your answer here)

## Part 7 — four experiments

**a. What a deploy forgets.** How many items did the list have after your `POST`? How many
after the deploy that followed? Where was the item kept, and why is it gone?
(your answer here)

**b. Two workers.** The twelve numbers, in order. Then the six status codes for the new item.
Why can a client not tell which answer it will get?
(your answer here)

**c. Asleep.** How many seconds did the first request take after twenty quiet minutes, and how
many the second? What did `Server-Timing` say on each? Where did the rest of the time go?
(your answer here)

**d. A stranger.** What did your classmate add to your list? Copy the line of your service's
log for their request. What does the last quoted part of it tell you about them?
(your answer here)

## Part 8 — the client, from the laptop

**What `python client.py` printed, with no server running on your computer:**
(your answer here)

**Which computer ran `client.py`, and which ran `app.py`?**
(your answer here)
