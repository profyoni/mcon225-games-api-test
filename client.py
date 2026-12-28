import requests

URL = "http://127.0.0.1:5000/games"


def tour():
    # 1. What is on the shelf?
    response = requests.get(URL, timeout=10)
    response.raise_for_status()
    for game in response.json():
        print(game["id"], game["title"])

    # 2. Add a game. The server chooses its id.
    new_game = {"title": "Azul", "players": 4, "minutes": 35}
    response = requests.post(URL, json=new_game, timeout=10)
    response.raise_for_status()
    added = response.json()
    print("Added", added["title"], "with id", added["id"])
    item_url = URL + "/" + str(added["id"])

    # 3. Replace it.
    new_game["minutes"] = 45
    response = requests.put(item_url, json=new_game, timeout=10)
    response.raise_for_status()
    print("Now it takes", response.json()["minutes"], "minutes")

    # 4. Take it off the shelf.
    response = requests.delete(item_url, timeout=10)
    print("DELETE answered", response.status_code)

    # 5. Ask for it again. The server says no, and this program carries on.
    response = requests.get(item_url, timeout=10)
    print("GET answered", response.status_code, "-", response.json()["error"])

    # 6. Send a game with no title, and print the server's explanation.
    response = requests.post(URL, json={"players": 4, "minutes": 35}, timeout=10)
    print("POST answered", response.status_code, "-", response.json()["error"])


try:
    tour()
except requests.exceptions.ConnectionError:
    print("No server is answering at", URL)
    print("Start it in another window: flask run --debug")
