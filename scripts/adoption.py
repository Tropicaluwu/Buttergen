"""BUTTERGEN: orphaned kits get adopted (furbydoc's suggestion). A kit with no parent alive in the Clan
may be taken in by a cat on the patrol that found them, and later by a Clanmate who is close to them or
who wants kits. The player's cat is asked when they were on that patrol. Texts: events/adoption.json."""

from random import choice, random

from scripts.cat.cats import Cat
from scripts.cat.enums import CatRank
from scripts.events_module.event_information import EventInformation
from scripts.events_module.text_adjust import event_text_adjust
from scripts.game_structure import game
from scripts.game_structure.localization import load_lang_resource

KIND = "adopt_kits"
KINDS = (KIND,)
TAKE, LEAVE = "take", "leave"
PATROL_CHANCE = 1 / 3
MOON_CHANCE = 1 / 8
LIKE_NEEDED = 20
MAX_MOONS = 6


def texts() -> dict:
    return load_lang_resource("events/adoption.json")


def _you():
    return game.clan.your_cat if game.clan else None


def _in_clan(cat) -> bool:
    return bool(cat) and not cat.dead and cat.status.alive_in_player_clan


def is_orphan(kit) -> bool:
    """a kit under 6 moons with no parent (by birth or adopted) alive in the Clan"""
    if not _in_clan(kit) or not kit.status.rank.is_baby() or kit.moons >= MAX_MOONS:
        return False
    parents = [kit.parent1, kit.parent2, getattr(kit, "parent3", None), *(kit.adoptive_parents or [])]
    return not any(_in_clan(Cat.fetch_cat(p)) for p in parents if p)


def can_adopt(cat, kits) -> bool:
    """grown, not an elder, not a kit's sibling; healers only with "Healers may adopt" on"""
    from scripts.clan_package.settings import get_clan_setting

    if not _in_clan(cat) or cat.status.rank.is_baby() or cat.status.rank.is_any_apprentice_rank():
        return False
    if cat.status.rank == CatRank.ELDER or cat.status.is_outsider:
        return False
    if cat.status.rank.is_any_medicine_rank() and not get_clan_setting("healers may adopt", default=False):
        return False
    return not any(k.ID in cat.get_siblings() or k is cat for k in kits)


def _is_queen(cat) -> bool:
    # caring for the Clan's kits is a queen's job: they come first (tanglethekittypet's suggestion)
    return cat.status.rank == CatRank.QUEEN


def _render(text, kit, parent):
    return event_text_adjust(Cat, text, main_cat=kit, random_cat=parent, clan=game.clan)


def _post(text, cats):
    game.cur_events_list.insert(0, EventInformation(text, ["misc"], [c.ID for c in cats]))


def adopt(parent, kits):
    for kit in kits:
        if parent.ID not in kit.adoptive_parents:
            kit.set_adoptive_parent(parent)


def _line(group, kits, parent):
    t = texts()[group]
    text = t["one"] if len(kits) == 1 else t["many"]
    return _render(text, kits[0], parent)


def after_patrol(patrol, before_ids) -> list:
    """kits the patrol brought home: the player's cat is asked if they were there, else 1 in 3 a
    patrol cat takes them in. Returns result lines for the patrol screen"""
    kits = [c for c in Cat.all_cats_list if c.ID not in before_ids and is_orphan(c)]
    if not kits:
        return []
    you = _you()
    cats = list(getattr(patrol, "patrol_cats", []))
    if you in cats and can_adopt(you, kits):
        from scripts.honor import choices

        if choices.pending() is None:
            choices._offer({"kind": KIND, "kits": [k.ID for k in kits],
                            "patrol": [c.ID for c in cats if c is not you]})
            return []
    return _patrol_cat_adopts(kits, [c for c in cats if c is not you])


def _patrol_cat_adopts(kits, cats) -> list:
    takers = [c for c in cats if can_adopt(c, kits)]
    if not takers or random() >= PATROL_CHANCE:
        return []
    queens = [c for c in takers if _is_queen(c)]
    parent = choice(queens or takers)
    adopt(parent, kits)
    text = _line("patrol", kits, parent)
    _post(text, [parent, *kits])
    return [text]


def on_moon():
    """each orphan kit, 1 in 8: a Clanmate who likes them 20+, has a mate and no kits, or is a queen
    takes them in"""
    if not game.clan:
        return
    you = _you()
    for kit in [c for c in Cat.all_cats_list if is_orphan(c)]:
        if random() >= MOON_CHANCE:
            continue
        takers = []
        for cat in Cat.all_cats_list:
            if cat is you or not can_adopt(cat, [kit]):
                continue
            rel = cat.relationships.get(kit.ID)
            like = rel.like if rel else 0
            wants_kits = (bool(cat.mate) and not cat.get_children()) or _is_queen(cat)
            if like >= LIKE_NEEDED or wants_kits:
                takers.append((like, cat))
        if not takers:
            continue
        parent = max(takers, key=lambda t: t[0])[1]
        adopt(parent, [kit])
        _post(_line("moon", [kit], parent), [parent, kit])


def pending_gone(c) -> bool:
    return not [k for k in (Cat.fetch_cat(i) for i in c["kits"]) if is_orphan(k)]


def window_text(c):
    kits = [k for k in (Cat.fetch_cat(i) for i in c["kits"]) if is_orphan(k)]
    t = texts()["ask"]
    prompt = _render(t["prompt_one"] if len(kits) == 1 else t["prompt_many"], kits[0], _you())
    take = t["take_one"] if len(kits) == 1 else t["take_many"]
    return prompt, [(TAKE, _render(take, kits[0], _you())), (LEAVE, _render(t[LEAVE], kits[0], _you()))]


def _decide(you) -> str:
    """let the player's cat decide: kind cats and cats who want kits take them in"""
    from scripts.lifegen_utility import get_cluster

    if set(get_cluster(you.personality.trait)) & {"sweet", "upstanding"} or (you.mate and not you.get_children()):
        return TAKE
    return LEAVE


def resolve_choice(c, option):
    from scripts.honor import choices

    you = _you()
    kits = [k for k in (Cat.fetch_cat(i) for i in c["kits"]) if is_orphan(k)]
    if not kits:
        return None
    if option == choices.DECIDE:
        option = _decide(you)
    if option == TAKE:
        adopt(you, kits)
        _post(_line("you", kits, you), [you, *kits])
        return option
    # the player's cat said no: someone else on the patrol may still take them in
    _patrol_cat_adopts(kits, [Cat.fetch_cat(i) for i in c.get("patrol", []) if Cat.fetch_cat(i)])
    return option
