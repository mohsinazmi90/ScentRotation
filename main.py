from kivy.app import App
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from datetime import date
import random
import csv
import sqlite3

class ScentRotation(App):
    def build(self):
        self.createDatabase()
        # self.importCSV()
        collectionScroll = ScrollView(size_hint=(1,0.8), scroll_wheel_distance=100)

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

        tabs = TabbedPanel(do_default_tab=False)
        todayTab = TabbedPanelItem(text="Today")
        collectionTab = TabbedPanelItem(text="Collection")

        self.label = Label(
            text="Today's Fragrance",
            size_hint=(1,0.8)
       )
        self.remainingLabel = Label(
            text=f"Selections remaining: {max(0, 2 - self.getDailySelectionCount())}",
            size_hint=(1,0.1)
        )

        selection = self.getTodaysSelection()
        if selection is not None:
            fragrance = self.getFragranceById(selection[2])
            self.label.text = f"Today's Fragrance: {fragrance[1]} - {fragrance[2]}"

        pickButton = Button(
            text="Pick a Fragrance",
            size_hint=(1, 0.2)
        )

        addButton = Button(
            text="Add Fragrance",
            size_hint=(1,0.2)
        )

        self.collectionLabel = Label(text="", size_hint=(1,None))
        self.collectionLabel.bind(
            texture_size=lambda instance, value: setattr(instance, "height", value[1])
        )
        collectionScroll.add_widget(self.fragranceList)

        self.searchInput = TextInput(
            hint_text="Search fragrances...",
            multiline=False,
            size_hint=(1, 0.08)
        )
        self.searchInput.bind(text=self.searchFragrance)
        collectionLayout.add_widget(self.searchInput)
        collectionLayout.add_widget(collectionScroll)
        collectionLayout.add_widget(addButton)

        pickButton.bind(on_press=self.pickFragrance)
        addButton.bind(on_press=self.addFragrance)

        layout.add_widget(self.label)
        layout.add_widget(pickButton)
        layout.add_widget(self.remainingLabel)
        tabs.add_widget(todayTab)
        tabs.add_widget(collectionTab)
        todayTab.add_widget(layout)
        collectionTab.add_widget((collectionLayout))
        self.refreshCollection()
        return tabs

    def pickFragrance(self, instance):
        count = self.getDailySelectionCount()
        if count >= 2:
            self.showError("Daily selection limit reached")
            return

        today = str(date.today())
        fragrances = self.getFragrance()

        if not fragrances:
            self.showError("Your collection is empty")
            return

        rand = random.choice(fragrances)
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO dailySelection (date, fragranceID)
            VALUES (?, ?) 
        """, (today, rand[0])
        )

        connection.commit()
        connection.close()
        self.label.text = f"Today's Fragrance: {rand[1]} - {rand[2]}"
        self.remainingLabel.text = f"Selections remaining: {max(0, 2 - self.getDailySelectionCount())}"

    def getTodaysSelection(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()
        today = str(date.today())
        cursor.execute("""
            SELECT * FROM dailySelection
            WHERE date = ? 
            ORDER BY id DESC
            LIMIT 1
        """, (today,)
         )

        fragrance = cursor.fetchone()
        connection.close()
        return fragrance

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
        self.popup = Popup(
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
            hint_text="Enter Price Paid (OMR)",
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
        cancelButton = Button(text="Cancel")
        cancelButton.bind(on_press=self.popup.dismiss)

        formLayout.add_widget(self.brandInput)
        formLayout.add_widget(self.nameInput)
        formLayout.add_widget(self.pricePaid)
        formLayout.add_widget(self.dupeOf)
        formLayout.add_widget(self.fragranceNotes)
        buttonLayout.add_widget(saveButton)
        buttonLayout.add_widget(cancelButton)
        formLayout.add_widget(buttonLayout)
        saveButton.bind(on_press=self.saveFragrance)

        self.popup.content=formLayout
        self.popup.open()

    def createDatabase(self):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fragrances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand TEXT NOT NULL,
                name TEXT NOT NULL,
                price REAL,
                dupeOf TEXT,
                notes TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS dailySelection (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            fragranceID INTEGER
            )
        """)

        connection.commit()
        connection.close()

    def saveFragrance(self, instance):
        if self.brandInput.text.strip() == "":
            self.showError("Brand is required")
            return
        if self.nameInput.text.strip() == "":
            self.showError("Name is required")
            return

        if self.pricePaid.text == "":
            price = None
        else:
            price = float(self.pricePaid.text)

        if self.fragranceExists(
                self.brandInput.text.strip().title(),
                self.nameInput.text.strip().title()
        ):
            self.showError("Fragrance already exists")
            return

        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO fragrances(brand, name, price, dupeOf, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (
            self.brandInput.text.strip().title(),
            self.nameInput.text.strip().title(),
            price,
            self.dupeOf.text.strip().title(),
            self.fragranceNotes.text.strip().title()
        ))

        connection.commit()
        connection.close()
        self.refreshCollection()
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

    def refreshCollection(self, search=""):
        self.fragranceList.clear_widgets()
        fragrances = self.getFragrance(search)
        count = 0

        for fragrance in fragrances:
            count += 1
            row = BoxLayout(
                orientation="horizontal",
                size_hint_y=None,
                height=80
            )
            fragranceLabel = Button(
                text=f"{count}. {fragrance[1]} - {fragrance[2]}"
            )
            row.add_widget(fragranceLabel)

            fragranceLabel.bind(
                on_press=lambda instance, fID=fragrance[0]: self.viewFragrance(fID)
            )

            editButton = Button(
                text="Edit",
                size_hint_x=0.2
            )
            editButton.bind(
                on_press=lambda instance, fID=fragrance[0]: self.editFragrance(fID)
            )

            removeButton = Button(
                text="Remove",
                size_hint_x=0.2
            )

            removeButton.bind(
                on_press=lambda instance, fID=fragrance[0]: self.confirmRemoval(fID)
            )

            row.add_widget(editButton)
            row.add_widget(removeButton)
            self.fragranceList.add_widget(row)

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
                            INSERT INTO fragrances(brand, name, price, dupeOf, notes)
                            VALUES (?, ?, ?, ?, ?)
                        """, (
                    row["brand"],
                    row["name"],
                    price,
                    row["dupeOf"],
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
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()
        cursor.execute("""
            DELETE FROM fragrances
            WHERE id = ?
        """, (fragranceID,)
       )
        connection.commit()
        connection.close()
        self.refreshCollection()

    def confirmRemoval(self, fragranceID):
        popup = Popup(
            title="Confirm Deletion",
            size_hint=(0.6,0.3)
        )

        popupLayout = BoxLayout(
            orientation="vertical",
            spacing=10,
            padding=10
        )

        message = Label(text="Are you sure you want to remove this fragrance?")
        popupLayout.add_widget(message)

        buttonLayout = BoxLayout(
            orientation="horizontal",
            spacing=10
        )

        cancelButton = Button(text="Cancel")
        confirmButton = Button(text="Remove")

        buttonLayout.add_widget(cancelButton)
        buttonLayout.add_widget(confirmButton)

        cancelButton.bind(on_press=popup.dismiss)
        confirmButton.bind(
            on_press=lambda instance: self.removeFragrance(fragranceID)
        )
        confirmButton.bind(on_press=popup.dismiss)

        popupLayout.add_widget(buttonLayout)
        popup.content = popupLayout
        popup.open()

    def editFragrance(self, fragranceID):
        fragrance=self.getFragranceById(fragranceID)

        self.popup = Popup(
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
            multiline=False
        )
        self.nameInput = TextInput(
            text=fragrance[2],
            hint_text="Enter Fragrance Name",
            multiline=False
        )
        self.pricePaid = TextInput(
            text=f"{fragrance[3]:.2f}" if fragrance[3] is not None else "",
            multiline=False,
            hint_text="Enter Price Paid (OMR)",
            input_filter="float"
        )
        self.dupeOf = TextInput(
            text=fragrance[4],
            hint_text="Enter Similar Fragrance",
            multiline=False
        )
        self.fragranceNotes = TextInput(
            text=fragrance[5],
            hint_text="Enter Fragrance Notes",
            multiline=True
        )

        cancelButton = Button(text="Cancel")
        cancelButton.bind(on_press=self.popup.dismiss)
        formLayout.add_widget(self.brandInput)
        formLayout.add_widget(self.nameInput)
        formLayout.add_widget(self.pricePaid)
        formLayout.add_widget(self.dupeOf)
        formLayout.add_widget(self.fragranceNotes)

        saveButton = Button(text="Save Changes")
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

        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        if self.pricePaid.text == "":
            price = None
        else:
            price = float(self.pricePaid.text)

        cursor.execute("""
            UPDATE fragrances
            SET brand = ?,
                name = ?,
                price = ?,
                dupeOf = ?,
                Notes = ?
            WHERE id = ?
        """, (self.brandInput.text.strip().title(),
              self.nameInput.text.strip().title(),
              price,
              self.dupeOf.text.strip().title(),
              self.fragranceNotes.text.strip().title(),
              fragranceID
              )
           )

        connection.commit()
        connection.close()
        self.refreshCollection()
        self.popup.dismiss()

    def viewFragrance(self, fragranceID):
        fragrance = self.getFragranceById(fragranceID)
        popup = Popup(
            title=f"{fragrance[2]} by {fragrance[1]}",
            size_hint=(0.5, 0.3)
        )

        details = Label(
            text=f"Price: {fragrance[3]:.2f} Omani Rials\n"
                 f"Similar Fragrance(s): {fragrance[4]}\n"
                 f"Fragrance Notes: {fragrance[5]}"
        )
        popup.content = details
        popup.open()

    def searchFragrance(self, instance, value):
        self.refreshCollection(value)

    def fragranceExists(self, brand, name, fragranceID=0):
        connection = sqlite3.connect("fragrances.db")
        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*) FROM fragrances
            WHERE brand = ? AND name = ? AND id != ?
        """, (brand, name, fragranceID))

        count = cursor.fetchone()[0]
        connection.close()
        return count > 0

    def showError(self, message):
        popup = Popup(
            title="Error",
            size_hint=(0.5, 0.3)
        )

        popupLayout = BoxLayout(orientation="vertical")
        errorLabel = Label(text=message)
        okButton = Button(text="OK", size_hint_y=0.3)

        popupLayout.add_widget(errorLabel)
        popupLayout.add_widget(okButton)

        popup.content = popupLayout
        okButton.bind(on_press=popup.dismiss)
        popup.open()

if __name__ == "__main__":
    ScentRotation().run()