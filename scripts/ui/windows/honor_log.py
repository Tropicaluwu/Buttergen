"""BUTTERGEN: a cat's honor history, the last changes and why (a player suggestion). Opened by the
"(history)" link after the honor label on the profile."""

from html import escape

import pygame
import pygame_gui

from scripts.honor import core
from scripts.ui.scale import ui_scale
from scripts.ui.windows.window_base_class import GameWindow

WIDTH, HEIGHT = 520, 420


class HonorLogWindow(GameWindow):
    def __init__(self, cat):
        super().__init__(ui_scale(pygame.Rect(((800 - WIDTH) // 2, (700 - HEIGHT) // 2), (WIDTH, HEIGHT))))
        self.set_blocking(True)
        t = core.texts()["log"]
        name = escape(str(cat.name))
        self.title = pygame_gui.elements.UITextBox(
            t["title"].replace("%{name}", name),
            ui_scale(pygame.Rect((20, 15), (WIDTH - 40, 40))),
            object_id="#text_box_30_horizcenter",
            container=self,
        )
        lines = core.honor_log_lines(cat)
        body = "<br>".join(escape(line) for line in lines) if lines else t["empty"].replace("%{name}", name)
        self.note = pygame_gui.elements.UITextBox(
            t["note"],
            ui_scale(pygame.Rect((20, 55), (WIDTH - 40, 30))),
            object_id="#text_box_22_horizcenter",
            container=self,
        )
        self.lines = pygame_gui.elements.UITextBox(
            body,
            ui_scale(pygame.Rect((20, 90), (WIDTH - 40, HEIGHT - 130))),
            object_id="#text_box_26_horizleft",
            container=self,
        )
