"""BUTTERGEN: Play as your cat, step 1. Buttons for other ranks are grayed out, and their tooltip says
who can use them. A dead cat or one living outside the Clan has no rank, so everything stays locked."""

import i18n

from scripts.cat.enums import CatRank
from scripts.game_structure import game

SETTING = "play as your cat"

# who may use what, by your cat's rank (actions not listed here depend on the cat, see allowed())
RANKS = {
    "roles": (CatRank.LEADER,),
    "mentor": (CatRank.LEADER,),
    "exile": (CatRank.LEADER,),
    "warrior_den": (CatRank.LEADER, CatRank.DEPUTY),
    "feed": (CatRank.LEADER, CatRank.DEPUTY),
    "war_plans": (CatRank.LEADER, CatRank.DEPUTY),
    "healer_den": (CatRank.MEDICINE_CAT, CatRank.MEDICINE_APPRENTICE),
    "mediation": (CatRank.MEDIATOR, CatRank.MEDIATOR_APPRENTICE),
    "nursery": (CatRank.QUEEN,),
}
# locked for every rank
NEVER = ("kill", "god")


def on() -> bool:
    from scripts.clan_package.settings.clan_settings import get_clan_setting

    return bool(game.clan) and bool(get_clan_setting(SETTING, default=False))


def _you():
    return game.clan.your_cat if game.clan else None


def _in_clan(cat) -> bool:
    return bool(cat) and not cat.dead and cat.status.alive_in_player_clan


def _leader_away() -> bool:
    return not _in_clan(game.clan.leader)


def _parent_of(you, cat) -> bool:
    return bool(cat) and (you.ID in (cat.parent1, cat.parent2) or you.ID in cat.adoptive_parents)


def allowed(action: str, cat=None) -> bool:
    """can your cat do this (on this cat, for the profile buttons)"""
    if not on():
        return True
    you = _you()
    if not _in_clan(you) or action in NEVER:
        return False
    rank = you.status.rank
    if action in RANKS:
        return rank in RANKS[action]
    if action == "adoptive_parents":
        return rank == CatRank.LEADER or _parent_of(you, cat)
    if action == "name":
        return rank == CatRank.LEADER or cat is you
    if action in ("mate", "kits"):
        return cat is you
    if action == "leader_den":
        return rank == CatRank.LEADER or (rank == CatRank.DEPUTY and _leader_away())
    if action == "mediate":
        # mediator apprentices can open the clearing and watch
        return rank == CatRank.MEDIATOR
    return True


def reason(action: str) -> str:
    return i18n.t(f"screens.play_as_cat.{'mediation' if action == 'mediate' else action}")


class _LockedMixin:
    """a disabled button that still shows its tooltip (like UIReasonButton)"""

    def can_hover(self) -> bool:
        if self.is_enabled:
            return super().can_hover()
        return self.tool_tip_text is not None and not self.held

    def on_hovered(self):
        if self.is_enabled:
            super().on_hovered()
        else:
            from pygame_gui.core import UIElement

            UIElement.on_hovered(self)

    def on_unhovered(self):
        if self.is_enabled:
            super().on_unhovered()
        else:
            from pygame_gui.core import UIElement

            UIElement.on_unhovered(self)


_classes = {}


def _lockable(button):
    cls = type(button)
    if issubclass(cls, _LockedMixin):
        return
    from scripts.ui.elements.reason_button import UIReasonButton

    if isinstance(button, UIReasonButton):
        return
    if cls not in _classes:
        _classes[cls] = type("PlayAsCat" + cls.__name__, (_LockedMixin, cls), {})
    button.__class__ = _classes[cls]


def apply(button, action: str, cat=None) -> bool:
    """grays out the button if your cat can't use it, and undoes that if they can again. True if locked"""
    if button is None:
        return False
    if allowed(action, cat):
        if getattr(button, "_pac_locked", False):
            button._pac_locked = False
            button.set_tooltip(button._pac_tooltip)
            if button._pac_enabled:
                button.enable()
        return False
    if not getattr(button, "_pac_locked", False):
        button._pac_locked = True
        button._pac_tooltip = button.tool_tip_text
        button._pac_enabled = button.is_enabled
    _lockable(button)
    button.disable()
    button.set_tooltip(reason(action))
    return True


DENS = {
    "screens.core.leader_den": "leader_den",
    "screens.core.warriors_den": "warrior_den",
    "screens.core.medicine_cat_den": "healer_den",
    "screens.core.clearing": "mediation",
    "screens.core.nursery": "nursery",
}
CAMP_LABELS = {
    "leader_den_label": "leader_den",
    "warrior_den_label": "warrior_den",
    "med_den_label": "healer_den",
    "clearing_label": "mediation",
    "nursery_label": "nursery",
}


def apply_dens(menu_buttons=None, camp_labels=None):
    """the dens menu and the den labels on the camp screen (also unlocks them when the setting is off)"""
    if not game.clan:
        return
    dens = menu_buttons.get("dens") if menu_buttons else None
    if dens is not None and hasattr(dens, "child_button_dicts"):
        for key, action in DENS.items():
            if key in dens.child_button_dicts:
                apply(dens.child_button_dicts[key], action)
    for key, action in (CAMP_LABELS.items() if camp_labels else ()):
        if key in camp_labels:
            apply(camp_labels[key], action)


RANK_UP_LINES = ("deputy", "leader", "healer apprentice", "healer", "mediator apprentice", "mediator", "queen")


def on_skip():
    """posts the rank-up line when your cat's new rank opens something up"""
    you = _you()
    rank = str(you.status.rank) if on() and _in_clan(you) else None
    last = game.clan.play_as_cat_rank
    game.clan.play_as_cat_rank = rank
    if rank is None or last is None or rank == last or rank not in RANK_UP_LINES:
        return
    from scripts.cat.cats import Cat
    from scripts.events_module.event_information import EventInformation
    from scripts.events_module.text_adjust import event_text_adjust

    text = event_text_adjust(Cat, i18n.t(f"screens.play_as_cat.rank_up.{rank}"), main_cat=you, clan=game.clan)
    game.cur_events_list.insert(0, EventInformation(text, ["misc"], [you.ID]))
