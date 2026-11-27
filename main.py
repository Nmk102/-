from data import GAME_STATE, START
import os

room = START
while True:
    os.system("cls" if os.name == "nt" else "clear")
    current = GAME_STATE[room]
    print()
    print(current["title"])
    print(current["prompt"])
    if current["status"] != "active":
        if current["status"] == "victory":
            print("Victory!")
        else:
            print("Game Over")
        answer = input("Restart or Exit? (r/e): ")
        if answer == "r":
            room = START
            continue
        break
    for i in range(len(current["choices"])):
        print(str(i + 1) + ". " + current["choices"][i]["text"])
    answer = input("> ")
    if answer.isdigit() and 1 <= int(answer) <= len(current["choices"]):
        room = current["choices"][int(answer) - 1]["next"]
    else:
        print("Wrong choice")
