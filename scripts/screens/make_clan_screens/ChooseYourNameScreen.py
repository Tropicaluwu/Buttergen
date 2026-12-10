import pygame
import pygame_gui
from scripts.screens.make_clan_screens.MakeClanScreenBase import MakeClanScreenBase
from scripts.screens.enums import GameScreen
from scripts.game_structure import game

from scripts.game_structure.game import Switch, switch_get_value
from scripts.game_structure.game.switches import switch_set_value
from scripts.game_structure.screen_settings import MANAGER
from scripts.screens.enums import GameScreen
from scripts.ui.elements.image_button import UIImageButton
from scripts.ui.elements.modified_image import UIModifiedImage
from scripts.ui.elements.sprite_button import UISpriteButton
from scripts.ui.elements.surface_image_button import UISurfaceImageButton
from scripts.ui.generate_button import ButtonStyles, get_button_dict
from scripts.ui.icon import Icon
from scripts.ui.scale import ui_scale, ui_scale_dimensions
from scripts.ui.theme import get_text_box_theme
from scripts.cat.cats import Cat
from scripts.cat.names import Name
from scripts.ui.elements.dropdown import UIDropDown
from scripts import protag_start


class ChooseYourNameScreen(MakeClanScreenBase):
    path = "resources/images/pick_clan_screen"
    ui_images = {
        "screen_art": pygame.image.load(f"{path}/your_name_screen.png").convert_alpha(),
    }

    def __init__(self, name="custom_cat_screen"):
        super().__init__(name)
        self.prefixes = Name.names_dict.get("clan_prefixes", [])

    def screen_switches(self):
        super().screen_switches()

        # decorative image
        self.elements["background"] = UIModifiedImage(
            ui_scale(pygame.Rect((0, 0), (800, 700))),
            pygame.transform.scale(
                self.ui_images["screen_art"],
                ui_scale_dimensions((800, 700)),
            ),
            manager=MANAGER,
        )
        self.elements["background"].disable()

        self.elements["previous_step"].set_relative_position(
            ui_scale_dimensions((253, 500))
        )
        self.elements["next_step"].set_relative_position(ui_scale_dimensions((0, 500)))

        self.elements["your_cat_image"] = pygame_gui.elements.UIImage(
            ui_scale(pygame.Rect((0, -50), (160, 160))),
            pygame.transform.scale(
                self.clan_info.your_cat.sprite, ui_scale_dimensions((160, 160))
            ),
            starting_height=1,
            manager=MANAGER,
            anchors={"centerx": "centerx", "centery": "centery"},
        )

        # NAME
        self.elements["random_name"] = UISurfaceImageButton(
            ui_scale(pygame.Rect((285, 398), (34, 34))),
            Icon.DICE,
            get_button_dict(ButtonStyles.ICON, (34, 34)),
            object_id="@buttonstyles_icon",
            manager=MANAGER,
            sound_id="dice_roll",
        )

        self.elements["name_entry"] = pygame_gui.elements.UITextEntryLine(
            ui_scale(pygame.Rect((330, 400), (140, 29))),
            manager=MANAGER,
            initial_text=self.clan_info.your_cat.name.prefix,
        )
        self.elements["name_entry"].set_forbidden_characters("forbidden_file_path")
        self.elements["name_entry"].set_text_length_limit(15)

        self.elements["suffix"] = pygame_gui.elements.UITextBox(
            "kit",
            ui_scale(pygame.Rect((470, 400), (100, 29))),
            object_id=get_text_box_theme("#text_box_30"),
            manager=MANAGER,
        )

        # BUTTERGEN: the Start, how the player's cat came to the Clan (Clan cats only)
        self.start_kind = None
        if self.clan_info.your_cat.status.is_clancat:
            if switch_get_value(Switch.customise_new_life):
                self.start_kind = protag_start.RANDOM
            else:
                self.start_kind = self.clan_info.protag_start or protag_start.RANDOM
            texts = protag_start.texts()
            self.elements["start_text"] = pygame_gui.elements.UITextBox(
                texts["start_label"],
                ui_scale(pygame.Rect((240, 440), (85, 29))),
                object_id=get_text_box_theme("#text_box_30_horizright"),
                manager=MANAGER,
            )
            self.elements["start_dropdown"] = UIDropDown(
                pygame.Rect((330, 440), (220, 26)),
                parent_text=protag_start.label(self.start_kind),
                item_list=protag_start.labels(),
                manager=MANAGER,
                starting_height=3,
                child_trigger_close=True,
                parent_reflect_selection=True,
                disable_selection=True,
                starting_selection=[protag_start.label(self.start_kind)],
            )
            self.elements["start_note"] = pygame_gui.elements.UITextBox(
                texts["start_note"],
                ui_scale(pygame.Rect((200, 468), (400, 29))),
                object_id=get_text_box_theme("#text_box_26_horizcenter"),
                manager=MANAGER,
            )
            self.update_start_note()

    def update_start_note(self):
        if self.start_kind in protag_start.SECRET_KINDS:
            self.elements["start_note"].show()
        else:
            self.elements["start_note"].hide()

    def handle_event(self, event):
        if event.type == pygame_gui.UI_BUTTON_START_PRESS:
            if event.ui_element == self.elements["next_step"]:
                self.set_your_name()
                if switch_get_value(Switch.customise_new_life):
                    self.change_screen(GameScreen.MAKE_CLAN_CLAN_CREATED)
                else:
                    self.change_screen(GameScreen.MAKE_CLAN_CHOOSE_CAMP)
            if event.ui_element == self.elements["previous_step"]:
                self.change_screen(game.last_screen_forupdate)
            if event.ui_element == self.elements["random_name"]:
                self.elements["name_entry"].set_text(self.random_mc_name())
        return super().handle_event(event)

    def set_your_name(self):
        self.clan_info.your_cat.name.prefix = (
            self.elements["name_entry"].get_text().strip()
        )
        if self.start_kind:
            if switch_get_value(Switch.customise_new_life):
                protag_start.pick(self.start_kind)
            else:
                self.clan_info.protag_start = self.start_kind
        if switch_get_value(Switch.customise_new_life):
            game.clan.your_cat = self.clan_info.your_cat
            game.clan.your_cat.moons = -1
            # LG: the kits that weren't picked don't stay in the game
            self.remove_new_life_kits(keep=self.clan_info.your_cat)
            switch_set_value(Switch.possible_cats, [])

    def update_buttons(self):
        if self.elements["name_entry"].get_text().strip():
            self.elements["next_step"].enable()
        else:
            self.elements["next_step"].disable()

    def on_use(self):
        super().on_use()
        self.update_buttons()
        if self.start_kind and self.elements["start_dropdown"].selected_list:
            kind = protag_start.kind_of_label(self.elements["start_dropdown"].selected_list[0])
            if kind != self.start_kind:
                self.start_kind = kind
                self.update_start_note()

    def exit_screen(self):
        super().exit_screen()
