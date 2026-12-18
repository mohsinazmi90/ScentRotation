from kivy.config import Config

# Disable mouse-based multitouch simulation (red dots on right-click).
Config.set("input", "mouse", "mouse,disable_multitouch")

from kivy.app import App
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.properties import ObjectProperty
from kivy.uix.dropdown import DropDown
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.behaviors import FocusBehavior
from datetime import date
import random
import csv
import sqlite3
import math

class SelectableLabel(TextInput):
    """Read-only display text with native selection, copy and wrapping."""

    def __init__(self, **kwargs):
        vertical = kwargs.pop("valign", "middle")
        kwargs.setdefault("readonly", True)
        kwargs.setdefault("write_tab", False)
        kwargs.setdefault("multiline", True)
        kwargs.setdefault("do_wrap", True)
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_active", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("foreground_color", (1, 1, 1, 1))
        kwargs.setdefault("cursor_color", (0, 0, 0, 0))
        kwargs.setdefault("padding", (6, 6))
        super().__init__(**kwargs)
        self._vertical = vertical
        self.bind(size=self._center_text, minimum_height=self._center_text)
        self._center_text()

    def _center_text(self, *args):
        if self._vertical == "top":
            return
        left, top, right, bottom = self.padding
        content_height = self.minimum_height - top - bottom
        gap = max(4, (self.height - content_height) / 2)
        if abs(top - gap) > 1 or abs(bottom - gap) > 1:
            self.padding = [left, gap, right, gap]

    def keyboard_on_key_down(self, window, keycode, text, modifiers):
        if keycode[1] == "c" and bool(set(modifiers) & {"meta", "ctrl", "super", "cmd"}):
            if self.selection_text:
                Clipboard.copy(self.selection_text)
            return True
        if keycode[1] == "a" and bool(set(modifiers) & {"meta", "ctrl", "super", "cmd"}):
            self.select_all()
            return True
        return super().keyboard_on_key_down(window, keycode, text, modifiers)


class KeyboardButtonBehavior(FocusBehavior):
    """A click activates the button; a drag selects its displayed text."""

    def __init__(self, **kwargs):
        self._select_start = 0
        self._select_end = 0
        self._selection_touch = None
        self._dragged = False
        super().__init__(**kwargs)
        with self.canvas.after:
            self._selection_color = Color(0.25, 0.55, 1, 0.42)
            self._selection_rect = Rectangle(pos=self.pos, size=(0, 0))
        self.bind(pos=self._draw_selection, size=self._draw_selection,
                  texture_size=self._draw_selection, text=self._clear_selection)

    def on_focus(self, instance, value):
        self.background_color = (0.4, 0.7, 1, 1) if value else (1, 1, 1, 1)
        if not value:
            self._clear_selection()

    def _clear_selection(self, *args):
        self._select_start = self._select_end = 0
        self._draw_selection()

    def _text_geometry(self):
        # All button captions in this app are single-line, centered labels.
        measure = CoreLabel(font_name=self.font_name, font_size=self.font_size,
                            bold=self.bold, italic=self.italic)
        widths = [0] + [measure.get_extents(self.text[:i])[0]
                        for i in range(1, len(self.text) + 1)]
        height = measure.get_extents(self.text or " ")[1]
        return self.center_x - widths[-1] / 2, widths, height

    def _character_at(self, x):
        left, widths, height = self._text_geometry()
        return min(range(len(widths)), key=lambda i: abs(left + widths[i] - x))

    def _draw_selection(self, *args):
        if not hasattr(self, "_selection_rect"):
            return
        a, b = sorted((self._select_start, self._select_end))
        if a == b:
            self._selection_rect.size = (0, 0)
            return
        left, widths, height = self._text_geometry()
        a, b = min(a, len(widths)-1), min(b, len(widths)-1)
        x1 = max(self.x, left + widths[a])
        x2 = min(self.right, left + widths[b])
        self._selection_rect.pos = (x1, self.center_y - height / 2)
        self._selection_rect.size = (max(0, x2-x1), height)

    def on_touch_down(self, touch):
        if self.disabled or not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        if getattr(touch, "is_mouse_scrolling", False):
            return False
        if getattr(touch, "button", "left") not in ("left", None):
            return False
        if self._selection_touch is not None:
            return True
        self.focus = True
        FocusBehavior.ignored_touch.append(touch)
        self._selection_touch = touch.uid
        self._touch_start = touch.pos
        self._dragged = False
        self._select_start = self._select_end = self._character_at(touch.x)
        self._draw_selection()
        touch.grab(self)
        return True

    def on_touch_move(self, touch):
        if touch.uid != self._selection_touch:
            return super().on_touch_move(touch)
        if touch.grab_current is not self:
            return True
        x, y = self._touch_start
        if abs(touch.x-x) >= dp(4) or abs(touch.y-y) >= dp(4):
            self._dragged = True
        if self._dragged:
            self._select_end = self._character_at(touch.x)
            self._draw_selection()
        return True

    def on_touch_up(self, touch):
        if touch.uid != self._selection_touch:
            return super().on_touch_up(touch)
        if touch.grab_current is not self:
            return True
        touch.ungrab(self)
        self._selection_touch = None
        x, y = self._touch_start
        dragged = self._dragged or abs(touch.x-x) >= dp(4) or abs(touch.y-y) >= dp(4)
        if dragged:
            self._select_end = self._character_at(touch.x)
            self._draw_selection()
        elif self.collide_point(*touch.pos) and not self.disabled:
            self._clear_selection()
            self._activate()
        return True

    def _activate(self):
        self.trigger_action(duration=0)

    def keyboard_on_key_down(self, window, keycode, text, modifiers):
        key = keycode[1]
        if key == "c" and bool(set(modifiers) & {"meta", "ctrl", "super", "cmd"}):
            a, b = sorted((self._select_start, self._select_end))
            if a != b:
                Clipboard.copy(self.text[a:b])
            return True
        if key == "a" and bool(set(modifiers) & {"meta", "ctrl", "super", "cmd"}):
            self._select_start, self._select_end = 0, len(self.text)
            self._draw_selection()
            return True
        if key in ("enter", "numpadenter", "spacebar", "space"):
            self._clear_selection()
            if not self.disabled:
                self._activate()
            return True
        return super().keyboard_on_key_down(window, keycode, text, modifiers)


class FocusButton(KeyboardButtonBehavior, Button):
    pass


class FocusToggleButton(KeyboardButtonBehavior, ToggleButton):
    pass


class FocusTab(KeyboardButtonBehavior, TabbedPanelItem):
    def _activate(self):
        if self.state != "down":
            super()._activate()


class FocusSpinnerOption(KeyboardButtonBehavior, SpinnerOption):
    pass


class SelectableDropDown(DropDown):
    def __init__(self, **kwargs):
        kwargs.setdefault("scroll_type", ["bars"])
        super().__init__(**kwargs)


class FocusSpinner(KeyboardButtonBehavior, Spinner):
    option_cls = ObjectProperty(FocusSpinnerOption)
    dropdown_cls = ObjectProperty(SelectableDropDown)


class FocusPopup(Popup):
    # Use the order widgets were added to the form, not Kivy's reversed children list.
    def getFocusWidgets(self):
        def collect(widget):
            widgets = []
            if isinstance(widget, FocusBehavior) and widget.is_focusable and not widget.disabled:
                widgets.append(widget)
            for child in reversed(widget.children):
                widgets.extend(collect(child))
            return widgets

        widgets = collect(self.content) if self.content is not None else []
        title_widget = getattr(self, "_selectable_title", None)
        if title_widget is not None and title_widget not in widgets:
            widgets.append(title_widget)
        return widgets

    def on_pre_open(self):
        super().on_pre_open()

        # Clear focus from the screen or parent popup before opening this one.
        for root in Window.children[:]:
            for widget in root.walk(restrict=True):
                if isinstance(widget, FocusBehavior) and widget.focus:
                    widget.focus = False

        # Replace the stock title label, keeping its position in the popup.
        if not hasattr(self, "_selectable_title"):
            for widget in list(self.walk(restrict=True)):
                if type(widget) is Label and widget.text == self.title and widget.parent:
                    parent = widget.parent
                    index = parent.children.index(widget)
                    title = SelectableLabel(
                        text=self.title, font_size=widget.font_size,
                        font_name=widget.font_name, size_hint=(1, None),
                        height=dp(40), halign=self.title_align, valign="top",
                        foreground_color=widget.color, padding=(dp(6), dp(8)),
                        multiline=True, do_wrap=True
                    )
                    # Reserve enough height for the font and padding, including
                    # additional lines when a long fragrance title wraps.
                    def resize_title(instance, minimum_height):
                        instance.height = max(dp(40), minimum_height)

                    title.bind(minimum_height=resize_title)
                    resize_title(title, title.minimum_height)
                    parent.remove_widget(widget)
                    parent.add_widget(title, index=index)
                    self.bind(title=title.setter("text"))
                    self._selectable_title = title
                    break

        # Keep Tab and Shift+Tab inside this popup.
        widgets = self.getFocusWidgets()
        for index, widget in enumerate(widgets):
            widget.focus_next = widgets[(index + 1) % len(widgets)]

        Window.bind(on_key_down=self.focusFirstWidget)

    def focusFirstWidget(self, window, key, scancode, codepoint, modifiers):
        # Only the topmost popup handles the first Tab.
        if not Window.children or Window.children[0] is not self:
            return False

        if key != 9:
            return False

        widgets = self.getFocusWidgets()
        if not widgets or any(widget.focus for widget in widgets):
            return False

        # No field is selected yet: Tab starts at the first field.
        if "shift" in modifiers:
            widgets[-1].focus = True
        else:
            widgets[0].focus = True
        return True

    def on_dismiss(self):
        Window.unbind(on_key_down=self.focusFirstWidget)
        for widget in self.getFocusWidgets():
            widget.focus = False
        return super().on_dismiss()


class ScentRotation(App):
    def build(self):
        self.createDatabase()
        # self.importCSV()
        collectionScroll = ScrollView(size_hint=(1,0.8), scroll_wheel_distance=100, scroll_type=["bars"], do_scroll_x=False)

        historyScroll = ScrollView(
            scroll_wheel_distance=100,
            scroll_type=["bars"],
            do_scroll_x=False
        )

        wishlistScroll = ScrollView(
            scroll_wheel_distance=100,
            scroll_type=["bars"],
            do_scroll_x=False
        )

        self.wishlistList = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=5
        )

        self.wishlistList.bind(
            minimum_height=self.wishlistList.setter("height")
        )

        wishlistScroll.add_widget(self.wishlistList)

        self.historyList = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=5
        )

        self.historyList.bind(
            minimum_height=self.historyList.setter("height")
        )

        historyScroll.add_widget(self.historyList)

        self.fragranceList = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=5
        )

        self.fragranceList.bind(
            minimum_height=self.fragranceList.setter("height")
        )

        layout = BoxLayout(
            orientation="vertical",
            padding=50,
            spacing=10
        )

        collectionLayout = BoxLayout(
            orientation="vertical",
            padding=50,
            spacing=10,
        )

        historyLayout = BoxLayout(
            orientation="vertical",
            padding=50,
            spacing=10
        )

        statisticsLayout = BoxLayout(
            orientation="vertical",
            padding=50,
            spacing=10
        )

        wishlistLayout = BoxLayout(
            orientation="vertical",
            padding=50,
            spacing=10
        )

        statisticsScroll = ScrollView(
            scroll_type=["bars"], do_scroll_x=False, scroll_wheel_distance=100
        )
        self.statisticsLabel = SelectableLabel(
            text="", halign="left", valign="top", size_hint_y=None,
            padding=(10, 10), background_color=(0.18, 0.18, 0.18, 1)
        )
        self.statisticsLabel.bind(minimum_height=self.statisticsLabel.setter("height"))
        statisticsScroll.add_widget(self.statisticsLabel)

        tabs = TabbedPanel(do_default_tab=False)
        todayTab = FocusTab(text="Today")
        collectionTab = FocusTab(text="Collection")
        historyTab = FocusTab(text="History")

        statisticsTab = FocusTab(text="Statistics")
        wishlistTab = FocusTab(text="Wishlist")

        self.label = SelectableLabel(
            text="---Today's Fragrances---\n",
            size_hint=(1,0.8)
       )

        self.todayFragranceList = BoxLayout(
            orientation="vertical",
            spacing=10,
            size_hint_y=None,
            height=130
        )

        self.remainingLabel = SelectableLabel(
            text=f"Selections remaining: {max(0, 2 - self.getDailySelectionCount())}",
            size_hint=(1, None),
            height=dp(44),
            multiline=False,
            padding=(dp(6), dp(6))
        )

        self.refreshTodayFragrances()
        self.occasionSpinner = FocusSpinner(
            text="Any Occasion",
            size_hint_y=None,
            height=50
        )

        occasionNames = ["Any Occasion"]

        for occasion in self.getOccasions():
            occasionNames.append(occasion[1])

        self.occasionSpinner.values = occasionNames

        pickButton = FocusButton(
            text="Pick a Fragrance",
            size_hint_y=None,
            height=100
        )

        addButton = FocusButton(
            text="Add Fragrance",
            size_hint=(1,0.2)
        )

        addWishlistButton = FocusButton(
            text="Add to Wishlist",
            size_hint_y=None,
            height=60
        )

        self.collectionLabel = SelectableLabel(text="", size_hint=(1,None))
        collectionScroll.add_widget(self.fragranceList)

        self.searchInput = TextInput(
            hint_text="Search fragrances...",
            multiline=False,
            size_hint=(1, 0.08),
            write_tab=False
        )

        self.collectionOccasionSpinner = FocusSpinner(
            text="Any Occasion",
            size_hint_y=None,
            height=50
        )

        self.collectionOccasionSpinner.values = occasionNames

        self.searchInput.bind(text=self.searchFragrance)
        self.collectionOccasionSpinner.bind(text=self.searchFragrance)

        collectionLayout.add_widget(self.searchInput)
        collectionLayout.add_widget(self.collectionOccasionSpinner)
        collectionLayout.add_widget(collectionScroll)
        collectionLayout.add_widget(addButton)

        pickButton.bind(on_press=self.pickFragrance)
        addButton.bind(on_press=self.addFragrance)
        addWishlistButton.bind(on_press=self.addToWishlist)

        layout.add_widget(self.label)
        layout.add_widget(BoxLayout())
        layout.add_widget(self.todayFragranceList)
        layout.add_widget(BoxLayout())
        layout.add_widget(self.occasionSpinner)
        layout.add_widget(pickButton)
        layout.add_widget(self.remainingLabel)

        tabs.add_widget(todayTab)
        tabs.add_widget(collectionTab)
        tabs.add_widget(historyTab)
        tabs.add_widget(statisticsTab)
        tabs.add_widget(wishlistTab)

        todayTab.add_widget(layout)
        collectionTab.add_widget((collectionLayout))
        historyLayout.add_widget(historyScroll)
        historyTab.add_widget(historyLayout)
        statisticsLayout.add_widget(statisticsScroll)
        statisticsTab.add_widget(statisticsLayout)
        wishlistTab.add_widget(wishlistLayout)
        self.wishlistSearchInput = TextInput(
            hint_text="Search wishlist...",
            multiline=False,
            size_hint=(1, 0.08),
            write_tab=False
        )
        self.wishlistSearchInput.bind(text=self.searchWishlist)
        wishlistLayout.add_widget(self.wishlistSearchInput)
        wishlistLayout.add_widget(wishlistScroll)
        wishlistLayout.add_widget(addWishlistButton)

        self.refreshCollection()
        self.refreshHistory()
        self.refreshStatistics()
        self.refreshWishlist()

        # Tab captions live inside Kivy's internal scrolling strip.
        def enableTabSelection(*args):
            for widget in tabs.walk(restrict=True):
                if isinstance(widget, ScrollView):
                    widget.scroll_type = ["bars"]
        enableTabSelection()
        Clock.schedule_once(enableTabSelection, 0)
        return tabs

    def pickFragrance(self, instance):
        count = self.getDailySelectionCount()
        if count >= 2:
            self.showError("Daily selection limit reached")
            return

        today = str(date.today())
        fragrances = self.getFragrance()
        selections = self.getTodaysSelection()
        rotationIDs = self.getRotationCycle()
        selectedOccasion = self.occasionSpinner.text

        selectedOccasionID = None

        for occasion in self.getOccasions():
            if occasion[1] == selectedOccasion:
                selectedOccasionID = occasion[0]
                break

        if selectedOccasionID is not None:
            filteredFragrances = []

            for fragrance in fragrances:
                if selectedOccasionID in self.getFragranceOccasions(fragrance[0]):
                    filteredFragrances.append(fragrance)

            fragrances = filteredFragrances

        selectedIDs = []

        for selection in selections:
            selectedIDs.append(selection[2])

        availableFragrances = []

        for fragrance in fragrances:
            if fragrance[0] not in selectedIDs and fragrance[0] not in rotationIDs:
                availableFragrances.append(fragrance)

        if not availableFragrances:
            if selectedOccasionID is None:
                if len(fragrances) > len(selectedIDs):
                    self.resetRotationCycle()

            for fragrance in fragrances:
                if fragrance[0] not in selectedIDs:
                    availableFragrances.append(fragrance)

        if not availableFragrances:
            self.showError("No fragrances available for selection")
            return

        rand = random.choice(availableFragrances)
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO dailySelection (date, fragranceID)
            VALUES (?, ?) 
        """, (today, rand[0])
        )

        cursor.execute("""
            INSERT OR IGNORE INTO rotationCycle (fragranceID)
            VALUES (?)
        """, (rand[0],))

        connection.commit()
        connection.close()
        self.refreshTodayFragrances()
        self.refreshHistory()
        self.refreshStatistics()
        self.remainingLabel.text = f"Selections remaining: {max(0, 2 - self.getDailySelectionCount())}"

    def getTodaysSelection(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()
        today = str(date.today())
        cursor.execute("""
            SELECT * FROM dailySelection
            WHERE date = ? 
            ORDER BY id ASC
        """, (today,)
         )

        fragrance = cursor.fetchall()
        connection.close()
        return fragrance

    def getWearHistory(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT * FROM dailySelection
            ORDER BY date DESC, id DESC
        """)

        history = cursor.fetchall()
        connection.close()
        return history

    def getRotationCycle(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT fragranceID FROM rotationCycle
        """)

        fragrances = cursor.fetchall()
        connection.close()

        selectedIDs = []

        for fragrance in fragrances:
            selectedIDs.append(fragrance[0])


        return selectedIDs

    def getOccasions(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("SELECT * FROM occasions ORDER BY name ASC")

        occasions = cursor.fetchall()
        connection.close()

        return occasions

    def getFragranceOccasions(self, fragranceID):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT occasionID FROM fragranceOccasions
            WHERE fragranceID = ?
        """, (fragranceID,))

        occasions = cursor.fetchall()
        connection.close()

        occasionIDs = []

        for occasion in occasions:
            occasionIDs.append(occasion[0])

        return occasionIDs

    def resetRotationCycle(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("DELETE FROM rotationCycle")

        connection.commit()
        connection.close()

    def addFragrance(self, instance):
        formLayout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10
        )
        buttonLayout = BoxLayout(
            orientation="horizontal",
            padding=1,
            spacing=10,
        )
        self.popup = FocusPopup(
            title="Add Fragrance",
            size_hint=(0.8,0.85)
        )
        self.brandInput = TextInput(
            hint_text="Enter Fragrance Brand",
            multiline=False,
            write_tab=False
        )
        self.nameInput = TextInput(
            hint_text="Enter Fragrance Name",
            multiline=False,
            write_tab=False
        )
        self.pricePaid = TextInput(
            hint_text="Enter Price Paid (OMR)",
            multiline=False,
            input_filter="float",
            write_tab=False
        )
        self.similarTo = TextInput(
            hint_text="Similar To (Optional)",
            multiline=False,
            write_tab=False
        )
        self.fragranceNotes = TextInput(
            hint_text="Which Notes Are In The Fragrance",
            multiline=True,
            write_tab=False
        )

        occasionButton = FocusButton(text="Select Occasions (0 selected)")
        self.selectedOccasionIDs = []
        occasionButton.bind(on_press=self.selectOccasions)
        saveButton = FocusButton(text="Save Fragrance")
        cancelButton = FocusButton(text="Cancel")
        cancelButton.bind(on_press=self.popup.dismiss)

        formLayout.add_widget(self.brandInput)
        formLayout.add_widget(self.nameInput)
        formLayout.add_widget(self.pricePaid)
        formLayout.add_widget(self.similarTo)
        formLayout.add_widget(self.fragranceNotes)
        formLayout.add_widget(occasionButton)
        buttonLayout.add_widget(saveButton)
        buttonLayout.add_widget(cancelButton)
        formLayout.add_widget(buttonLayout)
        saveButton.bind(on_press=self.saveFragrance)

        self.popup.content=formLayout
        self.popup.open()

    def addToWishlist(self, instance):
        formLayout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10
        )

        self.popup = FocusPopup(
            title="Add to Wishlist",
            size_hint=(0.8, 0.6)
        )

        self.wishlistBrandInput = TextInput(
            hint_text="Enter Fragrance Brand",
            multiline=False,
            write_tab=False
        )

        self.wishlistNameInput = TextInput(
            hint_text="Enter Fragrance Name",
            multiline=False,
            write_tab=False
        )

        self.wishlistExpectedPrice = TextInput(
            hint_text="Enter Expected Price (OMR)",
            multiline=False,
            input_filter="float",
            write_tab=False
        )

        self.wishlistFragranceNotesInput = TextInput(
            hint_text="Enter Fragrance Notes",
            multiline=True,
            write_tab=False
        )

        buttonLayout = BoxLayout(
            orientation="horizontal",
            spacing=10
        )

        saveButton = FocusButton(text="Save to Wishlist")
        cancelButton = FocusButton(text="Cancel")

        cancelButton.bind(on_press=self.popup.dismiss)
        saveButton.bind(on_press=self.saveWishlist)
        formLayout.add_widget(self.wishlistBrandInput)
        formLayout.add_widget(self.wishlistNameInput)
        formLayout.add_widget(self.wishlistExpectedPrice)
        formLayout.add_widget(self.wishlistFragranceNotesInput)

        buttonLayout.add_widget(saveButton)
        buttonLayout.add_widget(cancelButton)
        formLayout.add_widget(buttonLayout)

        self.popup.content = formLayout
        self.popup.open()

    def editWishlist(self, wishlistID):
        fragrance = self.getWishlistById(wishlistID)

        self.popup = FocusPopup(
            title="Edit Wishlist Fragrance",
            size_hint=(0.8, 0.6)
        )

        formLayout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10
        )

        self.wishlistBrandInput = TextInput(
            text=fragrance[1],
            hint_text="Enter Fragrance Brand",
            multiline=False,
            write_tab=False
        )

        self.wishlistNameInput = TextInput(
            text=fragrance[2],
            hint_text="Enter Fragrance Name",
            multiline=False,
            write_tab=False
        )

        self.wishlistExpectedPrice = TextInput(
            text=f"{fragrance[3]:.2f}" if fragrance[3] is not None else "",
            hint_text="Enter Expected Price (OMR)",
            multiline=False,
            input_filter="float",
            write_tab=False
        )

        self.wishlistFragranceNotesInput = TextInput(
            text=fragrance[5] or "",
            hint_text="Enter Fragrance Notes",
            multiline=True,
            write_tab=False
        )

        buttonLayout = BoxLayout(
            orientation="horizontal",
            spacing=10
        )

        saveButton = FocusButton(text="Save Changes")
        saveButton.bind(
            on_press=lambda instance: self.updateWishlist(wishlistID)
        )
        cancelButton = FocusButton(text="Cancel")

        cancelButton.bind(on_press=self.popup.dismiss)

        formLayout.add_widget(self.wishlistBrandInput)
        formLayout.add_widget(self.wishlistNameInput)
        formLayout.add_widget(self.wishlistExpectedPrice)
        formLayout.add_widget(self.wishlistFragranceNotesInput)

        buttonLayout.add_widget(saveButton)
        buttonLayout.add_widget(cancelButton)

        formLayout.add_widget(buttonLayout)

        self.popup.content = formLayout
        self.popup.open()

    def updateWishlist(self, wishlistID):
        brand = self.wishlistBrandInput.text.strip().title()
        name = self.wishlistNameInput.text.strip().title()

        if brand == "":
            self.showError("Brand is required")
            return

        if name == "":
            self.showError("Name is required")
            return

        if self.wishlistExists(brand, name, wishlistID):
            self.showError("Fragrance already exists in Wishlist")
            return

        try:
            price = self.parseOptionalPrice(self.wishlistExpectedPrice.text)
        except ValueError:
            self.showError("Enter a valid price (0 or greater), or leave it empty")
            return

        notes = self.wishlistFragranceNotesInput.text.strip()

        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE wishlist
            SET brand = ?,
                name = ?,
                expectedPrice = ?,
                notes = ?
            WHERE id = ?
        """, (brand, name, price, notes, wishlistID))

        connection.commit()
        connection.close()

        self.refreshWishlist()
        self.popup.dismiss()

    def moveToCollection(self, wishlistID):
        fragrance = self.getWishlistById(wishlistID)

        if self.fragranceExists(fragrance[1], fragrance[2]):
            self.showError("Fragrance already exists in Collection")
            return

        self.popup = FocusPopup(
            title="Move to Collection",
            size_hint=(0.6, 0.3)
        )

        popupLayout = BoxLayout(
            orientation="vertical",
            padding=15,
            spacing=10
        )

        message = SelectableLabel(
            text=f"Move this fragrance to Collection?\n\n"
                 f"{fragrance[1]} - {fragrance[2]}",
            halign="center",
            valign="middle"
        )

        buttonLayout = BoxLayout(
            orientation="horizontal",
            spacing=10
        )

        yesButton = FocusButton(text="Yes")
        noButton = FocusButton(text="No")

        yesButton.bind(
            on_press=lambda instance: self.saveMovedFragrance(wishlistID)
        )

        noButton.bind(on_press=self.popup.dismiss)

        buttonLayout.add_widget(yesButton)
        buttonLayout.add_widget(noButton)

        popupLayout.add_widget(message)
        popupLayout.add_widget(buttonLayout)

        self.popup.content = popupLayout
        self.popup.open()

    def saveMovedFragrance(self, wishlistID):
        fragrance = self.getWishlistById(wishlistID)

        brand = fragrance[1]
        name = fragrance[2]
        notes = fragrance[5]

        if self.fragranceExists(brand, name):
            self.showError("Fragrance already exists in Collection")
            return

        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO fragrances (brand, name, price, similarTo, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (brand, name, None, "", notes))

        cursor.execute("""
            DELETE FROM wishlist
            WHERE id = ?
        """, (wishlistID,))

        connection.commit()
        connection.close()

        self.refreshCollection()
        self.refreshWishlist()
        self.refreshStatistics()
        self.popup.dismiss()

    def saveWishlist(self, instance):
        brand = self.wishlistBrandInput.text.strip().title()
        name = self.wishlistNameInput.text.strip().title()

        if brand == "":
            self.showError("Brand is required")
            return

        if name == "":
            self.showError("Fragrance name is required")
            return

        if self.wishlistExists(brand, name):
            self.showError("Fragrance already exists in Wishlist")
            return

        try:
            expectedPrice = self.parseOptionalPrice(self.wishlistExpectedPrice.text)
        except ValueError:
            self.showError("Enter a valid price (0 or greater), or leave it empty")
            return

        notes = self.wishlistFragranceNotesInput.text.strip()

        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO wishlist (brand, name, expectedPrice, dateAdded, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (
            brand,
            name,
            expectedPrice,
            str(date.today()),
            notes
        ))

        connection.commit()
        connection.close()

        self.popup.dismiss()
        self.refreshWishlist()

    def selectOccasions(self, instance):
        occasionPopup = FocusPopup(
            title="Select Occasions",
            size_hint=(0.5, 0.6)
        )

        occasionLayout = BoxLayout(
            orientation="vertical",
            spacing=10,
            padding=15
        )

        self.occasionCheckboxes = {}
        occasions = self.getOccasions()

        for occasion in occasions:
            occasionToggle = FocusToggleButton(
                text=occasion[1],
                state="down" if occasion[0] in self.selectedOccasionIDs else "normal"
            )

            occasionLayout.add_widget(occasionToggle)

            self.occasionCheckboxes[occasion[0]] = occasionToggle

        buttonLayout = BoxLayout(
            orientation="horizontal",
            spacing=10
        )

        doneButton = FocusButton(text="Done")
        doneButton.bind(
            on_press=lambda button: self.confirmOccasions(occasionPopup, instance)
        )
        cancelButton = FocusButton(text="Cancel")
        cancelButton.bind(on_press=occasionPopup.dismiss)

        buttonLayout.add_widget(doneButton)
        buttonLayout.add_widget(cancelButton)

        occasionLayout.add_widget(buttonLayout)
        occasionPopup.content = occasionLayout
        occasionPopup.open()

    def confirmOccasions(self, occasionPopup, occasionButton):
        self.selectedOccasionIDs = []

        for occasionID, checkbox in self.occasionCheckboxes.items():
            if checkbox.state == "down":
                self.selectedOccasionIDs.append(occasionID)

        occasionButton.text = f"Select Occasions ({len(self.selectedOccasionIDs)} selected)"
        occasionPopup.dismiss()

    def createDatabase(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fragrances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand TEXT NOT NULL,
                name TEXT NOT NULL,
                price REAL,
                similarTo TEXT,
                notes TEXT
            )
        """)

        # Rename the old column without losing existing fragrance data.
        cursor.execute("PRAGMA table_info(fragrances)")
        columns = [column[1] for column in cursor.fetchall()]

        if "dupeOf" in columns and "similarTo" not in columns:
            cursor.execute("ALTER TABLE fragrances RENAME COLUMN dupeOf TO similarTo")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS dailySelection (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT,
                fragranceID INTEGER
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS rotationCycle (
                fragranceID INTEGER PRIMARY KEY
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS occasions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fragranceOccasions (
                fragranceID INTEGER,
                occasionID INTEGER,
                PRIMARY KEY (fragranceID, occasionID)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS wishlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand TEXT NOT NULL,
                name TEXT NOT NULL,
                expectedPrice REAL,
                dateAdded TEXT,
                notes TEXT
            )
        """)

        defaultOccasions = [
            "Office",
            "Gym",
            "Casual",
            "Formal",
            "Date Night",
            "Special Events"
        ]

        for occasion in defaultOccasions:
            cursor.execute("""
                INSERT OR IGNORE INTO occasions (name)
                VALUES (?)
            """, (occasion,))

        connection.commit()
        connection.close()

    def parseOptionalPrice(self, text):
        text = text.strip()
        if not text:
            return None

        price = float(text)
        if not math.isfinite(price) or price < 0:
            raise ValueError("Price must be a finite, non-negative number")

        return price

    def saveFragrance(self, instance):
        if self.brandInput.text.strip() == "":
            self.showError("Brand is required")
            return
        if self.nameInput.text.strip() == "":
            self.showError("Name is required")
            return

        try:
            price = self.parseOptionalPrice(self.pricePaid.text)
        except ValueError:
            self.showError("Enter a valid price (0 or greater), or leave it empty")
            return

        if self.fragranceExists(
                self.brandInput.text.strip().title(),
                self.nameInput.text.strip().title()
        ):
            self.showError("Fragrance already exists")
            return

        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO fragrances(brand, name, price, similarTo, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (
            self.brandInput.text.strip().title(),
            self.nameInput.text.strip().title(),
            price,
            self.similarTo.text.strip().title(),
            self.fragranceNotes.text.strip().title()
        ))

        fragranceID = cursor.lastrowid
        for occasionID in self.selectedOccasionIDs:
            cursor.execute("""
                INSERT INTO fragranceOccasions (fragranceID, occasionID)
                VALUES (?, ?)
            """, (fragranceID, occasionID))

        connection.commit()
        connection.close()
        self.refreshCollection()
        self.refreshStatistics()
        self.popup.dismiss()

    def getFragrance(self, search=""):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
                    SELECT * FROM fragrances
                    WHERE brand LIKE ? OR name LIKE ?
                    ORDER BY brand ASC, name ASC
                """, (f"%{search}%", f"%{search}%"))

        fragrances = cursor.fetchall()
        connection.close()
        return fragrances

    def getWishlist(self, search=""):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT * FROM wishlist
            WHERE brand LIKE ? OR name LIKE ?
            ORDER BY brand ASC, name ASC
        """, (f"%{search}%", f"%{search}%"))

        fragrances = cursor.fetchall()
        connection.close()
        return fragrances

    def getCollectionStatistics(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*), SUM(price), AVG(price),
                   MIN(price), MAX(price), COUNT(price)
            FROM fragrances
        """)

        statistics = cursor.fetchone()
        connection.close()
        return statistics

    def getMostExpensiveFragrance(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT brand, name, price
            FROM fragrances
            WHERE price = (SELECT MAX(price) FROM fragrances)
            ORDER BY brand ASC, name ASC
        """)

        fragrances = cursor.fetchall()
        connection.close()
        return fragrances

    def getLeastExpensiveFragrance(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT brand, name, price
            FROM fragrances
            WHERE price = (SELECT MIN(price) FROM fragrances)
            ORDER BY brand ASC, name ASC
        """)

        fragrances = cursor.fetchall()
        connection.close()
        return fragrances

    def getSelectionStatistics(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*), COUNT(DISTINCT fragranceID)
            FROM dailySelection
        """)

        statistics = cursor.fetchone()
        connection.close()
        return statistics

    def getNeverSelectedCount(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*)
            FROM fragrances
            WHERE NOT EXISTS (
                SELECT 1
                FROM dailySelection
                WHERE dailySelection.fragranceID = fragrances.id
            )
        """)

        count = cursor.fetchone()[0]
        connection.close()
        return count

    def getMostSelectedFragrances(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT fragrances.brand, fragrances.name, COUNT(dailySelection.id)
            FROM fragrances
            JOIN dailySelection ON fragrances.id = dailySelection.fragranceID
            GROUP BY fragrances.id
            ORDER BY COUNT(dailySelection.id) DESC
        """)

        fragrances = cursor.fetchall()
        connection.close()

        if not fragrances:
            return []

        highestCount = fragrances[0][2]

        mostSelected = []

        for fragrance in fragrances:
            if fragrance[2] == highestCount:
                mostSelected.append(fragrance)

        return mostSelected

    def getLeastSelectedFragrances(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT fragrances.brand, fragrances.name, COUNT(dailySelection.id)
            FROM fragrances
            JOIN dailySelection ON fragrances.id = dailySelection.fragranceID
            GROUP BY fragrances.id
            ORDER BY COUNT(dailySelection.id) ASC
        """)

        fragrances = cursor.fetchall()
        connection.close()

        if not fragrances:
            return []

        lowestCount = fragrances[0][2]

        leastSelected = []

        for fragrance in fragrances:
            if fragrance[2] == lowestCount:
                leastSelected.append(fragrance)

        return leastSelected

    def refreshStatistics(self):
        statistics = self.getCollectionStatistics()

        selectionStatistics = self.getSelectionStatistics()

        totalSelections = selectionStatistics[0]
        uniqueSelections = selectionStatistics[1]

        neverSelected = self.getNeverSelectedCount()
        mostExpensive = self.getMostExpensiveFragrance()
        leastExpensive = self.getLeastExpensiveFragrance()
        mostSelected = self.getMostSelectedFragrances()
        leastSelected = self.getLeastSelectedFragrances()

        totalFragrances = statistics[0]
        totalCost = statistics[1]
        averagePrice = statistics[2]
        lowestPrice = statistics[3]
        highestPrice = statistics[4]
        recordedPrices = statistics[5]
        missingPrices = totalFragrances - recordedPrices

        totalCostText = f"{totalCost:.2f} OMR" if totalCost is not None else "Not available"
        averagePriceText = f"{averagePrice:.2f} OMR" if averagePrice is not None else "Not available"
        lowestPriceText = f"{lowestPrice:.2f} OMR" if lowestPrice is not None else "Not available"
        highestPriceText = f"{highestPrice:.2f} OMR" if highestPrice is not None else "Not available"

        mostExpensiveNames = []

        for fragrance in mostExpensive:
            mostExpensiveNames.append(f"{fragrance[0]} - {fragrance[1]}")

        mostExpensiveText = ", ".join(mostExpensiveNames) if mostExpensiveNames else "Not available"

        leastExpensiveNames = []

        for fragrance in leastExpensive:
            leastExpensiveNames.append(f"{fragrance[0]} - {fragrance[1]}")

        leastExpensiveText = ", ".join(leastExpensiveNames) if leastExpensiveNames else "Not available"

        mostSelectedNames = []
        for fragrance in mostSelected:
            mostSelectedNames.append(
                f"{fragrance[0]} - {fragrance[1]} ({fragrance[2]} selections)"
            )
        mostSelectedText = ", ".join(mostSelectedNames) if mostSelectedNames else "Not available"

        leastSelectedNames = []
        for fragrance in leastSelected:
            leastSelectedNames.append(
                f"{fragrance[0]} - {fragrance[1]} ({fragrance[2]} selections)"
            )
        leastSelectedText = ", ".join(leastSelectedNames) if leastSelectedNames else "Not available"



        self.statisticsLabel.text = (
            f"Total Fragrances: {totalFragrances}\n"
            f"Fragrances with Prices: {recordedPrices}\n"
            f"Fragrances without Prices: {missingPrices}\n"
            f"Total Recorded Cost: {totalCostText}\n"
            f"Average Recorded Price: {averagePriceText}\n"
            f"Lowest Recorded Price: {lowestPriceText}\n"
            f"Least Expensive: {leastExpensiveText}\n\n"
            f"Highest Recorded Price: {highestPriceText}\n"
            f"Most Expensive: {mostExpensiveText}\n\n"
            f"--- Selection Statistics ---\n"
            f"Total Selections: {totalSelections}\n"
            f"Unique Fragrances Ever Selected: {uniqueSelections}\n"
            f"Owned Fragrances Never Selected: {neverSelected}\n\n"
            f"Most Selected: {mostSelectedText}\n"
            f"Least Selected: {leastSelectedText}"
        )

    def refreshCollection(self, search=None):
        if search is None:
            search = self.searchInput.text

        self.fragranceList.clear_widgets()
        fragrances = self.getFragrance(search)
        selectedOccasion = self.collectionOccasionSpinner.text

        selectedOccasionID = None

        for occasion in self.getOccasions():
            if occasion[1] == selectedOccasion:
                selectedOccasionID = occasion[0]
                break

        if selectedOccasionID is not None:
            filteredFragrances = []

            for fragrance in fragrances:
                if selectedOccasionID in self.getFragranceOccasions(fragrance[0]):
                    filteredFragrances.append(fragrance)

            fragrances = filteredFragrances

        count = 0

        for fragrance in fragrances:
            count += 1
            row = BoxLayout(
                orientation="horizontal",
                size_hint_y=None,
                height=80
            )
            fragranceLabel = FocusButton(
                text=f"{count}. {fragrance[1]} - {fragrance[2]}"
            )
            row.add_widget(fragranceLabel)

            fragranceLabel.bind(
                on_press=lambda instance, fID=fragrance[0]: self.viewFragrance(fID)
            )

            editButton = FocusButton(
                text="Edit",
                size_hint_x=0.2
            )
            editButton.bind(
                on_press=lambda instance, fID=fragrance[0]: self.editFragrance(fID)
            )

            removeButton = FocusButton(
                text="Remove",
                size_hint_x=0.2
            )

            removeButton.bind(
                on_press=lambda instance, fID=fragrance[0]: self.confirmRemoval(fID)
            )

            row.add_widget(editButton)
            row.add_widget(removeButton)
            self.fragranceList.add_widget(row)

    def refreshHistory(self):
        self.historyList.clear_widgets()
        history = self.getWearHistory()

        for selection in history:
            fragrance = self.getFragranceById(selection[2])
            if fragrance is None:
                continue

            row = BoxLayout(
                orientation="horizontal",
                size_hint_y=None,
                height=60,
                spacing=5
            )

            historyEntry = FocusButton(
                text=f"{selection[1]} | {fragrance[1]} - {fragrance[2]}"
            )

            historyEntry.bind(
                on_press=lambda instance, fID=fragrance[0]: self.viewFragrance(fID)
            )

            removeButton = FocusButton(
                text="Remove",
                size_hint_x=0.25
            )
            removeButton.bind(
                on_press=lambda instance, hID=selection[0]: self.confirmHistoryRemoval(hID)
            )

            row.add_widget(historyEntry)
            row.add_widget(removeButton)
            self.historyList.add_widget(row)

    def refreshWishlist(self, search=None):
        if search is None:
            search = self.wishlistSearchInput.text

        self.wishlistList.clear_widgets()
        fragrances = self.getWishlist(search)

        for fragrance in fragrances:
            row = BoxLayout(
                orientation="horizontal",
                size_hint_y=None,
                height=60,
                spacing=5
            )

            fragranceButton = FocusButton(
                text=f"{fragrance[1]} - {fragrance[2]}",
                size_hint_y=None,
                height=60
            )

            fragranceButton.bind(
                on_press=lambda instance, wID=fragrance[0]: self.viewWishlist(wID)
            )

            editButton = FocusButton(
                text="Edit",
                size_hint_x=0.2
            )

            editButton.bind(
                on_press=lambda instance, wID=fragrance[0]: self.editWishlist(wID)
            )

            removeButton = FocusButton(
                text="Remove",
                size_hint_x=0.2
            )

            removeButton.bind(
                on_press=lambda instance, wID=fragrance[0]: self.confirmWishlistRemoval(wID)
            )

            moveButton = FocusButton(
                text="Move",
                size_hint_x=0.25
            )

            moveButton.bind(
                on_press=lambda instance, wID=fragrance[0]: self.moveToCollection(wID)
            )

            row.add_widget(fragranceButton)
            row.add_widget(editButton)
            row.add_widget(removeButton)
            row.add_widget(moveButton)

            self.wishlistList.add_widget(row)

    def importCSV(self):
        with open("fragrances.csv", "r", encoding="UTF-8") as file:
            reader = csv.DictReader(file)
            connection = sqlite3.connect("fragrances.db")
            cursor = connection.cursor()

            for row in reader:
                if row["price"] == "":
                    price = None
                else:
                    price = float(row["price"])

                cursor.execute("""
                            INSERT INTO fragrances(brand, name, price, similarTo, notes)
                            VALUES (?, ?, ?, ?, ?)
                        """, (
                    row["brand"],
                    row["name"],
                    price,
                    row.get("similarTo", row.get("dupeOf", "")),
                    row["notes"]
            ))

            connection.commit()
            connection.close()

    def getFragranceById(self, fragranceID):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT * FROM fragrances
            WHERE id = ?
        """,(fragranceID,)
        )

        fragrance = cursor.fetchone()
        connection.close()

        return fragrance

    def getWishlistById(self, wishlistID):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT * FROM wishlist
            WHERE id = ?
        """, (wishlistID,))

        fragrance = cursor.fetchone()
        connection.close()
        return fragrance

    def getDailySelectionCount(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()
        today = str(date.today())
        cursor.execute("""
                SELECT COUNT(*) FROM dailySelection
                WHERE date = ?
            """, (today,)
           )
        fragrance = cursor.fetchone()
        connection.close()
        return fragrance[0]

    def removeFragrance(self, fragranceID):
        # Remove linked occasions and rotation entries in the same transaction.
        # Keep historical selections for existing lifetime statistics.
        connection = sqlite3.connect("fragrances.db")
        try:
            with connection:
                connection.execute("DELETE FROM fragranceOccasions WHERE fragranceID = ?", (fragranceID,))
                connection.execute("DELETE FROM rotationCycle WHERE fragranceID = ?", (fragranceID,))
                connection.execute("DELETE FROM fragrances WHERE id = ?", (fragranceID,))
        finally:
            connection.close()

        self.refreshCollection()
        self.refreshHistory()
        self.refreshStatistics()

    def removeHistory(self, historyID):
        # Remove only the selected history entry, not the owned fragrance.
        with sqlite3.connect("fragrances.db") as connection:
            connection.execute("DELETE FROM dailySelection WHERE id = ?", (historyID,))
        connection.close()

        # Keep the existing rotation cycle intact. Removing today's selection
        # restores a daily selection slot but does not rewind the rotation.
        self.refreshHistory()
        self.refreshTodayFragrances()
        self.refreshStatistics()
        self.remainingLabel.text = f"Selections remaining: {max(0, 2 - self.getDailySelectionCount())}"

    def confirmHistoryRemoval(self, historyID):
        popup = FocusPopup(
            title="Remove from History",
            title_align="center",
            size_hint=(0.7, 0.4)
        )

        popupLayout = BoxLayout(
            orientation="vertical",
            spacing=10,
            padding=15
        )

        message = SelectableLabel(
            text="Remove this entry from History?\nYour fragrance will stay in Collection."
        )
        popupLayout.add_widget(message)

        buttonLayout = BoxLayout(orientation="horizontal", spacing=10,
                                 size_hint_y=None, height=dp(44))
        removeButton = FocusButton(text="Remove")
        cancelButton = FocusButton(text="Cancel")

        removeButton.bind(on_press=lambda instance: self.removeHistory(historyID))
        removeButton.bind(on_press=popup.dismiss)
        cancelButton.bind(on_press=popup.dismiss)

        buttonLayout.add_widget(removeButton)
        buttonLayout.add_widget(cancelButton)
        popupLayout.add_widget(buttonLayout)

        popup.content = popupLayout
        popup.open()

    def removeWishlist(self, wishlistID):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM wishlist
            WHERE id = ?
        """, (wishlistID,))

        connection.commit()
        connection.close()
        self.refreshWishlist()

    def confirmRemoval(self, fragranceID):

        selections = self.getTodaysSelection()

        for selection in selections:
            if selection[2] == fragranceID:
                self.showError("Cannot remove today's selected fragrance")
                return

        popup = FocusPopup(
            title="Confirm Deletion",
            size_hint=(0.6,0.3)
        )

        popupLayout = BoxLayout(
            orientation="vertical",
            spacing=10,
            padding=10
        )

        message = SelectableLabel(text="Are you sure you want to remove this fragrance?")
        popupLayout.add_widget(message)

        buttonLayout = BoxLayout(
            orientation="horizontal",
            spacing=10
        )

        confirmButton = FocusButton(text="Remove")
        cancelButton = FocusButton(text="Cancel")

        buttonLayout.add_widget(confirmButton)
        buttonLayout.add_widget(cancelButton)

        cancelButton.bind(on_press=popup.dismiss)
        confirmButton.bind(
            on_press=lambda instance: self.removeFragrance(fragranceID)
        )
        confirmButton.bind(on_press=popup.dismiss)

        popupLayout.add_widget(buttonLayout)
        popup.content = popupLayout
        popup.open()

    def confirmWishlistRemoval(self, wishlistID):
        popup = FocusPopup(
            title="Confirm Deletion",
            size_hint=(0.6, 0.3)
        )

        popupLayout = BoxLayout(
            orientation="vertical",
            spacing=10,
            padding=10
        )

        message = SelectableLabel(
            text="Remove this fragrance from your Wishlist?"
        )

        popupLayout.add_widget(message)

        buttonLayout = BoxLayout(
            orientation="horizontal",
            spacing=10
        )

        removeButton = FocusButton(text="Remove")
        cancelButton = FocusButton(text="Cancel")

        removeButton.bind(
            on_press=lambda instance: self.removeWishlist(wishlistID)
        )

        removeButton.bind(on_press=popup.dismiss)
        cancelButton.bind(on_press=popup.dismiss)

        buttonLayout.add_widget(removeButton)
        buttonLayout.add_widget(cancelButton)

        popupLayout.add_widget(buttonLayout)

        popup.content = popupLayout
        popup.open()

    def editFragrance(self, fragranceID):
        fragrance=self.getFragranceById(fragranceID)
        self.selectedOccasionIDs = self.getFragranceOccasions(fragranceID)

        self.popup = FocusPopup(
            title="Edit Fragrance",
            size_hint=(0.8, 0.6)
        )

        formLayout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10
        )

        buttonLayout = BoxLayout(
            orientation="horizontal",
            padding=1,
            spacing=10,
        )

        self.brandInput = TextInput(
            text=fragrance[1],
            hint_text="Enter Fragrance Brand",
            multiline=False,
            write_tab=False
        )
        self.nameInput = TextInput(
            text=fragrance[2],
            hint_text="Enter Fragrance Name",
            multiline=False,
            write_tab=False
        )
        self.pricePaid = TextInput(
            text=f"{fragrance[3]:.2f}" if fragrance[3] is not None else "",
            multiline=False,
            hint_text="Enter Price Paid (OMR)",
            input_filter="float",
            write_tab=False
        )
        self.similarTo = TextInput(
            text=fragrance[4],
            hint_text="Similar To (Optional)",
            multiline=False,
            write_tab=False
        )
        self.fragranceNotes = TextInput(
            text=fragrance[5],
            hint_text="Enter Fragrance Notes",
            multiline=True,
            write_tab=False
        )

        cancelButton = FocusButton(text="Cancel")
        occasionButton = FocusButton(
            text=f"Select Occasions ({len(self.selectedOccasionIDs)} selected)"
        )
        occasionButton.bind(on_press=self.selectOccasions)
        cancelButton.bind(on_press=self.popup.dismiss)
        formLayout.add_widget(self.brandInput)
        formLayout.add_widget(self.nameInput)
        formLayout.add_widget(self.pricePaid)
        formLayout.add_widget(self.similarTo)
        formLayout.add_widget(self.fragranceNotes)
        formLayout.add_widget(occasionButton)

        saveButton = FocusButton(text="Save Changes")
        saveButton.bind(
            on_press=lambda instance: self.updateFragrance(fragranceID)
        )

        buttonLayout.add_widget(saveButton)
        buttonLayout.add_widget(cancelButton)
        formLayout.add_widget(buttonLayout)

        self.popup.content = formLayout
        self.popup.open()

    def updateFragrance(self, fragranceID):
        if self.brandInput.text.strip() == "":
            self.showError("Brand is required")
            return

        if self.nameInput.text.strip() == "":
            self.showError("Name is required")
            return

        if self.fragranceExists(
                self.brandInput.text.strip().title(),
                self.nameInput.text.strip().title(),
                fragranceID
        ):
            self.showError("Fragrance already exists")
            return

        try:
            price = self.parseOptionalPrice(self.pricePaid.text)
        except ValueError:
            self.showError("Enter a valid price (0 or greater), or leave it empty")
            return

        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE fragrances
            SET brand = ?,
                name = ?,
                price = ?,
                similarTo = ?,
                Notes = ?
            WHERE id = ?
        """, (self.brandInput.text.strip().title(),
              self.nameInput.text.strip().title(),
              price,
              self.similarTo.text.strip().title(),
              self.fragranceNotes.text.strip().title(),
              fragranceID
              )
           )

        cursor.execute("""
            DELETE FROM fragranceOccasions
            WHERE fragranceID = ?
        """, (fragranceID,))

        for occasionID in self.selectedOccasionIDs:
            cursor.execute("""
                INSERT INTO fragranceOccasions (fragranceID, occasionID)
                VALUES (?, ?)
            """, (fragranceID, occasionID))

        connection.commit()
        connection.close()
        self.refreshCollection()
        self.refreshHistory()
        self.refreshTodayFragrances()
        self.refreshStatistics()
        self.popup.dismiss()

    def viewFragrance(self, fragranceID):
        fragrance = self.getFragranceById(fragranceID)
        occasionIDs = self.getFragranceOccasions(fragranceID)
        occasions = self.getOccasions()

        occasionNames = []

        for occasion in occasions:
            if occasion[0] in occasionIDs:
                occasionNames.append(occasion[1])

        popup = FocusPopup(
            title=f"{fragrance[2]} by {fragrance[1]}",
            size_hint=(0.65, 0.45)
        )
        if fragrance[3] is None:
            price = "Not specified"
        else:
            price = f"{fragrance[3]:.2f} OMR"
        details = SelectableLabel(
            readonly=True,
            write_tab=False,
            multiline=True,
            halign="left",
            valign="top",
            background_normal="",
            background_active="",
            background_color=(0.18, 0.18, 0.18, 1),
            foreground_color=(1, 1, 1, 1),
            padding=(10, 10),
            text=f"{fragrance[1]} - {fragrance[2]}\n"
                 f"Price: {price}\n"
                f"Similar To: {fragrance[4]}\n"
                f"Fragrance Notes: {fragrance[5]}\n"
                f"Occasions: {', '.join(occasionNames) if occasionNames else 'Not specified'}"
        )

        popupLayout = BoxLayout(
            orientation="vertical",
            spacing=10
        )

        okButton = FocusButton(text="OK", size_hint_y=0.3)
        okButton.bind(on_press=popup.dismiss)

        popupLayout.add_widget(details)
        popupLayout.add_widget(okButton)

        popup.content = popupLayout
        popup.open()

    def viewWishlist(self, wishlistID):
        fragrance = self.getWishlistById(wishlistID)

        popup = FocusPopup(
            title=f"{fragrance[2]} by {fragrance[1]}",
            size_hint=(0.65, 0.45)
        )

        if fragrance[3] is None:
            expectedPrice = "Not specified"
        else:
            expectedPrice = f"{fragrance[3]:.2f} OMR"

        details = SelectableLabel(
            readonly=True,
            write_tab=False,
            multiline=True,
            halign="left",
            valign="top",
            background_normal="",
            background_active="",
            background_color=(0.18, 0.18, 0.18, 1),
            foreground_color=(1, 1, 1, 1),
            padding=(10, 10),
            text=f"{fragrance[1]} - {fragrance[2]}\n"
                 f"Expected Price: {expectedPrice}\n"
                 f"Date Added: {fragrance[4]}\n"
                 f"Fragrance Notes: {fragrance[5]}"
        )

        popupLayout = BoxLayout(
            orientation="vertical",
            spacing=10
        )

        okButton = FocusButton(
            text="OK",
            size_hint_y=0.3
        )

        okButton.bind(on_press=popup.dismiss)

        popupLayout.add_widget(details)
        popupLayout.add_widget(okButton)

        popup.content = popupLayout
        popup.open()

    def searchFragrance(self, instance, value):
        self.refreshCollection(self.searchInput.text)

    def searchWishlist(self, instance, value):
        self.refreshWishlist(value)

    def fragranceExists(self, brand, name, fragranceID=0):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*) FROM fragrances
            WHERE brand = ? COLLATE NOCASE
            AND name = ? COLLATE NOCASE
            AND id != ?
        """, (brand, name, fragranceID))

        count = cursor.fetchone()[0]
        connection.close()
        return count > 0

    def wishlistExists(self, brand, name, wishlistID=0):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*) FROM wishlist
            WHERE brand = ? COLLATE NOCASE
            AND name = ? COLLATE NOCASE
            AND id != ?
        """, (brand, name, wishlistID))

        count = cursor.fetchone()[0]
        connection.close()
        return count > 0

    def showError(self, message):
        popup = FocusPopup(
            title="Error",
            size_hint=(0.5, 0.3)
        )

        popupLayout = BoxLayout(orientation="vertical")
        errorLabel = SelectableLabel(text=message)
        okButton = FocusButton(text="OK", size_hint_y=0.3)

        popupLayout.add_widget(errorLabel)
        popupLayout.add_widget(okButton)

        popup.content = popupLayout
        okButton.bind(on_press=popup.dismiss)
        popup.open()

    def refreshTodayFragrances(self):
        self.todayFragranceList.clear_widgets()
        selections = self.getTodaysSelection()

        for selection in selections:
            fragrance = self.getFragranceById(selection[2])

            if fragrance is not None:
                fragranceButton = FocusButton(
                    text=f"{fragrance[1]} - {fragrance[2]}",
                    size_hint_y = None,
                    height = 60
                )

                fragranceButton.bind(
                    on_press=lambda instance, fID=fragrance[0]: self.viewFragrance(fID)
                )

                self.todayFragranceList.add_widget(fragranceButton)


if __name__ == "__main__":
    ScentRotation().run()
