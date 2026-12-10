"""BUTTERGEN: how the player's cat came to the Clan (furbydoc's suggestion). The Start choice at Clan
creation, the new starts' records, and the secrets of the stolen kit and the healer's secret kit
coming out. The births themselves are in events.generate_birth_event. Texts: events/protag_start.json.
Design: Notes\\Buttergen suggestions 2026-12-09 (pitch).txt, Notes\\Buttergen protagonist starts text
(for review).txt"""

from random import choice, randint, random

from scripts.cat.cats import Cat
from scripts.cat.enums import CatGroup, CatRank, CatSocial
from scripts.events_module.event_information import EventInformation
from scripts.events_module.text_adjust import event_text_adjust
from scripts.game_structure import game
from scripts.game_structure.localization import load_lang_resource

RANDOM, CLANBORN, ABANDONED = "random", "clanborn", "abandoned"
THUNDERPATH, BROUGHT, STOLEN, LEFT, HEALER_KIT = "thunderpath", "brought", "stolen", "left", "healer_kit"
KINDS = (RANDOM, CLANBORN, ABANDONED, THUNDERPATH, BROUGHT, STOLEN, LEFT, HEALER_KIT)
SECRET_KINDS = (STOLEN, HEALER_KIT)

# A: the kittypet parent comes too, 1 in 3. C: from another Clan 2 in 3, else from Twolegs.
# D: from another Clan half the time (multi clan mode only), else loners
PARENT_COMES, FROM_CLAN, LEFT_BY_CLAN = 1 / 3, 2 / 3, 0.5
# the secret comes out on its own: each full moon from 6 moons old, then the whole Clan or only the player's cat
OUT_CHANCE, OUT_FROM, CLAN_HEARS = 1 / 40, 6, 0.5


def texts() -> dict:
    return load_lang_resource("events/protag_start.json")


def label(kind) -> str:
    return texts()["starts"][kind]


def labels() -> list:
    return [label(k) for k in KINDS]


def kind_of_label(text) -> str:
    return next((k for k in KINDS if label(k) == text), RANDOM)


def record() -> dict:
    rec = getattr(game.clan, "protag_start", None) if game.clan else None
    if not isinstance(rec, dict):
        rec = {}
        if game.clan:
            game.clan.protag_start = rec
    return rec


def picked() -> str:
    kind = record().get("kind", RANDOM)
    return kind if kind in KINDS else RANDOM


def pick(kind):
    """the Start choice: a new record for the cat about to be born"""
    if game.clan:
        game.clan.protag_start = {"kind": kind if kind in KINDS else RANDOM}


def _you():
    return game.clan.your_cat if game.clan else None


def _alive_in_clan(cat) -> bool:
    return bool(cat) and not cat.dead and cat.status.alive_in_player_clan


def _clan_named(name):
    from scripts.honor.witness import _clan_by_name

    return _clan_by_name(name) if name else None


def _post(text, main_cat, other=None, other_clan=None):
    text = event_text_adjust(Cat, text, main_cat=main_cat, random_cat=other, clan=game.clan,
                             other_clan=other_clan)
    game.cur_events_list.insert(0, EventInformation(text, ["misc"], [c.ID for c in (main_cat, other) if c]))
    return text


# the births (events.generate_birth_event)

def other_clan_family(clan, kit_moons=0):
    """two parents who live in another Clan, mates, for a kit born there. Only multi clan mode has real
    cats in the other Clans; returns [] otherwise"""
    from scripts.events_module.consequences import create_new_cat

    if not clan or game.clan.clancount != "multiclan":
        return []
    parents = []
    for i in range(2):
        gender = None
        if parents:
            gender = "male" if parents[0].gender in ("female", "molly") else "female"
        cat = create_new_cat(Cat, new_name=True, rank=CatRank.WARRIOR, original_social=CatSocial.CLANCAT,
                             original_group=clan.group_ID, group=clan.group_ID, backstory="clanborn",
                             moons=randint(15, 80) if not parents else parents[0].moons, gender=gender)[0]
        parents.append(cat)
    parents[0].set_mate(parents[1])
    return parents


def healer_parent(kit, could_be_parents):
    healers = [c for c in Cat.all_cats_list if _alive_in_clan(c) and c.status.rank.is_any_medicine_rank()
               and c.age.can_have_mate() and could_be_parents(kit, [c])]
    return choice(healers) if healers else None


def foster_for(healer):
    from scripts.honor import healer as healer_code

    return healer_code._foster(healer, [healer])


def note_stolen(kit, thief, clan, real_parents):
    """the theft is on record like any other, so the Clan's ways of learning it work for it too"""
    game.clan.code_stolen_kits.append({
        "kit": kit.ID, "from": clan.name if clan else None, "by": [thief.ID], "moon": game.clan.age,
        "learned": [], "out": False,
    })
    rec = record()
    rec.update({"thief": thief.ID, "clan": clan.name if clan else None,
                "source": "clan" if clan else "twoleg", "parents": [p.ID for p in real_parents],
                "truth": "stolen_clan1" if clan else "stolen_twoleg1"})
    _secret_start(kit)


def note_healer_kit(kit, healer, foster):
    from scripts.honor import healer as healer_code
    from scripts.honor import witness

    witness.add_secret(healer, foster, healer_code.KITS_ACT, None)
    rec = record()
    rec.update({"healer": healer.ID, "foster": foster.ID, "parents": [healer.ID], "truth": "healer_kit1"})
    _secret_start(kit)


def _secret_start(kit):
    rec = record()
    rec.update({"cat": kit.ID, "out": False, "you_know": False, "honor_done": False})


# the secret

def _secret() -> dict:
    """the record of the player's cat's secret start, while it's still a secret to someone"""
    rec = record()
    you = _you()
    if rec.get("kind") not in SECRET_KINDS or "cat" not in rec or you is None or rec["cat"] != you.ID:
        return {}
    if rec.get("out"):
        return {}
    return rec


def _offender(rec):
    return Cat.fetch_cat(rec.get("thief") or rec.get("healer"))


def _act(rec) -> str:
    from scripts.honor import halfclan, healer

    return halfclan.STEAL_ACT if rec["kind"] == STOLEN else healer.KITS_ACT


def _key(rec) -> str:
    return HEALER_KIT if rec["kind"] == HEALER_KIT else "stolen_" + rec["source"]


def _theft(rec):
    you = _you()
    return next((t for t in game.clan.code_stolen_kits if you and t["kit"] == you.ID
                 and rec.get("thief") in t["by"]), None)


def _learn_truth(rec):
    """the player's cat knows: the backstory says what really happened, and the family tree shows the
    real parents (the ones who raised them stay their adoptive parents)"""
    you = _you()
    if rec.get("you_know") or you is None:
        return
    rec["you_know"] = True
    you.backstory = rec.get("truth") or you.backstory
    parents = [p for p in (Cat.fetch_cat(i) for i in rec.get("parents", [])) if p]
    if parents:
        you.parent1 = parents[0].ID
        you.parent2 = parents[1].ID if len(parents) > 1 else None
        try:
            you.create_inheritance_new_cat()
        except Exception:  # pylint: disable=broad-except
            pass
        from scripts.cat_relations.inheritance2 import inheritance_db

        inheritance_db.load_inheritances(Cat)


def came_out(cat, key):
    """halfclan.came_out hands every misdeed that comes out here: the cat who took the player's cat, or
    the healer parent, loses honor once, and the whole Clan knows"""
    rec = _secret()
    if not rec or cat is None or key != _act(rec) or _offender(rec) is not cat:
        return
    rec["out"] = True
    _learn_truth(rec)
    if rec.get("honor_done"):
        return
    rec["honor_done"] = True
    from scripts.honor import code, core, healer
    from scripts.honor.acts import ACTS, HONOR_LOSS

    counts = code.counts(key) and (rec["kind"] != HEALER_KIT or healer.on())
    if counts and not cat.dead:
        core.change_honor(cat, -randint(*HONOR_LOSS[ACTS[key]["level"]]), why="broke", act=key,
                          clan=_clan_named(rec.get("clan")))


def _clan_hears(rec):
    """the whole Clan learns it: the line, then the misdeed comes out the usual way (judgment, honor)"""
    from scripts.honor import witness

    offender = _offender(rec)
    you = _you()
    clan = _clan_named(rec.get("clan"))
    _post(texts()["out"][_key(rec)], you, offender, clan)
    key = _act(rec)
    game.clan.code_secrets = [s for s in game.clan.code_secrets
                              if not (offender and s["offender"] == offender.ID and s["act"] == key)]
    if rec["kind"] == STOLEN:
        theft = _theft(rec)
        if theft:
            theft["out"] = True
    if _alive_in_clan(offender):
        if rec["kind"] == HEALER_KIT:
            from scripts.honor import healer

            healer.mark_known(offender)
        witness.report(offender, None, key, clan, "out")
    # a dead or gone offender can't be judged, but the truth is out all the same
    came_out(offender, key)
    rec["out"] = True
    _learn_truth(rec)


def _you_find_out(rec) -> bool:
    """only the player's cat learns it. A stolen kit gets the usual choice (stay quiet, confront, look
    for their family). False if the choice can't be offered this moon"""
    from scripts.honor import choices, halfclan

    offender = _offender(rec)
    clan = _clan_named(rec.get("clan"))
    if rec["kind"] == STOLEN:
        theft = _theft(rec)
        if theft is None or not choices.can_offer():
            return False
        _post(texts()["alone"][_key(rec)], _you(), offender, clan)
        halfclan._learn(theft, _you(), "")
    else:
        if offender is None:
            return False
        _post(texts()["alone"][_key(rec)], _you(), offender, clan)
    _learn_truth(rec)
    return True


def on_skip(full_moon: bool):
    rec = _secret()
    if not rec:
        return
    you = _you()
    # the theft records' own ways (overheard, a deathbed, another cat telling) may have told the player's cat
    theft = _theft(rec) if rec["kind"] == STOLEN else None
    if theft and you.ID in theft.get("learned", []):
        _learn_truth(rec)
    if theft and theft.get("out"):
        rec["out"] = True
        _learn_truth(rec)
        return
    if not full_moon or not _alive_in_clan(you) or you.moons < OUT_FROM or random() >= OUT_CHANCE:
        return
    if random() < CLAN_HEARS:
        _clan_hears(rec)
    elif not rec.get("you_know"):
        _you_find_out(rec)
