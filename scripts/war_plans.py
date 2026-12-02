"""BUTTERGEN: war plans (a player suggestion). While the player's Clan is at war, the leader's den picks a
plan for each enemy. It holds until changed or the war ends. Texts: screens/war_plans.en.json."""

from random import choice, randint, random

import i18n

from scripts.cat.cats import Cat
from scripts.events_module.event_information import EventInformation
from scripts.events_module.text_adjust import ongoing_event_text_adjust
from scripts.game_structure import game

PLANS = ("attack", "defend", "raid", "peace")
BATTLES = {"attack": 1.5, "defend": 0.5}
MAX_BATTLE_CHANCE = 0.95
ATTACK_WIN = 0.05
DEFEND_THRESHOLD = 3
RAID_PREY = (1, 3)
RAID_RELATIONS = -2
PEACE_CHANCE = 0.10
PEACE_PER_RELATION = 0.01
PEACE_RESPECT = (1, 2)


def _plans() -> dict:
    if getattr(game.clan, "war_plans", None) is None:
        game.clan.war_plans = {}
    return game.clan.war_plans


def plan_for(enemy_id) -> str:
    return _plans().get(str(enemy_id))


def player_enemies() -> list:
    return list(game.clan.get_wars(game.clan.group_ID)) if game.clan else []


def text(key, **kw) -> str:
    return i18n.t(f"screens.war_plans.{key}", **kw)


def set_plan(enemy_id, plan):
    """the leader's den picks a plan: the Clan hears it"""
    if plan_for(enemy_id) == plan:
        return
    _plans()[str(enemy_id)] = plan
    clan = game.clan
    line = text(f"{plan}_line")
    if clan.leader and not clan.leader.dead:
        message = ongoing_event_text_adjust(Cat, text("announce", line=line), clan=clan)
    else:
        message = ongoing_event_text_adjust(Cat, text("announce_no_leader", line=line), clan=clan)
    game.cur_events_list.insert(0, EventInformation(message, ["other_clans"], [], clan=clan.group_ID))
    if plan == "peace" and clan.leader:
        # some cats think it's weak
        from scripts.lifegen_utility import get_cluster
        from scripts.honor.temptation import nudge

        for cat in Cat.all_cats_list:
            if (cat is not clan.leader and not cat.dead and cat.status.alive_in_player_clan
                    and "assertive" in get_cluster(cat.personality.trait)):
                nudge(cat, clan.leader, respect=-randint(*PEACE_RESPECT))


def battle_chance(clan, enemy_id, chance) -> float:
    """how likely this moon's event is about the war (short_event_generation)"""
    if clan is not game.clan:
        return chance
    factor = BATTLES.get(plan_for(enemy_id), 1)
    return min(MAX_BATTLE_CHANCE, chance * factor)


def threshold_bonus(clan_id, enemy_id) -> int:
    if clan_id != game.clan.group_ID:
        return 0
    return DEFEND_THRESHOLD if plan_for(enemy_id) == "defend" else 0


def war_end(clan_id, enemy_id, relations) -> str:
    """"victory" or "truce" if the plan ends the war this moon (check_war), else None"""
    if clan_id != game.clan.group_ID:
        return None
    plan = plan_for(enemy_id)
    if plan == "attack" and random() < ATTACK_WIN:
        return "victory"
    if plan == "peace" and random() < PEACE_CHANCE + PEACE_PER_RELATION * max(relations, 0):
        return "truce"
    return None


_LOSS_WORDS = ("defeat", "surrender", "victor", "yield", "pleads", "pushed")


def end_lines(kind, war_txt) -> list:
    if kind == "victory":
        return list(war_txt["loss_events"])
    return [line for line in war_txt["conclusion_events"] if not any(w in line for w in _LOSS_WORDS)]


def on_skip():
    """raids bring prey home, and plans for wars that ended are dropped"""
    if not game.clan:
        return
    enemies = {str(e) for e in player_enemies()}
    for enemy_id in list(_plans()):
        if enemy_id not in enemies:
            del _plans()[enemy_id]
    for enemy_id in enemies:
        if plan_for(enemy_id) != "raid":
            continue
        pile = getattr(game.clan, "freshkill_pile", None)
        if pile is not None:
            pile.add_freshkill(randint(*RAID_PREY))
        enemy = next((c for c in game.clan.all_other_clans if str(c.group_ID) == enemy_id), None)
        if enemy is not None:
            game.clan.set_relations(game.clan, enemy, max(0, game.clan.get_relations(game.clan, enemy) + RAID_RELATIONS))


def war_plans_window(enemy_id, on_done=None):
    import pygame_gui

    from scripts.ui.elements.surface_image_button import UISurfaceImageButton
    from scripts.ui.generate_button import ButtonStyles, get_button_dict
    from scripts.ui.scale import ui_scale
    from scripts.ui.windows.window_base_class import GameWindow
    import pygame

    class WarPlansWindow(GameWindow):
        def __init__(self):
            super().__init__(ui_scale(pygame.Rect((225, 200), (350, 270))))
            self.set_blocking(True)
            enemy = next((c for c in game.clan.all_other_clans if str(c.group_ID) == str(enemy_id)), None)
            self.heading = pygame_gui.elements.UITextBox(
                text("heading", clan=str(enemy.name) if enemy else ""),
                ui_scale(pygame.Rect((10, 10), (330, -1))), object_id="#text_box_30_horizcenter", container=self)
            self.buttons = {}
            for i, plan in enumerate(PLANS):
                self.buttons[plan] = UISurfaceImageButton(
                    ui_scale(pygame.Rect((75, 60 + i * 40), (200, 30))), text(plan),
                    get_button_dict(ButtonStyles.SQUOVAL, (200, 30)), object_id="@buttonstyles_squoval",
                    container=self, tool_tip_text=text(f"{plan}_line"))
                if plan_for(enemy_id) == plan:
                    self.buttons[plan].disable()
            self.close_button = UISurfaceImageButton(
                ui_scale(pygame.Rect((125, 225), (100, 30))), "buttons.cancel",
                get_button_dict(ButtonStyles.SQUOVAL, (100, 30)), object_id="@buttonstyles_squoval", container=self)

        def process_event(self, event):
            super().process_event(event)
            if event.type == pygame_gui.UI_BUTTON_START_PRESS:
                for plan, button in self.buttons.items():
                    if event.ui_element == button:
                        set_plan(enemy_id, plan)
                        self.kill()
                        if on_done:
                            on_done()
                        return True
                if event.ui_element == self.close_button:
                    self.kill()
                    return True
            return False

    return WarPlansWindow()
