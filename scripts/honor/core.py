"""BUTTERGEN: honor, reputation and Clan trust, the base of the honor system."""

from scripts.cat.enums import CatRank
from scripts.clan_package.settings import get_clan_setting
from scripts.config import get_config
from scripts.game_structure.localization import load_lang_resource

LOW, HIGH = -100, 100

# the ranks whose Clan trust matters
TRUST_RANKS = (CatRank.LEADER, CatRank.DEPUTY, CatRank.MEDICINE_CAT)

# label cutoffs, highest first: at or above the number gets the label
HONOR_LABELS = ((40, "honorable"), (10, "trustworthy"), (-9, "unremarkable"), (-39, "questionable"))
HONOR_LOWEST = "dishonored"
REPUTATION_LABELS = ((40, "respected"), (10, "trusted"), (-9, "unremarkable"), (-39, "doubted"))
REPUTATION_LOWEST = "disgraced"
TRUST_LABELS = ((40, "unwavering"), (10, "firm"), (-9, "steady"), (-39, "shaken"))
TRUST_LOWEST = "broken"


def texts() -> dict:
    return load_lang_resource("events/honor.json")


def clamp(value) -> int:
    return max(LOW, min(HIGH, int(round(value))))


HONOR_LOG_MAX = 20


def change_honor(cat, amount, why=None, act=None, clan=None, about=None):
    """why/act/clan/about go in the cat's honor history (profile), the last HONOR_LOG_MAX changes"""
    before = cat.honor
    cat.honor = clamp(cat.honor + amount)
    from scripts.game_structure import game

    if why and cat.honor != before and game.clan:
        entry = {"moon": game.clan.age, "amount": cat.honor - before, "why": why}
        if act:
            entry["act"] = act
        if clan is not None:
            entry["clan"] = str(getattr(clan, "name", clan))
        if about is not None:
            entry["about"] = about.ID
        cat.honor_log = (list(getattr(cat, "honor_log", None) or []) + [entry])[-HONOR_LOG_MAX:]


def _act_phrase(key):
    if not key:
        return None
    acts = load_lang_resource("events/honor_witness.json")["acts"]
    if key in acts:
        return acts[key][0]
    return texts()["log"]["follow"].get(key)


def honor_log_lines(cat) -> list:
    """the cat's honor history, newest first"""
    from scripts.cat.cats import Cat
    from scripts.events_module.text_adjust import event_text_adjust
    from scripts.game_structure import game

    t = texts()["log"]
    out = []
    for e in reversed(getattr(cat, "honor_log", None) or []):
        phrase = _act_phrase(e.get("act"))
        template = t["why"].get(e["why"], "")
        if not template or ("%{act}" in template and not phrase):
            template = t["why"]["broke_any" if e["amount"] < 0 else "kept_any"]
        about = Cat.fetch_cat(e["about"]) if e.get("about") else None
        if phrase and about:
            phrase = phrase.replace("[victim]", str(about.name))
        line = event_text_adjust(Cat, template.replace("%{act}", phrase or ""), main_cat=about or cat,
                                 clan=cat.status.fetch_clan_object(game.clan), other_clan=e.get("clan"))
        out.append(t["line"].replace("%{moon}", str(e["moon"])).replace("%{line}", line)
                   .replace("%{amount}", f"{e['amount']:+d}"))
    return out


def change_reputation(cat, amount):
    cat.reputation = clamp(cat.reputation + amount)


def change_clan_trust(cat, amount):
    cat.clan_trust = clamp(cat.clan_trust + amount)


def has_clan_trust(cat) -> bool:
    return cat.status.rank in TRUST_RANKS


def has_honor(cat) -> bool:
    """living Clan cats past the newborn stage. Outsiders and the dead don't show it"""
    if cat.dead or cat.status.is_outsider:
        return False
    return cat.status.rank != CatRank.NEWBORN


def _label(value, cutoffs, lowest, group) -> str:
    key = lowest
    for cutoff, name in cutoffs:
        if value >= cutoff:
            key = name
            break
    return texts()[group][key]


def honor_label(cat) -> str:
    return _label(cat.honor, HONOR_LABELS, HONOR_LOWEST, "honor")


def reputation_label(cat) -> str:
    return _label(cat.reputation, REPUTATION_LABELS, REPUTATION_LOWEST, "reputation")


def trust_label(cat) -> str:
    return _label(cat.clan_trust, TRUST_LABELS, TRUST_LOWEST, "clan_trust")


def with_number(label, value) -> str:
    """the label with its number, so small changes show: unremarkable (+6)"""
    return f"{label} ({int(value):+d})"


def profile_lines(cat) -> str:
    """the lines for the profile, each ending in a newline, or "" when the cat shows none"""
    if not has_honor(cat):
        return ""
    profile = texts()["profile"]
    from scripts.honor.judgment import profile_note

    out = profile["honor_line"].replace("%{honor}", with_number(honor_label(cat), cat.honor)).replace(
        "%{reputation}", with_number(reputation_label(cat), cat.reputation)
    ) + profile_note(cat)
    # the honor history window (ProfileScreen opens it)
    if getattr(cat, "honor_log", None):
        out += f' <a href="honor_log">{texts()["log"]["link"]}</a>'
    out += "\n"
    if has_clan_trust(cat):
        out += profile["trust_line"].replace("%{trust}", with_number(trust_label(cat), cat.clan_trust)) + "\n"
    return out


def code_frequency() -> str:
    """"rare", "normal" or "often", from the two linked Clan settings"""
    if get_clan_setting("rare code events"):
        return "rare"
    if get_clan_setting("frequent code events"):
        return "often"
    return "normal"


def healer_mates_break_code() -> bool:
    return bool(get_clan_setting("healer mates break the code"))


def card(name):
    """a [buttergen.honor] value from the game config, as the Clan's cruel season cards set it"""
    return get_config("buttergen.honor." + name)
