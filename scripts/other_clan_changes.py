"""BUTTERGEN: adding and removing other Clans mid-game (east_xi's suggestion), from the Edit other Clans
window. A removed Clan's living cats become loners; its dead cats stay where they are, and its ID stays
known (cats' histories point at it), it just isn't one of the other Clans anymore."""

from random import randint

import i18n

from scripts.cat.cats import Cat
from scripts.cat.enums import CatGroup, CatSocial
from scripts.config import get_config
from scripts.events_module.event_information import EventInformation
from scripts.game_structure import game

MIN_CLANS = 1
MAX_CLANS = 5


def _text(key, **kw):
    return i18n.t(f"screens.other_clan_changes.{key}", **kw)


def live_clan_ids() -> list:
    return [c.group_ID for c in game.clan.all_other_clans]


def add_other_clan(prefix: str, symbol: str, temperament: tuple, reputation: int):
    """a new Clan, made the way the game makes them at the start; in multi clan mode with all its cats"""
    from scripts.clan import OtherClan
    from scripts.cat_relations.cat_handle_funcs import init_all_relationships

    before = set(Cat.all_cats)
    clan = OtherClan(
        name=prefix,
        clancount=game.clan.clancount,
        temperament=tuple(temperament),
        chosen_symbol=symbol,
        reputation=reputation,
    )
    start = get_config("clan_creation.starting_clan_relation")
    game.clan.relations.setdefault(CatGroup.PLAYER_CLAN_ID, {})[clan.group_ID] = randint(start[0], start[1])
    game.clan.war.setdefault(CatGroup.PLAYER_CLAN_ID, {})[clan.group_ID] = {"at_war": False, "duration": 0}
    for other in game.clan.all_other_clans:
        if other is clan:
            continue
        game.clan.relations.setdefault(other.group_ID, {})[clan.group_ID] = randint(start[0], start[1])
        game.clan.war.setdefault(other.group_ID, {})[clan.group_ID] = {"at_war": False, "duration": 0}

    new_cats = [Cat.all_cats[i] for i in Cat.all_cats if i not in before]
    for cat in new_cats:
        game.clan.add_cat(cat)
        init_all_relationships(cat)
        cat.pelt.rebuild_sprite = True
        cat.assign_thought()
    if clan.leader:
        clan.leader.generate_lead_ceremony()

    game.cur_events_list.insert(0, EventInformation(_text("formed", clan=str(clan.name)), ["other_clans"]))
    return clan


def _forget_records(clan, name: str):
    """wars, relations, war plans, focus and honor records that point at the removed Clan go quietly"""
    gid = clan.group_ID
    for table in (game.clan.relations, game.clan.war):
        table.pop(gid, None)
        for row in table.values():
            if isinstance(row, dict):
                row.pop(gid, None)
    plans = getattr(game.clan, "war_plans", None)
    if isinstance(plans, dict):
        plans.pop(gid, None)
    if name in (game.clan.clans_in_focus or []):
        game.clan.clans_in_focus.remove(name)
    # honor records (judgments, secrets, waiting choices...) name the Clan they're about
    for attr, value in list(vars(game.clan).items()):
        if isinstance(value, list) and any(isinstance(v, dict) and v.get("clan") in (name, gid) for v in value):
            setattr(game.clan, attr, [v for v in value if not (isinstance(v, dict) and v.get("clan") in (name, gid))])
    if gid in game.clan.other_clan_IDs:
        game.clan.other_clan_IDs.remove(gid)
    _forget_territory(gid)


def _forget_territory(gid):
    from scripts.clan_resources import point_of_interest as poi

    for table in (poi._poi_names, poi._poi_tags, poi._poi_by_tags):
        table.pop(gid, None)
    for by_clan in poi._poi_by_category.values():
        by_clan.pop(gid, None)


def clan_name(group_ID):
    """the name of the player's Clan, another Clan, or a removed one; None for anything else (or a Clan
    removed before removed Clans were saved)"""
    if not group_ID or not game.clan:
        return None
    if group_ID == CatGroup.PLAYER_CLAN_ID:
        return game.clan.name
    for clan in game.clan.all_other_clans:
        if clan.group_ID == group_ID:
            return clan.name
    removed = getattr(game.clan, "removed_clans", {}).get(group_ID)
    return removed["name"] if removed else None


def only_forgotten_clans(group_history) -> bool:
    """True if every Clan in a cat's group history was removed with "Forget they were Clan cats" """
    if not game.clan:
        return False
    forgotten = {gid for gid, info in getattr(game.clan, "removed_clans", {}).items() if info.get("forgotten")}
    if not forgotten:
        return False
    clan_groups = _clan_groups(group_history)
    return bool(clan_groups) and clan_groups <= forgotten


def _clan_groups(group_history) -> set:
    groups = set()
    for entry in group_history:
        group_type = game.used_group_IDs.get(entry.get("group"))
        if group_type and group_type.is_any_clan_group():
            groups.add(entry["group"])
    return groups


def _new_backstory(cat):
    """founders and Clan-born cats get the backstory about their Clan breaking apart"""
    from scripts.cat.constants import BACKSTORIES

    founders = BACKSTORIES["backstory_categories"]["clan_founder_backstories"]
    if cat.backstory in founders:
        cat.backstory = "broken_clan_founder1"
    elif not cat.backstory or cat.backstory == "clanborn":
        cat.backstory = "broken_clan1"


def remove_other_clan(clan, forget: bool = False, new_backstories: bool = False):
    """the Clan is gone: its living cats become loners (a leader loses their lives and the -star).
    forget: they count as never having been Clan cats when they die (Unknown Residence, as loners).
    new_backstories: founders and Clan-born cats get a backstory about the Clan breaking apart."""
    name = str(clan.name)
    leader = clan.leader
    members = [c for c in Cat.all_cats_list
               if not c.dead and not c.faded and c.status.group_ID == clan.group_ID]
    for cat in members:
        cat.leave_clan(CatSocial.LONER)
        if new_backstories:
            _new_backstory(cat)
    if leader and not leader.dead:
        leader.name.specsuffix_hidden = True
    clan.leader = clan.deputy = clan.medicine_cat = None
    clan.leader_lives = 0

    game.clan.removed_clans[clan.group_ID] = {"name": name, "forgotten": bool(forget)}
    game.clan.all_other_clans.remove(clan)
    _forget_records(clan, name)
    game.cur_events_list.insert(0, EventInformation(_text("gone", clan=name), ["other_clans"]))
    return members
