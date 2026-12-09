"""BUTTERGEN: cat voices (furbydoc's suggestion). The talk blip follows the speaking cat: kits squeak,
young cats use Clangen's blip, and grown cats sound deeper the bigger their body size gene is.
The files come from Clangen's high blip ("Honor test scripts/make_blips.py"). The "Cat voices" setting
off goes back to Clangen's single blip."""

from scripts.game_structure.game.settings import game_setting_get

CLASSIC = "dialogue_type_classic_high"
# body size (the gene's label) --> voice, for grown cats
BY_SIZE = {
    "teacup": "small", "tiny": "small", "small": "small",
    "below average": "adult", "average": "adult", "above average": "adult",
    "large": "large", "massive": "giant", "giant": "giant", "goliath": "goliath",
}


def voice_for(cat) -> str:
    if cat is None:
        return "young"
    if cat.moons < 6:
        return "kit"
    if cat.moons < 12:
        return "young"
    label = getattr(getattr(cat, "phenotype", None), "height_label", "") or ""
    return BY_SIZE.get(label.lower(), "adult")


def sound_for(cat) -> str:
    """the sound name to play for a typing blip"""
    if not game_setting_get("dialogue_cat_voices", default=True):
        return CLASSIC
    return f"dialogue_voice_{voice_for(cat)}"
