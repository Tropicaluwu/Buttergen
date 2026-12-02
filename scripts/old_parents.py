"""BUTTERGEN: old parents (a player suggestion). When one of your cat's parents becomes an elder your cat
goes to see them, and about every 6 moons after that something comes up. Each choice has a kind, a middle
and a cold answer. Texts: events/old_parents.json."""

from random import choice, random

from scripts.cat.cats import Cat
from scripts.cat.enums import CatRank
from scripts.events_module.event_information import EventInformation
from scripts.events_module.text_adjust import event_text_adjust
from scripts.game_structure import game
from scripts.game_structure.localization import load_lang_resource

KIND = "old_parent"
KINDS = (KIND,)
KIND_ANSWER, MIDDLE, COLD = "kind", "middle", "cold"
ANSWERS = (KIND_ANSWER, MIDDLE, COLD)
EVERY = 6
LATER = ("joints", "cough", "secret", "last_look", "proud", "names")
# (like both ways, trust both ways, like from them only) per event and answer
EFFECTS = {
    "first": {KIND_ANSWER: (5, 3, 0), MIDDLE: (4, 0, 0), COLD: (0, 0, -8)},
    "joints": {KIND_ANSWER: (4, 2, 0), MIDDLE: (2, 0, 0), COLD: (0, 0, -5)},
    "cough": {KIND_ANSWER: (5, 3, 0), MIDDLE: (3, 0, 0), COLD: (0, 0, -3)},
    "secret": {KIND_ANSWER: (0, 4, 0), MIDDLE: (0, 0, 0), COLD: (0, 0, -6)},
    "last_look": {KIND_ANSWER: (6, 3, 0), MIDDLE: (3, 0, 0), COLD: (0, 0, -4)},
    "proud": {KIND_ANSWER: (3, 0, 0), MIDDLE: (0, 0, 0), COLD: (0, 0, -4)},
    "names": {KIND_ANSWER: (4, 0, 0), MIDDLE: (0, 2, 0), COLD: (0, 0, -6)},
}
REMEMBERED_BONUS = 2
SECRET_TRUTH = 1 / 3
COUGH_BETTER = 1 / 2
HURT_CHANCE = 1 / 10
COUGHS = ("running nose", "whitecough")


def texts() -> dict:
    return load_lang_resource("events/old_parents.json")


def _you():
    return game.clan.your_cat if game.clan else None


def _in_clan(cat) -> bool:
    return bool(cat) and not cat.dead and cat.status.alive_in_player_clan


def _state() -> dict:
    if getattr(game.clan, "old_parents", None) is None:
        game.clan.old_parents = {}
    return game.clan.old_parents


def _parents(you) -> list:
    return [c for c in (Cat.fetch_cat(i) for i in you.get_parents()) if c is not None]


def _render(text, parent, other=None):
    return event_text_adjust(Cat, text, main_cat=parent, random_cat=other, clan=game.clan)


def _post(text, ids):
    game.cur_events_list.insert(0, EventInformation(text, ["misc"], ids))


def on_skip():
    """offers the next old parent event, and the line when an elder parent dies"""
    you = _you()
    if not game.clan or you is None:
        return
    from scripts.honor import choices

    state = _state()
    for parent in _parents(you):
        entry = state.get(parent.ID)
        if parent.dead:
            if entry and not entry.get("mourned"):
                entry["mourned"] = True
                if _in_clan(you):
                    key = "death_kind" if entry.get("kind", 0) >= entry.get("cold", 0) else "death_cold"
                    _post(_render(texts()[key], parent), [parent.ID, you.ID])
            continue
        if (not _in_clan(you) or not _in_clan(parent) or parent.status.rank != CatRank.ELDER
                or you.status.rank.is_baby() or not choices.can_offer()):
            continue
        if entry is None:
            event = "first"
        elif game.clan.age >= entry.get("next", 0):
            event = choice([e for e in LATER if e != entry.get("last")] or list(LATER))
        else:
            continue
        choices._offer({"kind": KIND, "cat": parent.ID, "event": event})
        return


def pending_gone(c) -> bool:
    return not _in_clan(Cat.fetch_cat(c["cat"]))


def window_text(c):
    parent = Cat.fetch_cat(c["cat"])
    part = texts()[c["event"]]
    prompt = _render(part["prompt"], parent)
    entry = _state().get(parent.ID) or {}
    if entry.get("cold"):
        prompt = _render(texts()["remembers"], parent) + " " + prompt
    return prompt, [(a, _render(label, parent)) for a, label in zip(ANSWERS, part["options"])]


def _decide(you, parent) -> str:
    """let your cat decide: by how your cat feels about them, and their nature"""
    from scripts.lifegen_utility import get_cluster

    rel = you.relationships.get(parent.ID)
    like = rel.like if rel else 0
    clusters = set(get_cluster(you.personality.trait))
    if like < 0 or (clusters & {"brooding", "unabashed"} and like < 20):
        return COLD
    if like >= 20 or clusters & {"sweet", "upstanding"}:
        return KIND_ANSWER
    return MIDDLE


def resolve_choice(c, option):
    from scripts.honor import choices
    from scripts.honor.temptation import nudge

    you, parent = _you(), Cat.fetch_cat(c["cat"])
    event = c["event"]
    if option == choices.DECIDE:
        option = _decide(you, parent)
    entry = _state().setdefault(parent.ID, {})
    remembered = bool(entry.get("cold"))
    like, trust, from_them = EFFECTS[event][option]
    if option == KIND_ANSWER and remembered:
        like += REMEMBERED_BONUS
    if like or trust:
        nudge(you, parent, like=like, trust=trust)
        nudge(parent, you, like=like, trust=trust)
    if from_them:
        nudge(parent, you, like=from_them)
    entry["kind" if option == KIND_ANSWER else "cold" if option == COLD else "middle"] = (
        entry.get("kind" if option == KIND_ANSWER else "cold" if option == COLD else "middle", 0) + 1)
    entry["next"] = game.clan.age + EVERY
    entry["last"] = event
    part = texts()[event]
    text = _render(part["results"][ANSWERS.index(option)], parent)
    _post(text, [parent.ID, you.ID])
    _extra(event, option, you, parent, part)
    return option


def _extra(event, option, you, parent, part):
    if event == "cough" and option == MIDDLE and random() < COUGH_BETTER:
        have = {c.name for c in parent.temporary_conditions}
        for name in COUGHS:
            if name in have:
                parent.remove_condition(name)
                break
    elif event == "last_look" and option == KIND_ANSWER and random() < HURT_CHANCE:
        from scripts.explore_patrol import _injure

        hurt = choice([you, parent])
        _injure(hurt)
        _post(_render(part["hurt"], parent, hurt), [hurt.ID])
    elif event == "secret" and option == KIND_ANSWER and random() < SECRET_TRUTH:
        from scripts.honor import halfclan

        for source, kit in halfclan._sources():
            if kit is you:
                hider = halfclan._hider(source)
                halfclan._learn(source, you, halfclan._key(source, "learn_parent") if hider is parent else "")
                break
