# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore
"""The mouse wheel: what is to scroll the page, and what is to scroll itself.

CustomTkinter gives the wheel to a text box for good — it was enough to move the
mouse over the box with the sequence and the page stopped. A box is to scroll
while it has anything to scroll, and at its end give the wheel back to the page
(as in a browser).

The test needs tkinter and a screen, so in an environment without them it is
skipped.
"""

import os
import sys

import pytest

tkinter = pytest.importorskip("tkinter")
if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
    pytest.skip("brak ekranu (DISPLAY)", allow_module_level=True)
ctk = pytest.importorskip("customtkinter")


@pytest.fixture(scope="module")
def window():
    from gyracore_primer.gui import app as A
    root = ctk.CTk()
    root.withdraw()                       # the test does not show the window
    # a second, independent list beside it — like the program menu beside a tool page
    obok = ctk.CTkScrollableFrame(root, width=80, height=120)
    obok.pack(side="left", fill="y")
    for i in range(30):
        ctk.CTkLabel(obok, text=f"pozycja {i}").pack()
    frame = ctk.CTkScrollableFrame(root, width=200, height=120)
    frame.pack(fill="both", expand=True)
    field = ctk.CTkTextbox(frame, width=180, height=60)
    field.pack()
    field.insert("1.0", "\n".join(f"wiersz {i}" for i in range(200)))
    entry = ctk.CTkEntry(frame, width=180)
    entry.pack()
    root.update()
    yield A, frame, field, entry, obok
    try:
        root.destroy()
    except tkinter.TclError:
        pass


def test_a_text_box_scrolls_itself_while_it_has_room(window):
    A, frame, field, _list_entry, _beside = window
    field.yview_moveto(0.0)
    field.update()
    assert A._takes_wheel(frame, field._textbox, True) is False, \
        "pole na początku powinno przewijać się samo w dół"


def test_a_text_box_gives_the_wheel_back_to_the_page_at_its_end(window):
    A, frame, field, _list_entry, _beside = window
    field.yview_moveto(0.0)
    field.update()
    assert A._takes_wheel(frame, field._textbox, False) is True, \
        "pole na początku nie ma już czego przewijać w górę — przewija strona"
    field.yview_moveto(1.0)
    field.update()
    assert A._takes_wheel(frame, field._textbox, True) is True, \
        "pole na końcu nie ma już czego przewijać w dół — przewija strona"


def test_short_text_does_not_take_the_wheel_at_all(window):
    A, frame, _field, _list_entry, _beside = window
    short_text = ctk.CTkTextbox(frame, width=180, height=60)
    short_text.pack()
    short_text.insert("1.0", "jeden wiersz")
    short_text.update()
    try:
        assert A._takes_wheel(frame, short_text._textbox, True) is True
        assert A._takes_wheel(frame, short_text._textbox, False) is True
    finally:
        short_text.destroy()


def test_a_plain_box_and_a_custom_scrollbar_do_not_block_scrolling(window):
    """The wheel over a single-line field or over the scrollbar of the same page
    scrolls the page — one does not have to move the mouse onto an "empty"
    spot."""
    A, frame, _field, entry, _beside = window
    assert A._takes_wheel(frame, entry._entry, True) is True
    assert A._takes_wheel(frame, frame._scrollbar, True) is True


def test_a_nested_list_scrolls_itself(window):
    A, frame, _field, _list_entry, _beside = window
    inner = ctk.CTkScrollableFrame(frame, width=150, height=60)
    inner.pack()
    label_text = ctk.CTkLabel(inner, text="x")
    label_text.pack()
    inner.update()
    try:
        assert A._takes_wheel(frame, label_text, True) is False, \
            "lista w liście ma własne przewijanie"
        assert A._takes_wheel(inner, label_text, True) is True
        # the scrollbar of the inner list does not scroll the page beneath it
        assert A._takes_wheel(frame, inner._scrollbar, True) is False
        assert A._takes_wheel(inner, inner._scrollbar, True) is True
    finally:
        inner.destroy()


def test_a_text_box_does_not_scroll_the_neighbouring_list(window):
    """The box gives the wheel back to THE page it stands on. The program menu is a
    separate list beside it — it must not travel together with a tool's box."""
    A, frame, field, _list_entry, obok = window
    field.yview_moveto(1.0)                # the box at its end: the wheel goes to the page
    field.update()
    assert A._takes_wheel(frame, field._textbox, True) is True
    assert A._takes_wheel(obok, field._textbox, True) is False, \
        "sąsiednia lista (menu) nie bierze kółka od pola na innej stronie"
    field.yview_moveto(0.0)
    field.update()
    assert A._takes_wheel(obok, field._textbox, True) is False


# ── listy w dokumentach: punkt/numer w swojej kolumnie ─────────────────────
def test_bullets_and_numbers_each_stand_on_their_own_line(window):
    """The numbered items used to be glued into one paragraph — each is to stand on its own."""
    A, frame, _field, _list_entry, _beside = window
    box = ctk.CTkTextbox(frame, width=200, height=80)
    box.pack()
    A.md_list_tags(box)
    A.md_insert(box, "# Tytul\n\nAkapit zlamany\nw pliku na dwa wiersze.\n\n"
                     "- punkt pierwszy\n- punkt drugi\n\n"
                     "1. krok pierwszy\n2. krok drugi\n3. krok trzeci\n")
    try:
        txt = box.get("1.0", "end").split("\n")
        assert "Akapit zlamany w pliku na dwa wiersze." in txt, "akapit nie został sklejony"
        assert sum(1 for t in txt if t.startswith("•\t")) == 2
        assert [t for t in txt if t.startswith(("1.", "2.", "3."))] == \
            ["1.\tkrok pierwszy", "2.\tkrok drugi", "3.\tkrok trzeci"]
    finally:
        box.destroy()


def test_a_wrapped_list_line_has_a_hanging_indent(window):
    """lmargin2 > lmargin1: the further lines of an item stand under the text, not under the bullet."""
    A, frame, _field, _list_entry, _beside = window
    box = ctk.CTkTextbox(frame, width=200, height=80)
    box.pack()
    A.md_list_tags(box, 1.0)
    try:
        tb = box._textbox
        first = int(str(tb.tag_cget("li", "lmargin1")))
        wrap = int(str(tb.tag_cget("li", "lmargin2")))
        assert wrap > first, "zawinięty wiersz nie jest wcięty"
        assert wrap - first >= 20, "za małe wcięcie, tekst wejdzie na znacznik"
    finally:
        box.destroy()


def test_a_bullet_in_a_tool_card_has_its_marker_in_a_separate_column(window):
    """A “• ...” text in one label wraps under the bullet — hence the two columns."""
    A, frame, _field, _list_entry, _beside = window
    row = A.bullet_row(frame, "Dluga uwaga, ktora na pewno zawinie sie do nastepnego "
                              "wiersza w waskiej karcie narzedzia.", wraplength=120)
    row.pack(fill="x")
    row.update()
    try:
        kids = row.winfo_children()
        assert len(kids) == 2, "punkt ma być znacznikiem i tekstem obok"
        assert kids[0].cget("text") == "•"
        assert kids[0].winfo_x() < kids[1].winfo_x(), "tekst stoi obok znacznika"
    finally:
        row.destroy()
