import math
import os
import random

import pygame

from data import GAME_STATE, START

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Everything is drawn on a small canvas and scaled up with nearest-neighbour,
# so the UI, the text and the room pictures share one chunky pixel grid.
LW, LH = 480, 360
SCALE = 2
IMG_H = 180
MARGIN = 14

BONE = (205, 196, 176)
DIM = (110, 100, 92)
BLOOD = (170, 22, 22)
BLOOD_HI = (235, 60, 50)
GREEN = (120, 170, 130)
BG = (7, 5, 6)

FONT_CANDIDATES = [
    "/System/Library/Fonts/Monaco.ttf",
    "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/cour.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]


def load_font(size):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return pygame.font.Font(path, size)
    return pygame.font.Font(None, size + 4)


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("QUEST")
        self.window = pygame.display.set_mode((LW * SCALE, LH * SCALE))
        self.canvas = pygame.Surface((LW, LH), 0, 24)  # no alpha channel: real displays would otherwise
        # let the translucent overlays punch holes in the picture
        self.clock = pygame.time.Clock()
        self.font = load_font(11)
        self.text_cache = {}
        self.images = {}
        self.t = 0.0
        self.build_overlays()
        self.restart()

    # ------------------------------------------------------------- setup

    def build_overlays(self):
        rnd = random.Random(7)
        self.noise = []
        for _ in range(4):
            n = pygame.Surface((LW, LH))
            for _ in range(2600):
                v = rnd.randint(10, 34)
                n.fill((v, v, v), (rnd.randrange(LW), rnd.randrange(LH), 1, 1))
            self.noise.append(n)

        # vignette at canvas resolution
        self.vignette = pygame.Surface((LW, LH), pygame.SRCALPHA)
        for y in range(LH):
            for x in range(0, LW, 2):
                dx, dy = (x / LW - 0.5) * 2, (y / LH - 0.5) * 2
                a = min(255, int(max(0.0, (dx * dx * 0.8 + dy * dy) - 0.35) * 190))
                self.vignette.fill((0, 0, 0, a), (x, y, 2, 1))

        # scanlines at window resolution
        self.scan = pygame.Surface(self.window.get_size(), pygame.SRCALPHA)
        for y in range(0, self.scan.get_height(), 2):
            self.scan.fill((0, 0, 0, 55), (0, y, self.scan.get_width(), 1))

        self.red_flash = pygame.Surface((LW, LH))
        self.red_flash.fill((120, 0, 0))

    def restart(self):
        self.path = []
        self.go(START)

    def go(self, room):
        self.room = room
        self.path.append(room)
        self.age = 0.0              # seconds since entering the room
        self.selected = 0
        self.shown = 0.0            # typewritten characters
        self.state = GAME_STATE[room]
        self.ending = self.state["status"] != "active"
        self.glitch = 0.9 if self.ending else 0.35
        self.shake = 0.0

    # ------------------------------------------------------------- helpers

    def text(self, s, color, scale=1):
        key = (s, color, scale)
        if key not in self.text_cache:
            surf = self.font.render(s, False, color)
            if scale > 1:
                surf = pygame.transform.scale(surf, (surf.get_width() * scale, surf.get_height() * scale))
            self.text_cache[key] = surf
        return self.text_cache[key]

    def draw_text(self, s, pos, color, scale=1, shadow=True, center=False):
        surf = self.text(s, color, scale)
        x, y = pos
        if center:
            x -= surf.get_width() // 2
        if shadow:
            self.canvas.blit(self.text(s, (0, 0, 0), scale), (x + scale, y + scale))
        self.canvas.blit(surf, (x, y))
        return surf.get_width()

    def wrap(self, s, width):
        lines, line = [], ""
        for word in s.split():
            test = (line + " " + word).strip()
            if self.font.size(test)[0] > width and line:
                lines.append(line)
                line = word
            else:
                line = test
        if line:
            lines.append(line)
        return lines

    def room_image(self, path):
        if path not in self.images:
            full = os.path.join(BASE_DIR, path) if path else ""
            image = None
            if full and os.path.exists(full):
                raw = pygame.image.load(full).convert()
                image = pygame.transform.scale(raw, (LW, IMG_H))
            self.images[path] = image
        return self.images[path]

    def options(self):
        if self.ending:
            return [("Restart", ("restart", None)), ("Exit", ("exit", None))]
        return [(c["text"], ("go", c["next"])) for c in self.state["choices"]]

    def option_rects(self):
        opts = self.options()
        row = 17
        y = LH - MARGIN - len(opts) * row + 2
        return [pygame.Rect(MARGIN - 4, y + i * row, LW - 2 * MARGIN + 8, row - 1) for i in range(len(opts))]

    def choices_ready(self):
        return self.shown >= len(self.state["prompt"])

    def activate(self, index):
        opts = self.options()
        if not 0 <= index < len(opts):
            return
        kind, arg = opts[index][1]
        if kind == "go":
            self.go(arg)
        elif kind == "restart":
            self.restart()
        elif kind == "exit":
            self.running = False

    # ------------------------------------------------------------- events

    def handle(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.running = False
            elif not self.choices_ready():
                self.shown = len(self.state["prompt"])   # skip typewriter
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.selected = (self.selected - 1) % len(self.options())
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.selected = (self.selected + 1) % len(self.options())
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.activate(self.selected)
            elif pygame.K_1 <= event.key <= pygame.K_9:
                self.activate(event.key - pygame.K_1)
        elif event.type == pygame.MOUSEMOTION and self.choices_ready():
            pos = (event.pos[0] // SCALE, event.pos[1] // SCALE)
            for i, rect in enumerate(self.option_rects()):
                if rect.collidepoint(pos):
                    self.selected = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if not self.choices_ready():
                self.shown = len(self.state["prompt"])
                return
            pos = (event.pos[0] // SCALE, event.pos[1] // SCALE)
            for i, rect in enumerate(self.option_rects()):
                if rect.collidepoint(pos):
                    self.activate(i)
                    break

    # ------------------------------------------------------------- drawing

    def draw_picture(self):
        surf = pygame.Surface((LW, IMG_H))
        image = self.room_image(self.state.get("image"))
        if image is None:
            surf.fill((12, 8, 8))
            msg = f"[ no image: {self.state.get('image')} ]"
            self.canvas.blit(self.text(msg, DIM), (LW // 2 - self.font.size(msg)[0] // 2, IMG_H // 2))
            surf = self.canvas.subsurface((0, 0, LW, IMG_H)).copy()
        else:
            surf.blit(image, (0, 0))

        # slow breathing + occasional hard flicker
        v = 238 + int(12 * math.sin(self.t * 2.1))
        if random.random() < 0.015 or (self.ending and random.random() < 0.05):
            v = random.randint(120, 190)
        surf.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)

        # glitch: shifted horizontal slices with colour split
        if self.glitch > 0:
            for _ in range(int(2 + self.glitch * 8)):
                y = random.randrange(IMG_H - 6)
                h = random.randint(2, 14)
                dx = random.randint(-22, 22)
                strip = surf.subsurface((0, y, LW, min(h, IMG_H - y))).copy()
                surf.blit(strip, (dx, y))
                if random.random() < 0.4:
                    tint = random.choice(((80, 0, 0), (0, 40, 60)))
                    surf.fill(tint, (0, y, LW, min(h, IMG_H - y)), special_flags=pygame.BLEND_RGB_ADD)
        self.canvas.blit(surf, (0, 0))

        # frame line below the picture
        pygame.draw.rect(self.canvas, (40, 8, 8), (0, IMG_H, LW, 2))
        pygame.draw.rect(self.canvas, (14, 2, 2), (0, IMG_H + 2, LW, 1))

    def draw_ending_banner(self):
        victory = self.state["status"] == "victory"
        word = "YOU ESCAPED" if victory else "YOU DIED"
        color = GREEN if victory else BLOOD_HI
        veil = pygame.Surface((LW, IMG_H), pygame.SRCALPHA)
        veil.fill((0, 0, 0, 105))
        self.canvas.blit(veil, (0, 0))
        jx = random.randint(-1, 1) if self.glitch > 0 or (not victory and random.random() < 0.1) else 0
        cx, y = LW // 2 + jx, IMG_H // 2 - 24
        if not victory:  # chromatic split
            self.draw_text(word, (cx - 2, y), (0, 90, 120), 4, shadow=False, center=True)
        self.draw_text(word, (cx, y), color, 4, center=True)

    def draw_ui(self):
        c = self.canvas
        y = IMG_H + 10
        title = self.state["title"].upper()
        color = BLOOD_HI if self.state["status"] == "game_over" else GREEN if self.state["status"] == "victory" else BLOOD
        w = self.draw_text(title, (MARGIN, y), color, 2)
        step = f"ROOM {len(self.path):02d}"
        self.draw_text(step, (LW - MARGIN - self.font.size(step)[0], y + 4), DIM)
        pygame.draw.rect(c, (45, 10, 10), (MARGIN, y + 24, w if w > 60 else 60, 1))

        # typewritten prompt
        prompt = self.state["prompt"]
        count = int(self.shown)
        ty = y + 32
        drawn = 0
        for line in self.wrap(prompt, LW - 2 * MARGIN):
            part = line[:max(0, count - drawn)]
            drawn += len(line) + 1
            if part:
                self.draw_text(part, (MARGIN, ty), BONE)
            ty += 14
        if not self.choices_ready() and int(self.t * 8) % 2 == 0:
            pass  # (cursor is implied by the typing itself)

        # choices
        if not self.choices_ready():
            return
        for i, (rect, (label, _)) in enumerate(zip(self.option_rects(), self.options())):
            sel = i == self.selected
            if sel:
                pygame.draw.rect(c, (38, 6, 6), rect)
                pygame.draw.rect(c, (120, 14, 14), (rect.x, rect.y, 2, rect.h))
            col = BLOOD_HI if sel else BONE
            marker = ">" if sel and int(self.t * 3) % 3 else " "
            tx, ty2 = rect.x + 8, rect.y + 3
            self.draw_text(marker, (tx, ty2), BLOOD_HI, shadow=False)
            self.draw_text(f"{i + 1}.", (tx + 12, ty2), DIM if not sel else BLOOD)
            self.draw_text(label, (tx + 36, ty2), col)

    def render(self, dt):
        self.t += dt
        self.age += dt
        self.glitch = max(0.0, self.glitch - dt)
        if self.shown < len(self.state["prompt"]) and self.age > 0.35:
            self.shown += dt * 55

        self.canvas.fill(BG)
        self.draw_picture()
        if self.ending and self.age > 0.3:
            self.draw_ending_banner()
        self.draw_ui()

        # grain, vignette
        self.canvas.blit(self.noise[int(self.t * 14) % len(self.noise)], (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        self.canvas.blit(self.vignette, (0, 0), (0, 0, LW, IMG_H + 40))

        # blood-red flash on a death, fade-in from black on every room
        if self.ending and self.state["status"] == "game_over" and self.age < 0.5:
            self.red_flash.set_alpha(int(255 * (1 - self.age / 0.5)))
            self.canvas.blit(self.red_flash, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        if self.age < 0.6:
            veil = pygame.Surface((LW, LH))
            veil.set_alpha(int(255 * (1 - self.age / 0.6)))
            self.canvas.blit(veil, (0, 0))

        # scale up, tiny camera shake while glitching, scanlines
        self.window.blit(pygame.transform.scale(self.canvas, self.window.get_size()), (0, 0))
        if self.glitch > 0.2:
            ox = random.randint(-3, 3)
            self.window.blit(self.window, (ox, 0))
        self.window.blit(self.scan, (0, 0))
        pygame.display.flip()

    def run(self):
        self.running = True
        while self.running:
            dt = min(self.clock.tick(60) / 1000.0, 0.05)
            for event in pygame.event.get():
                self.handle(event)
            self.render(dt)
        pygame.quit()


if __name__ == "__main__":
    Game().run()
