START = "dark_room"

GAME_STATE = {
    "dark_room": {
        "title": "Dark Room",
        "prompt": "You wake up in a dark room. Something moves in the corner.",
        "status": "active",
        "choices": [
            {"text": "Look under bed", "next": "under_bed"},
            {"text": "Lock window", "next": "window"},
            {"text": "Turn on light", "next": "light"},
            {"text": "Enter hallway", "next": "hallway"},
        ],
    },
    "under_bed": {
        "title": "Under the Bed",
        "prompt": "A hand grabs your arm and pulls you under.",
        "status": "game_over",
        "choices": [],
    },
    "window": {
        "title": "Window",
        "prompt": "The window is locked. The room feels safer, but it is still dark.",
        "status": "active",
        "choices": [
            {"text": "Go back", "next": "dark_room"},
            {"text": "Turn on light", "next": "light"},
        ],
    },
    "light": {
        "title": "Light On",
        "prompt": "The light shows an empty room and a door to the hallway.",
        "status": "active",
        "choices": [
            {"text": "Enter hallway", "next": "hallway"},
            {"text": "Turn off light", "next": "dark_room"},
        ],
    },
    "hallway": {
        "title": "Hallway",
        "prompt": "A long hallway. You see the front door and a basement door.",
        "status": "active",
        "choices": [
            {"text": "Open front door", "next": "victory"},
            {"text": "Open basement door", "next": "basement"},
            {"text": "Go back", "next": "dark_room"},
        ],
    },
    "basement": {
        "title": "Basement",
        "prompt": "The stairs break and you fall into the dark.",
        "status": "game_over",
        "choices": [],
    },
    "victory": {
        "title": "Outside",
        "prompt": "You run outside into the sunlight. You escaped!",
        "status": "victory",
        "choices": [],
    },
}
