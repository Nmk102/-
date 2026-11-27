START = 'dark_room'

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
        "prompt": "You see a rusty key and a pair of glowing eyes staring at you.",
        "status": "active",
        "choices": [
            {"text": "Take the key", "next": "key_taken"},
            {"text": "Crawl away", "next": "dark_room"},
        ],
    },
    "key_taken": {
        "title": "The Key",
        "prompt": "The eyes vanish. Something growls right behind you.",
        "status": "active",
        "choices": [
            {"text": "Turn around", "next": "monster_room"},
            {"text": "Run to the basement door", "next": "basement_door"},
        ],
    },
    "monster_room": {
        "title": "Monster",
        "prompt": "A huge shadow swallows you. Everything goes black.",
        "status": "game_over",
        "choices": [],
    },
    "window": {
        "title": "Window",
        "prompt": "The window is locked from the outside. Something scratches the glass.",
        "status": "active",
        "choices": [
            {"text": "Break the glass", "next": "outside_fall"},
            {"text": "Close the curtains", "next": "dark_room"},
        ],
    },
    "outside_fall": {
        "title": "Long Fall",
        "prompt": "The room is on the thirteenth floor. You realize it too late.",
        "status": "game_over",
        "choices": [],
    },
    "light": {
        "title": "Light Room",
        "prompt": "The lamp flickers on. A tall shadow stands in the corner, and a note lies on the table.",
        "status": "active",
        "choices": [
            {"text": "Read the note", "next": "note"},
            {"text": "Attack the shadow", "next": "shadow_fight"},
            {"text": "Enter hallway", "next": "hallway"},
        ],
    },
    "note": {
        "title": "The Note",
        "prompt": "The note says: The way out is in the basement. Do not trust the mirror.",
        "status": "active",
        "choices": [
            {"text": "Enter hallway", "next": "hallway"},
            {"text": "Put the note down", "next": "light"},
        ],
    },
    "shadow_fight": {
        "title": "Shadow Fight",
        "prompt": "Your fist goes right through it. The shadow wraps around you.",
        "status": "game_over",
        "choices": [],
    },
    "hallway": {
        "title": "Hallway",
        "prompt": "A long hallway. Doors on both sides, stairs going down, and a ladder hanging from the ceiling.",
        "status": "active",
        "choices": [
            {"text": "Go to the kitchen", "next": "kitchen"},
            {"text": "Open the mirror room", "next": "mirror_room"},
            {"text": "Go down the stairs", "next": "stairs"},
            {"text": "Pull the attic ladder", "next": "attic"},
            {"text": "Back to the dark room", "next": "dark_room"},
        ],
    },
    "kitchen": {
        "title": "Kitchen",
        "prompt": "Dirty dishes everywhere. The fridge hums loudly.",
        "status": "active",
        "choices": [
            {"text": "Open the fridge", "next": "fridge"},
            {"text": "Take a knife", "next": "knife"},
            {"text": "Back to the hallway", "next": "hallway"},
        ],
    },
    "fridge": {
        "title": "Fridge",
        "prompt": "A cold hand grabs your wrist and pulls you inside.",
        "status": "game_over",
        "choices": [],
    },
    "knife": {
        "title": "Knife",
        "prompt": "You take a sharp knife. It does not make the house any less scary.",
        "status": "active",
        "choices": [
            {"text": "Back to the kitchen", "next": "kitchen"},
            {"text": "Back to the hallway", "next": "hallway"},
        ],
    },
    "mirror_room": {
        "title": "Mirror Room",
        "prompt": "A huge mirror. Your reflection smiles, but you are not smiling.",
        "status": "active",
        "choices": [
            {"text": "Touch the mirror", "next": "mirror_trap"},
            {"text": "Break the mirror", "next": "secret_passage"},
            {"text": "Leave", "next": "hallway"},
        ],
    },
    "mirror_trap": {
        "title": "Trapped",
        "prompt": "The glass turns to water and pulls you in. Your reflection walks out instead of you.",
        "status": "game_over",
        "choices": [],
    },
    "secret_passage": {
        "title": "Secret Passage",
        "prompt": "Behind the broken glass there is a narrow tunnel going down.",
        "status": "active",
        "choices": [
            {"text": "Crawl into the tunnel", "next": "tunnel"},
            {"text": "Go back", "next": "mirror_room"},
        ],
    },
    "tunnel": {
        "title": "Tunnel",
        "prompt": "It is damp and cold. Far ahead you see a faint light.",
        "status": "active",
        "choices": [
            {"text": "Follow the light", "next": "basement"},
            {"text": "Go back", "next": "secret_passage"},
        ],
    },
    "stairs": {
        "title": "Stairs",
        "prompt": "The stairs creak. At the bottom there is a heavy door with a keyhole.",
        "status": "active",
        "choices": [
            {"text": "Break the door", "next": "noise_death"},
            {"text": "Go back up", "next": "hallway"},
        ],
    },
    "noise_death": {
        "title": "Too Loud",
        "prompt": "The noise wakes up whatever lives in this house. It arrives very fast.",
        "status": "game_over",
        "choices": [],
    },
    "basement_door": {
        "title": "Basement Door",
        "prompt": "The rusty key turns with a click. The door opens to darkness.",
        "status": "active",
        "choices": [
            {"text": "Go down", "next": "basement"},
            {"text": "Go back to the hallway", "next": "hallway"},
        ],
    },
    "basement": {
        "title": "Basement",
        "prompt": "A cold cellar. There is an old furnace, a deep well, and an iron door with light under it.",
        "status": "active",
        "choices": [
            {"text": "Check the furnace", "next": "furnace"},
            {"text": "Look into the well", "next": "well"},
            {"text": "Approach the iron door", "next": "exit_door"},
        ],
    },
    "well": {
        "title": "Well",
        "prompt": "You lean over the edge. Something below whispers your name, and you fall.",
        "status": "game_over",
        "choices": [],
    },
    "furnace": {
        "title": "Furnace",
        "prompt": "Inside the cold furnace you find a rusty lever.",
        "status": "active",
        "choices": [
            {"text": "Pull the lever", "next": "lever"},
            {"text": "Step back", "next": "basement"},
        ],
    },
    "lever": {
        "title": "Lever",
        "prompt": "Somewhere a heavy mechanism rumbles. The iron door slowly opens.",
        "status": "active",
        "choices": [
            {"text": "Run out", "next": "escape"},
            {"text": "Wait and listen", "next": "monster_room"},
        ],
    },
    "exit_door": {
        "title": "Iron Door",
        "prompt": "The door is locked tight. There must be a way to open it from somewhere.",
        "status": "active",
        "choices": [
            {"text": "Kick the door", "next": "noise_death"},
            {"text": "Go back", "next": "basement"},
        ],
    },
    "escape": {
        "title": "Freedom",
        "prompt": "You run out into the morning light. The house disappears behind you. You survived.",
        "status": "victory",
        "choices": [],
    },
    "attic": {
        "title": "Attic",
        "prompt": "Dusty boxes, an old radio and a small window onto the roof.",
        "status": "active",
        "choices": [
            {"text": "Turn on the radio", "next": "radio"},
            {"text": "Climb out onto the roof", "next": "roof_fall"},
            {"text": "Go back down", "next": "hallway"},
        ],
    },
    "radio": {
        "title": "Radio",
        "prompt": "Through the static you hear a voice: Where are you? We are coming.",
        "status": "active",
        "choices": [
            {"text": "Shout your address into the radio", "next": "rescue"},
            {"text": "Turn it off", "next": "attic"},
        ],
    },
    "rescue": {
        "title": "Rescue",
        "prompt": "An hour later police cars surround the house. You are saved.",
        "status": "victory",
        "choices": [],
    },
    "roof_fall": {
        "title": "Roof",
        "prompt": "The tiles are wet. Your foot slips.",
        "status": "game_over",
        "choices": [],
    },
}
