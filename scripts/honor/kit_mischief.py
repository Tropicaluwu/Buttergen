"""BUTTERGEN: kits who sneak out or wander to the border are dealt with by a parent or a queen right away
(kits are never judged at the full moon). Texts: events/honor_kit_mischief.json."""

from random import choice, randint, random

from scripts.cat.cats import Cat
from scripts.cat.enums import CatRank
from scripts.events_module.event_information import EventInformation
from scripts.events_module.text_adjust import event_text_adjust
from scripts.game_structure import game
from scripts.game_structure.localization import load_lang_resource

KEYS = ("kit_sneak", "kit_border")
SCOLD, BEDDING, DELAY = "scold", "bedding", "delay"
CHANCES = ((0.6, SCOLD), (0.3, BEDDING), (0.1, DELAY))
# the delay is only for a kit this old or older, caught for the second time within this many moons
DELAY_MIN_MOONS = 5
REPEAT_MOONS = 6
ELDER_LIKE = (1, 2)
PUNISHER_LIKE = -1


def texts() -> dict:
    return load_lang_resource("events/honor_kit_mischief.json")


def _in_clan(cat) -> bool:
    return bool(cat) and not cat.dead and cat.status.alive_in_player_clan


def _punisher(kit):
    parents = [Cat.fetch_cat(i) for i in kit.get_parents()]
    parents = [c for c in parents if _in_clan(c) and not c.status.rank.is_baby()]
    if parents:
        return choice(parents)
    clanmates = [c for c in Cat.all_cats_list if _in_clan(c) and c is not kit]
    queens = [c for c in clanmates if c.status.rank == CatRank.QUEEN]
    if queens:
        return choice(queens)
    adults = [c for c in clanmates if not c.status.rank.is_baby() and not c.status.rank.is_any_apprentice_rank()]
    return choice(adults) if adults else None


def delayed() -> list:
    if not hasattr(game.clan, "kit_mischief_delayed") or game.clan.kit_mischief_delayed is None:
        game.clan.kit_mischief_delayed = []
    return game.clan.kit_mischief_delayed


def punish(kit, last_time):
    """right after the mischief line. last_time: the moon this kit last did any kit mischief, or None"""
    punisher = _punisher(kit)
    if punisher is None:
        return
    you = kit is game.clan.your_cat
    roll, kind = random(), SCOLD
    for chance, name in CHANCES:
        if roll < chance:
            kind = name
            break
        roll -= chance
    if kind == DELAY:
        repeat = last_time is not None and game.clan.age - last_time <= REPEAT_MOONS
        if you or kit.moons < DELAY_MIN_MOONS or not repeat or kit.ID in delayed():
            # your cat's apprenticeship has its own window, so your kit gets the bedding instead
            kind = BEDDING if you else SCOLD
    from scripts.honor.temptation import nudge

    if kind == BEDDING:
        for elder in Cat.all_cats_list:
            if _in_clan(elder) and elder.status.rank == CatRank.ELDER:
                nudge(elder, kit, like=randint(*ELDER_LIKE))
        nudge(kit, punisher, like=PUNISHER_LIKE)
    elif kind == DELAY:
        delayed().append(kit.ID)
    text = choice(texts()[kind]["you" if you else "others"])
    text = event_text_adjust(Cat, text, main_cat=kit, random_cat=punisher, clan=game.clan)
    event = EventInformation(text, ["misc"], [kit.ID, punisher.ID])
    if you:
        game.cur_events_list.insert(1 if game.cur_events_list else 0, event)
    else:
        game.cur_events_list.append(event)


def ceremony_due(cat, apprentice_age) -> bool:
    """a kit's apprentice ceremony: at apprentice_age, or a moon later if it was pushed back"""
    if cat.ID not in delayed():
        return cat.moons == apprentice_age
    if cat.moons <= apprentice_age:
        return False
    delayed().remove(cat.ID)
    return True
