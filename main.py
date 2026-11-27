from data import GAME_STATE, START
import os
import shutil
import sys
import time

if os.name == "nt":
    os.system("")  # enable ANSI colors in Windows terminal

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
GRAY = "\033[90m"

WIDTH = min(64, shutil.get_terminal_size((80, 24)).columns - 2)

ART = {
    "dark_room": [
        "   .-----------------.   ",
        "   |  .   .     .    |   ",
        "   |      (o o)      |   ",
        "   |   .    -    .   |   ",
        "   '-----------------'   ",
    ],
    "under_bed": [
        "    ______________     ",
        "   |______________|    ",
        "   |  o o    -o-  |    ",
        "  _|_____________|_    ",
    ],
    "key_taken": [
        "     ,o.               ",
        "    8   8======+=+=    ",
        "     `o'               ",
    ],
    "window": [
        "    +-----+-----+      ",
        "    |  /  |     |      ",
        "    +-----+-----+      ",
        "    |     |  \\  |      ",
        "    +-----+-----+      ",
    ],
    "light": [
        "        _|_            ",
        "      /     \\          ",
        "      \\  *  /          ",
        "       '---'           ",
        "      /  |  \\          ",
    ],
    "note": [
        "    .--------.         ",
        "    | ~~~~~  |         ",
        "    | ~~~ ~~ |         ",
        "    | ~~~~   |         ",
        "    '--------'         ",
    ],
    "hallway": [
        "   |\\           /|     ",
        "   | \\  _____  / |     ",
        "   |  ||     ||  |     ",
        "   | /  ‾‾‾‾‾  \\ |     ",
        "   |/           \\|     ",
    ],
    "kitchen": [
        "    ____    _____      ",
        "   |    |  |  o  |     ",
        "   |____|  |_____|     ",
        "   ===============     ",
    ],
    "knife": [
        "   ______________        ",
        "  <______________|===]   ",
    ],
    "mirror_room": [
        "     .-------.         ",
        "    /  (o o)  \\        ",
        "   |    \\_/    |       ",
        "    \\         /        ",
        "     '-------'         ",
    ],
    "secret_passage": [
        "   ############        ",
        "   ##  ____  ##        ",
        "   ## |    | ##        ",
        "   ## |    | ##        ",
    ],
    "tunnel": [
        "    ___________        ",
        "   /  _______  \\       ",
        "  |  /       \\  |      ",
        "  |  |   .   |  |      ",
    ],
    "stairs": [
        "              ___      ",
        "          ___|         ",
        "      ___|             ",
        "  ___|                 ",
    ],
    "basement_door": [
        "    .--------.         ",
        "    |  ____  |         ",
        "    | |    | |         ",
        "    | |  o | |         ",
        "    '--------'         ",
    ],
    "basement": [
        "   ~~~~~~~~~~~~~~      ",
        "   |  ::   ::   |      ",
        "   |____________|      ",
    ],
    "furnace": [
        "     _________         ",
        "    |  (   )  |        ",
        "    |  )( )(  |        ",
        "    |_________|        ",
    ],
    "lever": [
        "        O              ",
        "         \\             ",
        "          \\            ",
        "       [=====]         ",
    ],
    "exit_door": [
        "    ##########         ",
        "    #  ||||  #         ",
        "    #  ||||  #         ",
        "    #  ||||o #         ",
        "    ##########         ",
    ],
    "attic": [
        "        /\\             ",
        "       /  \\            ",
        "      / [] \\           ",
        "     /______\\          ",
    ],
    "radio": [
        "        \\              ",
        "     ____\\____         ",
        "    | ((o)) ==|        ",
        "    |_________|        ",
    ],
}

GAME_OVER_ART = [
    r"   _____                         ____                 ",
    r"  / ____|                       / __ \                ",
    r" | |  __  __ _ _ __ ___   ___  | |  | |_   _____ _ __ ",
    r" | | |_ |/ _` | '_ ` _ \ / _ \ | |  | \ \ / / _ \ '__|",
    r" | |__| | (_| | | | | | |  __/ | |__| |\ V /  __/ |   ",
    r"  \_____|\__,_|_| |_| |_|\___|  \____/  \_/ \___|_|   ",
]

VICTORY_ART = [
    r" __      ___      _                   _ ",
    r" \ \    / (_)    | |                 | |",
    r"  \ \  / / _  ___| |_ ___  _ __ _   _| |",
    r"   \ \/ / | |/ __| __/ _ \| '__| | | | |",
    r"    \  /  | | (__| || (_) | |  | |_| |_|",
    r"     \/   |_|\___|\__\___/|_|   \__, (_)",
    r"                                 __/ |  ",
    r"                                |___/   ",
]

STATUS_COLOR = {"active": CYAN, "victory": GREEN, "game_over": RED}


def clear():
    os.system("cls" if os.name == "nt" else "clear")


def wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    if line:
        lines.append(line)
    return lines


def box_line(text, color=""):
    pad = WIDTH - 4 - len(text)
    return f"{GRAY}│{RESET} {color}{text}{RESET}{' ' * max(pad, 0)} {GRAY}│{RESET}"


def typewrite(text, delay=0.015):
    for ch in text:
        sys.stdout.write(ch)
        sys.stdout.flush()
        time.sleep(delay)
    print()


def draw_room(room, path):
    current = GAME_STATE[room]
    color = STATUS_COLOR.get(current["status"], CYAN)

    clear()
    trail = " → ".join(GAME_STATE[r]["title"] for r in path[-4:])
    if len(path) > 4:
        trail = "… → " + trail
    print(f"{DIM}Step {len(path)}  |  {trail}{RESET}")
    print()

    title = f" {current['title'].upper()} "
    side = (WIDTH - 2 - len(title)) // 2
    print(f"{GRAY}┌{'─' * side}{RESET}{BOLD}{color}{title}{RESET}"
          f"{GRAY}{'─' * (WIDTH - 2 - side - len(title))}┐{RESET}")
    art = ART.get(room)
    if art:
        print(box_line(""))
        lines = [line.rstrip() for line in art]
        indent = min(len(l) - len(l.lstrip()) for l in lines if l.strip())
        lines = [l[indent:] for l in lines]
        art_width = max(len(l) for l in lines)
        left = (WIDTH - 4 - art_width) // 2
        for line in lines:
            print(box_line(" " * left + line, YELLOW))
    print(box_line(""))
    print(f"{GRAY}└{'─' * (WIDTH - 2)}┘{RESET}")
    print()

    for line in wrap(current["prompt"], WIDTH - 2):
        sys.stdout.write("  ")
        typewrite(line)
    print()


def draw_ending(status):
    art, color = (VICTORY_ART, GREEN) if status == "victory" else (GAME_OVER_ART, RED)
    for line in art:
        print(f"{BOLD}{color}{line}{RESET}")
        time.sleep(0.05)
    print()


def main():
    room = START
    path = [room]
    while True:
        current = GAME_STATE[room]
        draw_room(room, path)

        if current["status"] != "active":
            draw_ending(current["status"])
            print(f"{DIM}Rooms visited: {len(path)}{RESET}")
            answer = input(f"{BOLD}Restart or Exit? (r/e): {RESET}").strip().lower()
            if answer == "r":
                room = START
                path = [room]
                continue
            break

        for i, choice in enumerate(current["choices"], 1):
            print(f"  {BOLD}{YELLOW}[{i}]{RESET} {choice['text']}")
        print()

        while True:
            answer = input(f"{CYAN}> {RESET}").strip()
            if answer.isdigit() and 1 <= int(answer) <= len(current["choices"]):
                room = current["choices"][int(answer) - 1]["next"]
                path.append(room)
                break
            print(f"  {RED}Wrong choice, enter 1-{len(current['choices'])}{RESET}")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print(f"\n{DIM}Bye!{RESET}")
