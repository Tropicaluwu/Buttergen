"""BUTTERGEN: edit the other Clans' name, symbol, temperament and relations, and add or remove Clans
(player suggestions), from Clan Allegiances. Changes only apply on Done."""

import traceback
from random import choice

import pygame
import pygame_gui

from scripts.cat.sprites.load_sprites import sprites
from scripts.game_structure import game
from scripts.other_clan_changes import MAX_CLANS, MIN_CLANS, add_other_clan, remove_other_clan
from scripts.ui.elements.image_button import UIImageButton
from scripts.ui.scale import ui_scale
from scripts.ui.windows.cat_editor import EditorWindowBase

SYMBOL_COLUMNS = 8
SYMBOL_ROWS = 3
NAME_LIMIT = 15


def relations_word(value: int) -> str:
    """the game's own split: 30 and under is hostile, 71 and up is allied"""
    return "hostile" if value <= 30 else "allied" if value >= 71 else "neutral"


def _replace_name(value, old, new):
    """old Clan name -> new one in saved records (lists and dicts of plain values only)"""
    if isinstance(value, str):
        return new if value == old else value
    if isinstance(value, list):
        return [_replace_name(v, old, new) for v in value]
    if isinstance(value, dict):
        return {k: _replace_name(v, old, new) for k, v in value.items()}
    return value


def rename_clan(clan, prefix: str):
    """renames from now on: old events and histories keep the old name, like a real Clan's would,
    but records the game looks Clans up in by name (judgments, secrets, choices...) follow"""
    old = str(clan.name)
    clan.name = prefix
    new = str(clan.name)
    if old == new:
        return
    for attr, value in list(vars(game.clan).items()):
        if attr == "all_other_clans" or not isinstance(value, (list, dict)):
            continue
        try:
            setattr(game.clan, attr, _replace_name(value, old, new))
        except AttributeError:
            pass


class OtherClanEditorWindow(EditorWindowBase):
    def __init__(self, on_close=None):
        super().__init__(pygame.Rect((50, 20), (700, 660)))
        self.on_close = on_close
        # group ID (or "new1", "new2"... for added ones) -> the Clan, None for added ones
        self.objects = {c.group_ID: c for c in game.clan.all_other_clans}
        self.keys = list(self.objects)
        self.removed = []
        self.added = 0
        self.confirm = False
        # the remove window's options (see _ask_remove)
        self.opt_forget = False
        self.opt_backstories = False
        self.index = 0
        # key -> the picks so far, applied on Done
        self.drafts = {
            c.group_ID: {"prefix": c.prefix, "symbol": c.chosen_symbol, "temper": list(c.temperament),
                         "rep": int(c.reputation)}
            for c in self.objects.values()
        }
        self.symbol_page = None
        self.name_entry = None
        self.slider = None
        self.rep_text = None
        self.redraw_content()

    @property
    def key(self):
        return self.keys[self.index]

    @property
    def clan(self):
        return self.objects.get(self.key)

    @property
    def draft(self):
        return self.drafts[self.key]

    def _name_problem(self) -> str:
        for gid in self.keys:
            prefix = self.drafts[gid]["prefix"].strip()
            if not prefix:
                return "Every Clan needs a name."
            others = [str(game.clan.prefix).lower()] + [
                self.drafts[g]["prefix"].strip().lower() for g in self.keys if g != gid]
            if prefix.lower() in others:
                return f"{prefix}Clan is taken."
        return ""

    def _symbols(self):
        return list(sprites.clan_symbols)

    def redraw_content(self):
        self._clear()
        self.name_entry = self.slider = self.rep_text = None
        clan, draft = self.clan, self.draft
        self._text("Edit other Clans", (0, 10, 700, 34), "#text_box_34_horizcenter")
        self._button("<", (20, 50, 40, 32), self._prev_clan, disabled=len(self.keys) < 2 or self.confirm)
        new = " (new)" if clan is None else ""
        self._text(f"{draft['prefix'].strip() or '...'}Clan{new}", (70, 50, 560, 32), "#text_box_30_horizcenter")
        self._button(">", (640, 50, 40, 32), self._next_clan, disabled=len(self.keys) < 2 or self.confirm)

        # name
        self._text("Name", (20, 100, 110, 32))
        self.name_entry = pygame_gui.elements.UITextEntryLine(
            ui_scale(pygame.Rect((140, 100), (240, 32))), container=self, initial_text=draft["prefix"])
        self.name_entry.set_forbidden_characters("forbidden_file_path")
        self.name_entry.set_text_length_limit(NAME_LIMIT)
        self.elements.append(self.name_entry)
        self._text("Clan", (385, 100, 80, 32))

        # symbol, the same grid of pages as Clan creation
        self._text("Symbol", (20, 150, 110, 32))
        symbols = self._symbols()
        per_page = SYMBOL_COLUMNS * SYMBOL_ROWS
        pages = max(1, (len(symbols) + per_page - 1) // per_page)
        if self.symbol_page is None:
            self.symbol_page = symbols.index(draft["symbol"]) // per_page if draft["symbol"] in symbols else 0
        self.symbol_page = max(0, min(self.symbol_page, pages - 1))
        if draft["symbol"] in sprites.sprites:
            current = pygame_gui.elements.UIImage(
                ui_scale(pygame.Rect((140, 140), (54, 54))), sprites.sprites[draft["symbol"]], container=self)
            self.elements.append(current)
        chunk = symbols[self.symbol_page * per_page:(self.symbol_page + 1) * per_page]
        for i, symbol in enumerate(chunk):
            x, y = 60 + (i % SYMBOL_COLUMNS) * 74, 210 + (i // SYMBOL_COLUMNS) * 66
            image = pygame_gui.elements.UIImage(
                ui_scale(pygame.Rect((x, y), (50, 50))), sprites.sprites[symbol], container=self)
            self.elements.append(image)
            pick = UIImageButton(ui_scale(pygame.Rect((x - 6, y - 6), (62, 62))), "",
                                 object_id="#symbol_select_button", container=self)
            if symbol == draft["symbol"]:
                pick.disable()
            self.elements.append(pick)
            self.actions[pick] = lambda s=symbol: self._pick_symbol(s)
        self._button("Prev", (20, 412, 100, 32), self._prev_symbols, disabled=self.symbol_page == 0)
        self._text(f"Page {self.symbol_page + 1} / {pages}", (290, 414, 120, 30), "#text_box_26_horizcenter")
        self._button("Next", (580, 412, 100, 32), self._next_symbols, disabled=self.symbol_page >= pages - 1)

        # temperament: one word from each of the game's two lists
        self._text("Temperament", (20, 462, 140, 32))
        if game.clan.clancount == "multiclan":
            # the game works it out from the Clan's cats every time, so it can't be picked here
            words = ", ".join(clan.temperament) + " (from its cats)" if clan else "set by its cats once it forms"
            self._text(words, (170, 462, 510, 32))
        for slot, x in ((0, 170), (1, 430)) if game.clan.clancount != "multiclan" else ():
            self._button("<", (x, 462, 36, 32), lambda s=slot: self._turn_temper(s, -1))
            self._text(draft["temper"][slot], (x + 40, 462, 160, 32), "#text_box_30_horizcenter")
            self._button(">", (x + 204, 462, 36, 32), lambda s=slot: self._turn_temper(s, 1))

        if self.confirm:
            # the two options take the relations row's place while asking
            self._text(f"Remove {draft['prefix'].strip()}Clan? Its living cats become loners, and it can't "
                       "be undone after Done.", (20, 500, 660, 30), "#text_box_26_horizleft_pad_10_14")
            self._checkbox(self.opt_forget, (20, 536), "Forget they were Clan cats", self._toggle_forget,
                           "When they die, they go to the Unknown Residence as loners, unless they join a "
                           "Clan first.")
            self._checkbox(self.opt_backstories, (20, 572), "Change their backstories", self._toggle_backstories,
                           "Founders and Clan-born cats get a backstory about their Clan breaking apart.")
            self._button("Yes, remove", (360, 610, 150, 34), self._remove_clan)
            self._button("Keep it", (530, 610, 150, 34), self._cancel_remove)
            return

        # relations
        self._text("Relations", (20, 512, 140, 32))
        self.slider = pygame_gui.elements.UIHorizontalSlider(
            ui_scale(pygame.Rect((170, 514), (340, 28))), draft["rep"], (1, 100), container=self)
        self.elements.append(self.slider)
        self.rep_text = self._text(self._rep_label(), (520, 512, 170, 32))
        problem = self._name_problem()
        self._text(problem or "Changes apply on Done. Old events keep a renamed Clan's old name.",
                   (20, 560, 660, 30), "#text_box_26_horizleft_pad_10_14")
        self._button("Add a Clan", (20, 610, 150, 34), self._add_clan, disabled=len(self.keys) >= MAX_CLANS,
                     tooltip=f"At most {MAX_CLANS} other Clans.")
        self._button("Remove this Clan", (180, 610, 170, 34), self._ask_remove,
                     disabled=len(self.keys) <= MIN_CLANS, tooltip=f"At least {MIN_CLANS} other Clan.")
        self._button("Cancel", (360, 610, 150, 34), self.kill)
        self._button("Done", (530, 610, 150, 34), self._done, disabled=bool(problem))

    def _checkbox(self, checked, pos, label, action, tooltip):
        # the plain @checked_checkbox style has no images in this ClanGen's theme
        box = UIImageButton(
            ui_scale(pygame.Rect(pos, (30, 30))),
            "",
            container=self,
            object_id="@checked_checkbox_smalltooltip" if checked else "@unchecked_checkbox_smalltooltip",
            tool_tip_text=tooltip,
        )
        self.elements.append(box)
        self.actions[box] = action
        self._text(label, (pos[0] + 36, pos[1], 300, 30))

    def _toggle_forget(self):
        self.opt_forget = not self.opt_forget

    def _toggle_backstories(self):
        self.opt_backstories = not self.opt_backstories

    def _rep_label(self):
        value = self.draft["rep"]
        return f"{value} ({relations_word(value)})"

    def _prev_clan(self):
        self.index = (self.index - 1) % len(self.keys)
        self.symbol_page = None

    def _next_clan(self):
        self.index = (self.index + 1) % len(self.keys)
        self.symbol_page = None

    def _add_clan(self):
        """a draft with a random name, symbol and temperament, like the game picks at the start"""
        from scripts.clan import OtherClan
        from scripts.clan_package.clan_names import get_possible_clan_names

        if len(self.keys) >= MAX_CLANS:
            return
        taken = {str(game.clan.prefix).lower()} | {self.drafts[k]["prefix"].strip().lower() for k in self.keys}
        names = [n for n in get_possible_clan_names() if n.lower() not in taken] or ["New"]
        symbols = [s for s in self._symbols() if s not in {self.drafts[k]["symbol"] for k in self.keys}]
        used = {w for k in self.keys for w in self.drafts[k]["temper"]}
        first = [w for w in OtherClan.first_temper_list if w not in used] or OtherClan.first_temper_list
        second = [w for w in OtherClan.second_temper_list if w not in used] or OtherClan.second_temper_list
        self.added += 1
        key = f"new{self.added}"
        self.drafts[key] = {"prefix": choice(names), "symbol": choice(symbols or self._symbols()),
                            "temper": [choice(first), choice(second)], "rep": 50}
        self.keys.append(key)
        self.index = len(self.keys) - 1
        self.symbol_page = None

    def _ask_remove(self):
        if len(self.keys) > MIN_CLANS:
            self.confirm = True
            # both options start off every time
            self.opt_forget = self.opt_backstories = False

    def _cancel_remove(self):
        self.confirm = False

    def _remove_clan(self):
        self.confirm = False
        if len(self.keys) <= MIN_CLANS:
            return
        key = self.keys.pop(self.index)
        if self.objects.get(key):
            self.removed.append((self.objects[key], self.opt_forget, self.opt_backstories))
        self.index = min(self.index, len(self.keys) - 1)
        self.symbol_page = None

    def _pick_symbol(self, symbol):
        self.draft["symbol"] = symbol

    def _prev_symbols(self):
        self.symbol_page -= 1

    def _next_symbols(self):
        self.symbol_page += 1

    def _turn_temper(self, slot, step):
        from scripts.clan import OtherClan

        words = OtherClan.first_temper_list if slot == 0 else OtherClan.second_temper_list
        current = self.draft["temper"][slot]
        i = words.index(current) if current in words else -1
        self.draft["temper"][slot] = words[(i + step) % len(words)]

    def _done(self):
        if self._name_problem():
            return
        for clan, forget, new_backstories in self.removed:
            remove_other_clan(clan, forget=forget, new_backstories=new_backstories)
        for key in self.keys:
            clan = self.objects.get(key)
            draft = self.drafts[key]
            if clan is None:
                add_other_clan(draft["prefix"].strip(), draft["symbol"], tuple(draft["temper"]), int(draft["rep"]))
                continue
            if draft["prefix"].strip() != clan.prefix:
                rename_clan(clan, draft["prefix"].strip())
            clan.chosen_symbol = draft["symbol"]
            clan.temperament = tuple(draft["temper"])
            clan.reputation = int(draft["rep"])
        if getattr(game.clan, "clancount", "singleclan") == "multiclan":
            # the Clan name dropdown at the top keeps the names it was made with
            from scripts.screens.screens_core.screens_core import rebuild_top_menu_buttons

            rebuild_top_menu_buttons()
        self.kill()

    def process_event(self, event):
        if event.type == pygame_gui.UI_TEXT_ENTRY_CHANGED and event.ui_element is self.name_entry:
            self.draft["prefix"] = self.name_entry.get_text()
            return True
        if event.type == pygame_gui.UI_TEXT_ENTRY_FINISHED and event.ui_element is self.name_entry:
            # show the new name, and whether it's taken
            self.redraw_content()
            return True
        if event.type == pygame_gui.UI_HORIZONTAL_SLIDER_MOVED and event.ui_element is self.slider:
            self.draft["rep"] = int(self.slider.get_current_value())
            if self.rep_text:
                label = self._rep_label()
                self.rep_text.set_text(f"<font color='#EFE5CE'>{label}</font>" if self.dark else label)
            return True
        return super().process_event(event)

    def kill(self):
        super().kill()
        if self.on_close:
            try:
                self.on_close()
            except Exception as error:  # pylint: disable=broad-except
                print("Other Clan editor: on_close failed:", error)
                traceback.print_exc()
