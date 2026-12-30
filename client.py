import requests

BASE = "https://mcon225-games-api-test.onrender.com"
URL = BASE + "/games"


def tour():
    # 1. What is on the shelf? A service that was asleep needs up to a minute for this one.
    response = requests.get(URL, timeout=90)
    response.raise_for_status()
    for game in response.json():
        print(game["id"], game["title"])
    print("The server worked for", response.headers["Server-Timing"])

    # 2. Add a game. The server chooses its id, and says in Location where the game is now.
    new_game = {"title": "Azul", "players": 4, "minutes": 35}
    response = requests.post(URL, json=new_game, timeout=10)
    response.raise_for_status()
    added = response.json()
    item_url = BASE + response.headers["Location"]
    print("Added", added["title"], "at", item_url)

    # 3. Replace it.
    new_game["minutes"] = 45
    response = requests.put(item_url, json=new_game, timeout=10)
    response.raise_for_status()
    print("Now it takes", response.json()["minutes"], "minutes")

    # 4. Search for it, with any capitals.
    response = requests.get(URL, params={"q": "AZUL", "limit": 1}, timeout=10)
    response.raise_for_status()
    print("The search found", len(response.json()), "game")

    # 5. Take it off the shelf.
    response = requests.delete(item_url, timeout=10)
    print("DELETE answered", response.status_code)

    # 6. Ask for it again. The server says no, and this program carries on.
    response = requests.get(item_url, timeout=10)
    print("GET answered", response.status_code, "-", response.json()["error"])

    # 7. Send a game with no title, and print the server's explanation.
    response = requests.post(URL, json={"players": 4, "minutes": 35}, timeout=10)
    print("POST answered", response.status_code, "-", response.json()["error"])

    # 8. Ask for an address that the API does not have. The answer is JSON all the same.
    response = requests.get(BASE + "/nowhere", timeout=10)
    print("GET answered", response.status_code, "-", response.json()["error"])


try:
    tour()
except requests.exceptions.ConnectionError:
    print("No server is answering at", BASE)
