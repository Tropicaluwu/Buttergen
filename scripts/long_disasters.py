"""BUTTERGEN: long disasters (a player suggestion). Lifegen wrote these (events/disasters/*.json) but turned
them off; this is new, simpler code for their text. At most one at a time, each lasting a few moons."""

from random import choice, random

from scripts.cat.cats import Cat
from scripts.cat.enums import CatRank
from scripts.events_module.event_information import EventInformation
from scripts.events_module.text_adjust import event_text_adjust, ongoing_event_text_adjust
from scripts.game_structure import game
from scripts.game_structure.localization import load_lang_resource

SETTING = "long disasters"
START_CHANCE = 1 / 40
RARE_WEIGHT = 1 / 3
PREY_LOSS = 0.10
INJURY_CHANCE = 1 / 3
DEATH_CHANCE = 1 / 20
# Cruel Season makes them harsher
CRUEL_START = 1.5
CRUEL_PREY_LOSS = 0.15


def on() -> bool:
    from scripts.clan_package.settings.clan_settings import get_clan_setting

    return bool(game.clan) and bool(get_clan_setting(SETTING, default=True))


def _cruel() -> bool:
    return getattr(game.clan, "game_mode", None) == "cruel_season"


def all_disasters() -> dict:
    """general ones, then the Clan's biome's own (those win when both have one with the same name)"""
    out = dict(load_lang_resource("events/disasters/general.json"))
    biome = str(game.clan.biome).lower()
    try:
        out.update(load_lang_resource(f"events/disasters/{biome}.json"))
    except FileNotFoundError:
        pass
    return out


def _fits(d) -> bool:
    season = str(game.clan.current_season).lower()
    seasons = [s.lower() for s in d.get("season", ["any"])]
    if "any" not in seasons and season not in seasons:
        return False
    camps = [c.lower() for c in d.get("camp", ["any"])]
    return "any" in camps or str(game.clan.biome).lower() in camps


def _usable(text) -> bool:
    """lines naming the leader, deputy or a healer only when the Clan has one"""
    clan = game.clan
    if "lead_name" in text and not (clan.leader and not clan.leader.dead and clan.leader.status.alive_in_player_clan):
        return False
    if "dep_name" in text and not (clan.deputy and not clan.deputy.dead and clan.deputy.status.alive_in_player_clan):
        return False
    if "med_name" in text and not any(c.status.rank == CatRank.MEDICINE_CAT and not c.dead
                                      and c.status.alive_in_player_clan for c in Cat.all_cats_list):
        return False
    return True


def _post(lines, important=False):
    lines = [t for t in (lines or []) if _usable(t)]
    if not lines:
        return
    text = ongoing_event_text_adjust(Cat, choice(lines), clan=game.clan)
    event = EventInformation(text, ["misc"], [])
    if important:
        game.cur_events_list.insert(0, event)
    else:
        game.cur_events_list.append(event)


def current():
    return getattr(game.clan, "long_disaster", None)


def _start(name, d):
    game.clan.long_disaster = {"name": name, "moon": 0, "duration": int(d.get("duration", 2)), "next": None}
    _post(d.get("trigger_events"), important=True)
    # a second disaster may follow this one, as written ("chance": 1 in N, 0 never)
    seconds = d.get("secondary_disasters")
    if isinstance(seconds, dict):
        for second, info in seconds.items():
            n = info.get("chance", 0)
            if n and random() < 1 / n and second in all_disasters():
                game.clan.long_disaster["next"] = second
                break


def _clanmates():
    return [c for c in Cat.all_cats_list if not c.dead and c.status.alive_in_player_clan]


def _harm(d):
    damage = d.get("collateral_damage") or {}
    injuries = damage.get("injuries") or []
    cats = [c for c in _clanmates() if c.status.rank != CatRank.LEADER]
    if injuries and cats and random() < INJURY_CHANCE:
        from scripts.cat.conditions.gain_conditions import gain_temporary_condition

        cat = choice(cats)
        try:
            gain_temporary_condition(cat, choice(injuries))
        except Exception:  # pylint: disable=broad-except
            pass  # a condition name the game doesn't know
    deaths = (damage.get("deaths") or {}).get("death_text") or []
    adults = [c for c in cats if not c.status.rank.is_baby()]
    if deaths and adults and random() < DEATH_CHANCE:
        cat = choice(adults)
        text = event_text_adjust(Cat, choice(deaths), main_cat=cat, clan=game.clan)
        cat.history.add_death(text)
        cat.die()
        game.cur_events_list.insert(0, EventInformation(text, ["birth_death"], [cat.ID]))


def on_skip():
    if not game.clan:
        return
    state = current() or {}
    if not on():
        game.clan.long_disaster = None
        return
    disasters = all_disasters()
    if not state:
        chance = START_CHANCE * (CRUEL_START if _cruel() else 1)
        if random() >= chance:
            return
        options = [(n, d) for n, d in disasters.items()
                   if d.get("priority") in ("primary", "both") and _fits(d)]
        if not options:
            return
        weights = [RARE_WEIGHT if d.get("rarity") == "rare" else 1 for _, d in options]
        roll = random() * sum(weights)
        for (name, d), w in zip(options, weights):
            roll -= w
            if roll <= 0:
                _start(name, d)
                return
        return
    d = disasters.get(state["name"])
    if d is None:
        game.clan.long_disaster = None
        return
    state["moon"] += 1
    if state["moon"] >= state["duration"]:
        _post(d.get("conclusion_events"), important=True)
        game.clan.long_disaster = None
        if state.get("next") and state["next"] in disasters:
            _start(state["next"], disasters[state["next"]])
        return
    progress = d.get("progress_events") or {}
    _post(progress.get(f"moon{state['moon']}") or (choice(list(progress.values())) if progress else []))
    pile = getattr(game.clan, "freshkill_pile", None)
    if pile is not None and pile.total_amount:
        pile.remove_freshkill(pile.total_amount * (CRUEL_PREY_LOSS if _cruel() else PREY_LOSS), take_random=True)
    _harm(d)
