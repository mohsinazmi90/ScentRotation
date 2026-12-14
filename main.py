from kivy.app import App
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.tabbedpanel import TabbedPanel
from kivy.uix.tabbedpanel import TabbedPanelItem
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
import random

class ScentRotation(App):
    def build(self):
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

        tabs = TabbedPanel(do_default_tab=False)
        todayTab = TabbedPanelItem(text="Today")
        collectionTab = TabbedPanelItem(text="Collection")

        self.label = Label(
            text="Today's Fragrance",
            size_hint=(1,0.8)
       )
        pickButton = Button(
            text="Pick a Fragrance",
            size_hint=(1, 0.2)
        )

        addButton = Button(
            text="Add Fragrance",
            size_hint=(1,0.2)
        )

        collectionLabel = Label(text="My Fragrance Collection", size_hint=(1,0.8))
        collectionLayout.add_widget(collectionLabel)
        collectionLayout.add_widget(addButton)

        pickButton.bind(on_press=self.pickFragrance)
        addButton.bind(on_press=self.addFragrance)

        layout.add_widget(self.label)
        layout.add_widget(pickButton)
        tabs.add_widget(todayTab)
        tabs.add_widget(collectionTab)
        todayTab.add_widget(layout)
        collectionTab.add_widget((collectionLayout))

        return tabs

    def pickFragrance(self, instance):
        fragrances = [
            "French Avenue - Liquid Brun",
            "Moshka - Saklan",
            "Rayhaan - Terra",
            "Nishane - Ani"
        ]

        rand = random.choice(fragrances)
        self.label.text = rand

    def addFragrance(self, instance):
        formLayout = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10
        )
        popup = Popup(
            title="Add Fragrance",
            size_hint=(0.8,0.6)
        )

        self.brandInput = TextInput(
            hint_text="Enter Fragrance Brand",
            multiline=False
        )
        self.nameInput = TextInput(
            hint_text="Enter Fragrance Name",
            multiline=False
        )
        self.pricePaid = TextInput(
            hint_text="Enter Price Paid",
            multiline=False,
            input_filter="float"
        )
        self.dupeOf = TextInput(
            hint_text="What Fragrance Does It Resemble",
            multiline=False
        )
        self.fragranceNotes = TextInput(
            hint_text="Which Notes Are In The Fragrance",
            multiline=True
        )
        saveButton = Button(text="Save Fragrance")

        formLayout.add_widget(self.brandInput)
        formLayout.add_widget(self.nameInput)
        formLayout.add_widget(self.pricePaid)
        formLayout.add_widget(self.dupeOf)
        formLayout.add_widget(self.fragranceNotes)
        formLayout.add_widget(saveButton)
        saveButton.bind(on_press=self.saveFragrance)

        popup.content=formLayout
        popup.open()

    def saveFragrance(self, instance):
        print(self.brandInput.text)

if __name__ == "__main__":
    ScentRotation().run()