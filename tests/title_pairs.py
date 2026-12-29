"""Invented report titles for the duplicate-hint rule: (new title, earlier title) pairs.

``TUNING`` was used to choose the rule. ``HELD_OUT`` was written before the rule and scored once
it was fixed, so its counts are the honest ones. Real duplicates describe the same thing in other
words; look-alikes share words but are different reports.
"""

Pairs = tuple[tuple[str, str], ...]

TUNING_DUPLICATES: Pairs = (
    ("App crashes when I open the calendar", "Calendar crash on open"),
    ("Dark mode please", "Add dark mode"),
    ("Can't log in on iPhone", "Login fails on iPhone"),
    ("Chore list doesn't refresh", "The chore list is not refreshing after a change"),
    ("Export chores to CSV", "CSV export for chores"),
    ("Push notifications arrive twice", "Duplicate push notifications"),
    ("Search box ignores accents", "Search ignores accented letters"),
    ("Typo on the settings page", "Settings page typo"),
    ("Photos upload sideways", "Uploaded photos are rotated"),
    ("Reminder emails go to spam", "Reminder email lands in spam folder"),
    ("Sort chores by due date", "Allow sorting chores by date due"),
    ("Undo button missing after deleting a chore", "No undo when deleting chores"),
)
TUNING_LOOK_ALIKES: Pairs = (
    ("App crashes when I open the calendar", "App crashes when I upload a photo"),
    ("Add dark mode", "Add guest mode"),
    ("Can't log in on iPhone", "Can't add a chore on iPhone"),
    ("Chore list doesn't refresh", "Shopping list doesn't sort"),
    ("Export chores to CSV", "Import recipes from CSV"),
    ("Push notifications arrive twice", "Turn off push notifications at night"),
    ("Search box ignores accents", "Search box is too small on phones"),
    ("Typo on the settings page", "Settings page is slow"),
    ("Button does nothing", "Button colour is wrong"),
    ("Sort chores by due date", "Due date shows the wrong time zone"),
    ("New feature request", "Feature request: weekly summary"),
    ("Error on the login page", "Error on the stats page"),
)

HELD_OUT_DUPLICATES: Pairs = (
    ("Map doesn't load on Android", "Android: map not loading"),
    ("Weekly summary email", "Send a weekly summary by email"),
    ("Timer keeps running after I press stop", "Stop button doesn't stop the timer"),
    ("Text overlaps on small screens", "Overlapping text on small phone screens"),
    ("Assign one chore to several people", "Let a chore be assigned to multiple people"),
    ("Page goes blank after login", "White screen after logging in"),
    ("Streak resets at midnight UTC", "Streak reset at the wrong midnight"),
    ("Can't delete a comment", "Deleting comments does nothing"),
    ("Keyboard covers the save button", "Save button hidden behind the keyboard"),
    ("Add recurring chores", "Recurring chores"),
    ("Avatar picture won't update", "Profile photo stays the old one"),
    ("Wrong total on the points page", "Points page shows wrong total"),
)
HELD_OUT_LOOK_ALIKES: Pairs = (
    ("Map doesn't load on Android", "Calendar doesn't load on Android"),
    ("Weekly summary email", "Weekly points chart"),
    ("Timer keeps running after I press stop", "Timer sound is too loud"),
    ("Text overlaps on small screens", "Larger text option"),
    ("Assign one chore to several people", "Delete several chores at once"),
    ("Page goes blank after login", "Remember me on the login page"),
    ("Streak resets at midnight UTC", "Show my longest streak"),
    ("Can't delete a comment", "Can't edit a comment"),
    ("Keyboard covers the save button", "Save button should be green"),
    ("Add recurring chores", "Add a chore from the calendar"),
    ("Error 500 when saving a chore", "Error 404 when opening a shared link"),
    ("Wrong total on the points page", "Wrong icon on the points page"),
)
