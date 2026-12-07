"""BUTTERGEN: what a murder does (furbydoc's suggestion): honor, what the Clan thinks of the killer,
judgment, other Clans, the victim's kin and the cats who kept the secret.
Design: Notes/Buttergen murder effects (pitch).txt. Texts: events/honor_murder.json."""

from random import choice, randint

from scripts.cat.enums import CatGroup, CatRank
from scripts.game_structure import game
from scripts.game_structure.localization import load_lang_resource
from scripts.honor import code, core
from scripts.honor.acts import ACTS, HONOR_LOSS

# the act keys: a kit's murder has no rule, so it always counts
MURDER, MURDER_KIT, MURDER_WAR = "murder", "murder_kit", "murder_war"
MURDER_ACTS = (MURDER, MURDER_KIT, MURDER_WAR)

KIT_ELDER_EXTRA = 10
APPRENTICE_EXTRA = 5
HURT_EXTRA = 5
KIN_EXTRA = 5

OUTRAGED, UNEASY, UNDERSTANDING, APPROVING = "outraged", "uneasy", "understanding", "approving"
VIEW_STATS = {
    OUTRAGED: {"like": -15, "trust": -15, "respect": -10},
    UNEASY: {"like": -5, "trust": -10},
    UNDERSTANDING: {"trust": -5},
    APPROVING: {"respect": 5, "trust": 5},
}
# the most cats the "only [names]" line names
NAMES_MAX = 3
GRUDGE = -30
KEEPER_TRUST = (2, 4)
OTHER_CLAN_DROP = {"normal": 5, "kit_elder": 8, "war": 2}
MIN_VIEW_MOONS = 6


def texts() -> dict:
    return load_lang_resource("events/honor_murder.json")


def _is_kit(cat) -> bool:
    return cat.status.rank in (CatRank.KITTEN, CatRank.NEWBORN)


def _kit_or_elder(cat) -> bool:
    return _is_kit(cat) or cat.status.rank == CatRank.ELDER


def _group(cat):
    return cat.status.get_last_living_group() or cat.status.group_ID


def _victim_clan(victim):
    """the other Clan the victim belonged to, or None if they were from the player's Clan"""
    group = _group(victim)
    if group == CatGroup.PLAYER_CLAN_ID:
        return None
    return next((c for c in game.clan.all_other_clans if c.group_ID == group), None)


def at_war(killer, victim) -> bool:
    a, b = _group(killer), _group(victim)
    if not a or not b or a == b:
        return False
    war = getattr(game.clan, "war", {}) or {}
    return bool(war.get(a, {}).get(b, {}).get("at_war") or war.get(b, {}).get(a, {}).get("at_war"))


def is_known_murderer(cat) -> bool:
    return any(m["revealed"]["to_clan"] for m in cat.history.murder.get("is_murderer", []))


def _kin_or_mate(a, b) -> bool:
    return b.ID in a.mate or a.is_related(b, True)


def act_key(killer, victim) -> str:
    if _is_kit(victim):
        return MURDER_KIT
    if at_war(killer, victim) and victim.status.rank != CatRank.ELDER:
        return MURDER_WAR
    return MURDER


def honor_loss(killer, victim, key) -> int:
    loss = randint(*HONOR_LOSS[ACTS[key]["level"]])
    if key != MURDER_WAR:
        if _kit_or_elder(victim):
            loss += KIT_ELDER_EXTRA
        elif victim.status.rank.is_any_apprentice_rank():
            loss += APPRENTICE_EXTRA
        if getattr(victim, "hurt_when_died", False):
            loss += HURT_EXTRA
        if _kin_or_mate(killer, victim):
            loss += KIN_EXTRA
    if is_known_murderer(victim):
        loss //= 2
    elif getattr(victim, "honor", 0) <= -40:
        loss = loss * 3 // 4
    return loss


def _record(killer, victim):
    for m in reversed(killer.history.murder.get("is_murderer", [])):
        if m["victim"] == victim.ID:
            return m
    return None


def on_murder(killer, victim):
    """called from History.add_murder: the killer loses honor now, even if nobody knows"""
    record = _record(killer, victim)
    if record is None or not game.clan:
        return
    key = act_key(killer, victim)
    record["act"] = key
    if not code.counts(key):
        record["honor_loss"] = 0
        return
    loss = honor_loss(killer, victim, key)
    record["honor_loss"] = loss
    if core.has_honor(killer):
        core.change_honor(killer, -loss, why="broke", act=key, about=victim)


def victim_name(cat) -> str:
    """the newest victim of this cat, for [victim] in the act phrase"""
    from scripts.cat.cats import Cat

    for m in reversed(cat.history.murder.get("is_murderer", []) if cat else []):
        victim = Cat.fetch_cat(m["victim"])
        if victim:
            return str(victim.name)
    return ""


def fill_victim(text, cat) -> str:
    if "[victim]" not in text:
        return text
    return text.replace("[victim]", victim_name(cat))


def _like(a, b) -> int:
    rel = a.relationships.get(b.ID) if a and b else None
    return rel.like if rel else 0


def view_of(viewer, killer, victim) -> str:
    """what one cat thinks of the killer once they know"""
    if _kin_or_mate(viewer, victim):
        return OUTRAGED
    score = 10
    if _is_kit(victim):
        score += 15
    elif victim.status.rank == CatRank.ELDER:
        score += 10
    if _like(viewer, victim) >= 20:
        score += 10
    if _like(viewer, victim) <= -20:
        score -= 10
    if _kin_or_mate(viewer, killer) or _like(viewer, killer) >= 20:
        score -= 10
    if is_known_murderer(victim):
        score -= 15
    if getattr(victim, "honor", 0) <= -10:
        score -= 8
    try:
        if victim.status.is_shunned():
            score -= 8
    except Exception:  # pylint: disable=broad-except
        pass
    if at_war(viewer, victim):
        score -= 12
    if viewer.personality.lawfulness >= 12:
        score += 5
    elif viewer.personality.lawfulness <= 4:
        score -= 5
    if viewer.personality.aggression >= 12:
        score -= 5
    if viewer.honor >= 40:
        score += 5
    elif viewer.honor <= -40:
        score -= 5
    if viewer.history.murder.get("is_murderer"):
        score -= 10
    if score >= 20:
        return OUTRAGED
    if score >= 10:
        return UNEASY
    if score >= 1:
        return UNDERSTANDING
    return APPROVING


def _clan_cats(exclude):
    from scripts.cat.cats import Cat

    out = []
    for cat_id in game.clan.clan_cats:
        cat = Cat.fetch_cat(cat_id)
        if cat and not cat.dead and cat.status.alive_in_player_clan and cat not in exclude \
                and cat.moons >= MIN_VIEW_MOONS:
            out.append(cat)
    return out


def _overall(views: dict) -> str:
    total = sum(len(v) for v in views.values())
    if not total:
        return "divided"
    if len(views[OUTRAGED]) * 2 >= total:
        return OUTRAGED
    if (len(views[UNDERSTANDING]) + len(views[APPROVING])) * 2 > total:
        return "lenient"
    if len(views[UNEASY]) * 2 >= total:
        return UNEASY
    return "divided"


def _render(text, killer, other=None, other_clan=None, victim=None):
    from scripts.cat.cats import Cat
    from scripts.events_module.text_adjust import event_text_adjust

    if victim is not None:
        text = text.replace("[victim]", str(victim.name))
    return event_text_adjust(Cat, text, main_cat=killer, random_cat=other, clan=game.clan,
                             other_clan=other_clan)


def _post(text, cats):
    from scripts.events_module.event_information import EventInformation

    game.cur_events_list.append(EventInformation(text, ["misc"], [c.ID for c in cats if c]))


def on_reveal(killer, victim, knowers=(), judge=True) -> dict:
    """the whole Clan has found out. Returns {"lenient": the Clan lets it go, "judged": queued for a
    judgment, "text": the line for how the Clan took it}. judge=False: the caller punishes
    (the murder screen)"""
    from scripts.cat.cats import Cat
    from scripts.honor import judgment, moments
    from scripts.honor.temptation import nudge

    out = {"lenient": False, "judged": False, "text": ""}
    if not game.clan:
        return out
    record = _record(killer, victim) or {}
    if record.get("effects_done"):
        return out
    if record:
        record["effects_done"] = True
    key = record.get("act") or act_key(killer, victim)
    loss = record.get("honor_loss")
    if loss is None:
        loss = honor_loss(killer, victim, key) if code.counts(key) else 0
    you = game.clan.your_cat
    other_clan = _victim_clan(victim)

    # reputation and Clan trust
    if loss and not killer.dead:
        core.change_reputation(killer, -(loss // 2))
        if core.has_clan_trust(killer):
            core.change_clan_trust(killer, -(loss // 2))

    # what each cat thinks
    views = {OUTRAGED: [], UNEASY: [], UNDERSTANDING: [], APPROVING: []}
    for viewer in _clan_cats((killer, victim)):
        view = view_of(viewer, killer, victim)
        views[view].append(viewer)
        stats = dict(VIEW_STATS[view])
        if view == OUTRAGED and _kin_or_mate(viewer, victim):
            stats = {k: v * 2 for k, v in stats.items()}
        group = "came_out" if view in (OUTRAGED, UNEASY) else "why_right"
        log = fill_victim(moments.log_line(group, killer, viewer, key), killer)
        nudge(viewer, killer, log=log, **stats)
    overall = _overall(views)
    out["lenient"] = overall == "lenient"

    t = texts()
    if killer is you:
        line = choice(t["views_you"][overall])
    elif overall == "lenient" and is_known_murderer(victim):
        line = choice(t["views"]["lenient_murderer"])
    elif overall == "lenient" and other_clan is not None and at_war(killer, victim):
        line = choice(t["views"]["lenient_war"])
    else:
        line = choice(t["views"][overall])
    text = _render(line, killer, other_clan=other_clan, victim=victim)
    if overall != "lenient" and 1 <= len(views[APPROVING]) <= NAMES_MAX:
        from scripts.events_module.text_adjust import adjust_list_text

        names = adjust_list_text([str(c.name) for c in views[APPROVING]])
        extra = choice(t["views"]["names"]).replace("[names]", names)
        text += " " + _render(extra, killer, victim=victim)
    out["text"] = text

    # the cats who knew and said nothing
    for keeper_id in knowers:
        keeper = Cat.fetch_cat(keeper_id)
        if not keeper or keeper.dead or keeper is killer or not keeper.status.alive_in_player_clan:
            continue
        line = choice(t["keepers"]["you" if keeper is you else "others"])
        _post(_render(line, killer, keeper, victim=victim), [keeper, killer])
        for cat in _clan_cats((killer, keeper)):
            if not _kin_or_mate(cat, keeper):
                nudge(cat, keeper, trust=-randint(*KEEPER_TRUST))

    # the victim's Clan, if it's another one
    if other_clan is not None and _group(killer) == CatGroup.PLAYER_CLAN_ID:
        kind = "war" if at_war(killer, victim) else "kit_elder" if _kit_or_elder(victim) else "normal"
        if kind == "war" and _kit_or_elder(victim):
            kind = "kit_elder"
        game.clan.set_relations(game.clan, other_clan, offset=-OTHER_CLAN_DROP[kind])
        _post(_render(choice(t["other_clan"][kind]), killer, other_clan=other_clan, victim=victim),
              [killer])

    # a judgment, unless the Clan lets it go
    if judge and not out["lenient"] and not killer.dead and killer.status.alive_in_player_clan \
            and killer.status.rank != CatRank.LEADER and code.counts(key):
        judgment.queue(killer, key, other_clan)
        for entry in game.clan.code_judgments:
            if entry["cat"] == killer.ID and entry["act"] == key:
                entry["victim"] = victim.ID
                entry["murder_push"] = 1 if overall == OUTRAGED else 0
                if _kit_or_elder(victim):
                    entry["exile"] = True
                out["judged"] = True
    return out


def judgment_lines(entry, clan_push) -> tuple:
    """(line before the sentence, Clan push line) for a murder judgment, or ("", None)"""
    from scripts.cat.cats import Cat

    victim = Cat.fetch_cat(entry.get("victim")) if entry.get("victim") else None
    if victim is None:
        return "", None
    t = texts()["judgment"]
    before = choice(t["exile"]).replace("[victim]", str(victim.name)) if entry.get("exile") else ""
    push = choice(t["clan_harsh"]).replace("[victim]", str(victim.name)) if clan_push > 0 else None
    return before, push


def on_skip():
    """the victim's kin never forgive: their like for a revealed killer stays at GRUDGE or below"""
    from scripts.cat.cats import Cat
    from scripts.honor import moments

    if not game.clan:
        return
    line = texts()["grudge_log"]
    for killer in [Cat.fetch_cat(i) for i in game.clan.clan_cats]:
        if not killer or killer.dead:
            continue
        for m in killer.history.murder.get("is_murderer", []):
            if not m["revealed"]["to_clan"]:
                continue
            victim = Cat.fetch_cat(m["victim"])
            if not victim:
                continue
            for kin in _clan_cats((killer,)):
                if not _kin_or_mate(kin, victim):
                    continue
                rel = kin.relationships.get(killer.ID)
                if rel is None or rel.like <= GRUDGE:
                    continue
                first = not m.setdefault("grudges", []).count(kin.ID)
                drop = rel.like - GRUDGE
                rel.like = GRUDGE
                if first:
                    m["grudges"].append(kin.ID)
                    moments.log(kin, killer, _render(line, killer, victim=victim), -drop)
