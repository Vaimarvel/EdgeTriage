"""EdgeTriage 1.3: offline triage decision support (Kivy + NumPy + sqlite3 only).
Advisory only. The attending clinician makes every care decision.
Icons: Material Symbols (Google, Apache License 2.0), rendered to PNG in icons/."""
import os
import time
import traceback

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import Metrics, dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.dropdown import DropDown
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.popup import Popup
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.screenmanager import NoTransition, Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

import triage_logic as tl
from store import Store

BASE = os.path.dirname(os.path.abspath(__file__))
ICONS = os.path.join(BASE, "icons")

# ---------------------------------------------------------------- design system
CRIMSON = (0.545, 0.0, 0.0, 1)           # brand #8B0000: header, main action, active tab, section numbers
CRIMSON_TINT = (0.98, 0.92, 0.92, 1)     # selected option background
BG = (0.96, 0.96, 0.97, 1)               # #F5F5F7
CARD = (1, 1, 1, 1)
BORDER = (0.89, 0.89, 0.91, 1)
TEXT = (0.09, 0.09, 0.10, 1)             # #171719
MUTED = (0.44, 0.44, 0.47, 1)            # #707078
SOFT = (0.93, 0.93, 0.95, 1)             # secondary buttons
WHITE = (1, 1, 1, 1)
ERROR = (0.70, 0.12, 0.10, 1)
GREEN = (0.20, 0.75, 0.35, 1)
SPLASH_FILE = "logo_splash.png"
MARK_FILE = "logo_mark_white.png"
ICON_FILE = "logo_icon.png"
CATEGORY_COLOUR = {"Routine": (0.18, 0.62, 0.30, 1), "Urgent": (0.95, 0.78, 0.08, 1),
                   "Very Urgent": (0.95, 0.50, 0.10, 1), "Immediate": (0.78, 0.10, 0.12, 1)}
CATEGORY_TEXT = {"Routine": WHITE, "Urgent": (0.1, 0.1, 0.1, 1), "Very Urgent": WHITE, "Immediate": WHITE}
CATEGORY_ICON = {"Immediate": "warning", "Very Urgent": "warning", "Urgent": "info", "Routine": "check"}
CATEGORY_LINE = {"Immediate": "Needs immediate attention", "Very Urgent": "Needs attention very soon",
                 "Urgent": "Needs attention soon", "Routine": "Can wait safely"}


def icon_path(name):
    p = os.path.join(ICONS, name + ".png")
    return p if os.path.exists(p) else ""


def Icon(name, colour=TEXT, size=24, **kw):
    """A white Material icon tinted to any colour."""
    return Image(source=icon_path(name), color=colour, size_hint=(None, None), size=(dp(size), dp(size)),
                 fit_mode="contain", **kw)


# ---------------------------------------------------------------- basic widgets
class Scroll(ScrollView):
    """ScrollView that does not swallow taps: a finger must move 24 dp before it counts as scrolling."""
    def __init__(self, **kw):
        kw.setdefault("do_scroll_x", False)
        kw.setdefault("scroll_distance", dp(24))
        kw.setdefault("scroll_timeout", 250)
        kw.setdefault("bar_width", dp(3))
        super().__init__(**kw)


class WrapLabel(Label):
    """A label that wraps to its width and grows to fit its text."""
    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("halign", "left")
        kw.setdefault("valign", "middle")
        kw.setdefault("color", TEXT)
        super().__init__(**kw)
        self.bind(width=lambda *_: setattr(self, "text_size", (self.width, None)))
        self.bind(texture_size=self._fit, text=self._fit)
        self._fit()

    def _fit(self, *_):
        self.height = (self.texture_size[1] + dp(4)) if self.text else 0


def line_label(text, size=14, colour=TEXT, bold=False, height=None, halign="left"):
    lb = Label(text=text, font_size=sp(size), color=colour, bold=bold, halign=halign, valign="middle", shorten=True,
               shorten_from="right")
    if height:
        lb.size_hint_y, lb.height = None, dp(height)
    lb.bind(size=lambda w, s: setattr(w, "text_size", (s[0], None)))
    return lb


class Card(BoxLayout):
    def __init__(self, bg=CARD, radius=16, border=BORDER, **kw):
        super().__init__(**kw)
        self._radius = dp(radius)
        with self.canvas.before:
            self._color = Color(*bg)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])
            self._bcolor = Color(*(border or (0, 0, 0, 0)))
            self._line = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, self._radius), width=dp(1))
        self.bind(pos=self._update, size=self._update)

    def _update(self, *_):
        self._rect.pos, self._rect.size = self.pos, self.size
        self._line.rounded_rectangle = (self.x, self.y, self.width, self.height, self._radius)

    def set_bg(self, rgba):
        self._color.rgba = rgba

    def set_border(self, rgba, width=1):
        self._bcolor.rgba = rgba
        self._line.width = dp(width)


class ClickCard(ButtonBehavior, Card):
    pass


def auto_card(**kw):
    kw.setdefault("orientation", "vertical")
    kw.setdefault("padding", dp(14))
    kw.setdefault("spacing", dp(8))
    c = Card(size_hint_y=None, **kw)
    c.bind(minimum_height=c.setter("height"))
    return c


def _attach_round(widget, fill, radius):
    widget.background_normal = ""
    widget.background_down = ""
    widget.background_color = (0, 0, 0, 0)
    widget._fill = fill
    with widget.canvas.before:
        widget._c = Color(*fill)
        widget._r = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[dp(radius)])

    def update(*_):
        widget._r.pos, widget._r.size = widget.pos, widget.size
        f = widget._fill
        widget._c.rgba = (f[0] * 0.85, f[1] * 0.85, f[2] * 0.85, f[3]) if widget.state == "down" else f
    widget.bind(pos=update, size=update, state=update)
    widget._refresh = update


def set_fill(widget, rgba):
    widget._fill = rgba
    widget._refresh()


class RoundButton(Button):
    def __init__(self, fill=SOFT, radius=14, **kw):
        super().__init__(**kw)
        _attach_round(self, fill, radius)


class RoundSpinner(Spinner):
    def __init__(self, fill=CARD, radius=14, **kw):
        super().__init__(**kw)
        _attach_round(self, fill, radius)
        with self.canvas.after:
            self._bc = Color(*BORDER)
            self._bl = Line(rounded_rectangle=(0, 0, 1, 1, dp(radius)), width=dp(1))
        self.bind(pos=self._b, size=self._b)
        self._rad = radius

    def _b(self, *_):
        self._bl.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(self._rad))


def flat_button(text, colour=SOFT, height=50, fg=None, size=15, **kw):
    if fg is None:
        fg = WHITE if colour in (CRIMSON, TEXT) else TEXT
    return RoundButton(text=text, fill=colour, size_hint_y=None, height=dp(height), color=fg, font_size=sp(size), bold=True, **kw)


class IconButton(ButtonBehavior, BoxLayout):
    """Rounded button with an icon to the left of its label."""
    def __init__(self, text, icon, fill=SOFT, fg=TEXT, height=50, size=15, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(height), padding=[dp(14), 0],
                         spacing=dp(8), **kw)
        _attach_round(self, fill, 14)
        self.add_widget(Widget())
        self.add_widget(Icon(icon, fg, 22, pos_hint={"center_y": 0.5}))
        lb = Label(text=text, bold=True, font_size=sp(size), color=fg, size_hint_x=None)
        lb.bind(texture_size=lambda w, s: setattr(w, "width", s[0]))
        self.add_widget(lb)
        self.add_widget(Widget())


class TallDropDown(DropDown):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.max_height = dp(360)


class NumberBadge(Widget):
    def __init__(self, n, **kw):
        super().__init__(size_hint=(None, None), size=(dp(26), dp(26)), **kw)
        with self.canvas:
            Color(*CRIMSON)
            self._e = Ellipse(pos=self.pos, size=self.size)
        self._l = Label(text=str(n), bold=True, font_size=sp(13), color=WHITE, size=self.size, pos=self.pos)
        self.add_widget(self._l)
        self.bind(pos=self._u, size=self._u)

    def _u(self, *_):
        self._e.pos, self._e.size = self.pos, self.size
        self._l.pos, self._l.size = self.pos, self.size


def section(n, title):
    row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(10))
    row.add_widget(NumberBadge(n, pos_hint={"center_y": 0.5}))
    row.add_widget(line_label(title, 16, TEXT, True))
    return row


def caption(text):
    return WrapLabel(text=text, color=MUTED, font_size=sp(12), bold=True)


def heading(text, sub="", icon=None):
    box = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(66 if sub else 44), spacing=dp(2))
    row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(10))
    if icon:
        row.add_widget(Icon(icon, CRIMSON, 28, pos_hint={"center_y": 0.5}))
    row.add_widget(line_label(text, 22, TEXT, True))
    box.add_widget(row)
    if sub:
        box.add_widget(line_label(sub, 12, MUTED, height=22))
    return box


class Choice(GridLayout):
    """Exactly one option can be chosen; nothing is chosen at first, so nothing is assumed.
    Options are (label, value) or (label, value, icon). cols=2 puts four options in two rows."""
    def __init__(self, options, callback=None, cols=None, height=None, **kw):
        cols = cols or len(options)
        has_icons = any(len(o) > 2 for o in options)
        h = dp(height or (80 if has_icons else 52))
        rows = (len(options) + cols - 1) // cols
        super().__init__(cols=cols, size_hint_y=None, height=rows * h + (rows - 1) * dp(10), spacing=dp(10),
                         row_default_height=h, row_force_default=True, **kw)
        self.value = None
        self.callback = callback
        self._cards = []
        for opt in options:
            label, val = opt[0], opt[1]
            icon = opt[2] if len(opt) > 2 else None
            c = ClickCard(orientation="vertical", padding=[dp(6), dp(8)], spacing=dp(4))
            c.val = val
            c.icon = Icon(icon, TEXT, 30, pos_hint={"center_x": 0.5}) if icon else None
            if c.icon:
                c.add_widget(c.icon)
            c.lab = Label(text=label, bold=True, font_size=sp(15), color=TEXT, halign="center", valign="middle")
            c.lab.bind(size=lambda w, s: setattr(w, "text_size", (s[0], None)))
            c.add_widget(c.lab)
            c.bind(on_release=self._pick)
            self._cards.append(c)
            self.add_widget(c)

    def _pick(self, card):
        self.value = card.val
        self._paint()
        if self.callback:
            self.callback()

    def _paint(self):
        for c in self._cards:
            on = self.value is not None and c.val == self.value
            c.set_bg(CRIMSON_TINT if on else CARD)
            c.set_border(CRIMSON if on else BORDER, 2 if on else 1)
            c.lab.color = CRIMSON if on else TEXT
            if c.icon:
                c.icon.color = CRIMSON if on else TEXT

    def reset(self):
        self.value = None
        self._paint()
        if self.callback:
            self.callback()


class Chips(BoxLayout):
    """Filter chips: All plus the four categories; one is active."""
    def __init__(self, on_change, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, height=dp(84), spacing=dp(8), **kw)
        self.value = "All"
        self.on_change = on_change
        self._b = {}
        for r in (["All", "Routine", "Urgent"], ["Very Urgent", "Immediate"]):
            line = BoxLayout(spacing=dp(8))
            for name in r:
                b = RoundButton(text=name, fill=CARD, radius=18, color=TEXT, font_size=sp(13), bold=True)
                b.bind(on_release=lambda _, n=name: self.pick(n))
                self._b[name] = b
                line.add_widget(b)
            if len(r) < 3:
                line.add_widget(Widget())
            self.add_widget(line)
        self.pick("All", notify=False)

    def pick(self, name, notify=True):
        self.value = name
        for n, b in self._b.items():
            on = n == name
            set_fill(b, CATEGORY_COLOUR.get(n, TEXT) if on else CARD)
            b.color = CATEGORY_TEXT.get(n, WHITE) if on else TEXT
        if notify:
            self.on_change()


class Optional(BoxLayout):
    """A section that is really added to and removed from the form. (Hiding by height 0 left invisible,
    disabled buttons lying over the rows nearby, which swallowed taps.)"""
    def __init__(self, content, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, height=0, **kw)
        self.content = content
        self.shown = False

    def show(self, on):
        if on and not self.shown:
            self.add_widget(self.content)
            self.height = self.content.height
            self.content.bind(height=self._sync)
        elif not on and self.shown:
            self.content.unbind(height=self._sync)
            self.remove_widget(self.content)
            self.height = 0
        self.shown = on

    def _sync(self, *_):
        self.height = self.content.height


def note_card(icon, title, body, choice):
    card = auto_card(padding=dp(14), spacing=dp(6))
    row = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(8))
    row.add_widget(Icon(icon, CRIMSON, 22, pos_hint={"center_y": 0.5}))
    row.add_widget(line_label(title, 15, TEXT, True))
    card.add_widget(row)
    card.add_widget(WrapLabel(text=body, font_size=sp(13), color=MUTED))
    card.add_widget(choice)
    return card


def number_filter(substring, from_undo):
    """Digits and one decimal point. A comma (some keyboards) is read as a decimal point."""
    return "".join(ch for ch in substring.replace(",", ".") if ch.isdigit() or ch == ".")


class VitalField(Card):
    """A vital-sign card: icon, name, unit and range, then the phone's own number keyboard."""
    def __init__(self, key, cap, unit, lo, hi, on_next, on_change, **kw):
        super().__init__(orientation="vertical", padding=[dp(10), dp(8)], spacing=dp(2), **kw)
        self.key = key
        top = BoxLayout(size_hint_y=None, height=dp(22), spacing=dp(6))
        top.add_widget(Icon("v_" + key, CRIMSON, 20, pos_hint={"center_y": 0.5}))
        top.add_widget(line_label(cap, 13, TEXT, True))
        self.add_widget(top)
        self.add_widget(line_label(f"{unit}  ·  {lo} to {hi}", 11, MUTED, height=16))
        hint = "e.g. 36.6" if key == "temperature_c" else ("e.g. 98" if key == "o2sat" else "")
        self.input = TextInput(multiline=False, input_type="number", input_filter=number_filter, hint_text=hint,
                               font_size=sp(22), background_normal="", background_active="", background_color=(0, 0, 0, 0),
                               foreground_color=TEXT, cursor_color=CRIMSON, hint_text_color=(0.7, 0.7, 0.73, 1),
                               padding=[dp(2), dp(6)], write_tab=False)
        self.input.bind(text=lambda *_: on_change(), on_text_validate=lambda *_: on_next(self.key), focus=self._focus)
        self.add_widget(self.input)

    def _focus(self, _, on):
        self.set_border(CRIMSON if on else BORDER, 2 if on else 1)

    @property
    def text(self):
        return self.input.text

    @text.setter
    def text(self, v):
        self.input.text = v


class Bar(Widget):
    def __init__(self, **kw):
        super().__init__(size_hint_y=None, height=dp(6), **kw)
        self.value = 0.0
        with self.canvas:
            Color(*BORDER)
            self._b = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(3)])
            Color(*CRIMSON)
            self._f = RoundedRectangle(pos=self.pos, size=(0, self.height), radius=[dp(3)])
        self.bind(pos=self._u, size=self._u)

    def _u(self, *_):
        self._b.pos, self._b.size = self.pos, self.size
        self._f.pos, self._f.size = self.pos, (self.width * self.value, self.height)

    def set(self, v):
        self.value = max(0.0, min(1.0, v))
        self._u()


class Dot(Widget):
    def __init__(self, rgba, **kw):
        super().__init__(size_hint=(None, None), size=(dp(8), dp(8)), **kw)
        with self.canvas:
            Color(*rgba)
            self._e = Ellipse(pos=self.pos, size=self.size)
        self.bind(pos=lambda *_: setattr(self._e, "pos", self.pos), size=lambda *_: setattr(self._e, "size", self.size))


class Pill(BoxLayout):
    """Small rounded label: the category on a card, or 'Offline ready' in the header."""
    def __init__(self, text, fill, fg, dot=None, size=12, **kw):
        super().__init__(orientation="horizontal", size_hint=(None, None), height=dp(24), padding=[dp(10), 0],
                         spacing=dp(5), **kw)
        with self.canvas.before:
            self._c = Color(*fill)
            self._r = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
        self.bind(pos=lambda *_: setattr(self._r, "pos", self.pos), size=lambda *_: setattr(self._r, "size", self.size))
        self._dot = bool(dot)
        if dot:
            self.add_widget(Dot(dot, pos_hint={"center_y": 0.5}))
        self.lab = Label(text=text, bold=True, font_size=sp(size), color=fg, size_hint_x=None)
        self.lab.bind(texture_size=self._fit)
        self.add_widget(self.lab)

    def _fit(self, *_):
        self.lab.width = self.lab.texture_size[0]
        self.width = self.lab.width + dp(20) + (dp(13) if self._dot else 0)


class AgeField(Card):
    """Age in years (phone keyboard), with a 'Not known' switch for a patient whose age cannot be found out.
    Age is recorded and shown only; the model and the rules do not use it in this version."""
    def __init__(self, on_change, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(96), padding=[dp(12), dp(8)], spacing=dp(10), **kw)
        self.on_change = on_change
        self.unknown = False
        left = BoxLayout(orientation="vertical", spacing=dp(2))
        top = BoxLayout(size_hint_y=None, height=dp(22), spacing=dp(6))
        top.add_widget(Icon("age", CRIMSON, 20, pos_hint={"center_y": 0.5}))
        top.add_widget(line_label(f"Years  ·  {tl.AGE_MIN} to {tl.AGE_MAX}", 13, MUTED, True))
        left.add_widget(top)
        self.input = TextInput(multiline=False, input_type="number", input_filter="int", hint_text="e.g. 45",
                               font_size=sp(22), background_normal="", background_active="", background_color=(0, 0, 0, 0),
                               foreground_color=TEXT, cursor_color=CRIMSON, hint_text_color=(0.7, 0.7, 0.73, 1),
                               padding=[dp(2), dp(6)], write_tab=False)
        self.input.bind(text=lambda *_: on_change(), focus=self._focus,
                        on_text_validate=lambda *_: setattr(self.input, "focus", False))
        left.add_widget(self.input)
        self.add_widget(left)
        self.toggle = RoundButton(text="Not known", fill=SOFT, radius=14, color=TEXT, font_size=sp(14), bold=True,
                                  size_hint=(None, None), size=(dp(112), dp(46)), pos_hint={"center_y": 0.5})
        self.toggle.bind(on_release=lambda *_: self.set_unknown(not self.unknown))
        self.add_widget(self.toggle)

    def _focus(self, _, on):
        self.set_border(CRIMSON if on else BORDER, 2 if on else 1)

    def set_unknown(self, on):
        self.unknown = on
        self.input.focus = False
        self.input.text = ""
        self.input.disabled = on
        self.input.hint_text = "not known" if on else "e.g. 45"
        set_fill(self.toggle, CRIMSON_TINT if on else SOFT)
        self.toggle.color = CRIMSON if on else TEXT
        self.set_bg((0.94, 0.94, 0.95, 1) if on else CARD)
        self.on_change()

    @property
    def text(self):
        return self.input.text

    def reset(self):
        if self.unknown:
            self.set_unknown(False)
        self.input.text = ""


class ComplaintPicker(ClickCard):
    """Shows the chosen complaint. Tapping it opens the full list with a search box at the top;
    'Other complaint' is always the last entry."""
    PLACEHOLDER = "Search or select complaint"

    def __init__(self, on_pick, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(54), padding=[dp(14), 0], spacing=dp(10), **kw)
        self.on_pick = on_pick
        self.text = self.PLACEHOLDER
        self.add_widget(Icon("search", MUTED, 22, pos_hint={"center_y": 0.5}))
        self.lab = line_label(self.PLACEHOLDER, 16, MUTED, True)
        self.add_widget(self.lab)
        self.add_widget(Icon("expand", MUTED, 24, pos_hint={"center_y": 0.5}))
        self.bind(on_release=lambda *_: self.open())

    def set(self, label):
        self.text = label if label in tl._BY_LABEL else self.PLACEHOLDER
        self.lab.text = self.text
        self.lab.color = TEXT if label in tl._BY_LABEL else MUTED
        self.on_pick(self.text)

    def open(self):
        view = ModalView(size_hint=(0.94, 0.82), pos_hint={"center_x": 0.5, "top": 0.97}, background="",
                         background_color=(0, 0, 0, 0), auto_dismiss=True)
        card = Card(orientation="vertical", padding=dp(12), spacing=dp(8), radius=18)
        top = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        top.add_widget(line_label("Presenting complaint", 17, TEXT, True))
        close = ClickCard(bg=SOFT, border=None, radius=18, size_hint=(None, None), size=(dp(40), dp(40)), padding=dp(8))
        close.add_widget(Icon("close", TEXT, 24))
        close.bind(on_release=lambda *_: view.dismiss())
        top.add_widget(close)
        card.add_widget(top)
        search = Card(orientation="horizontal", size_hint_y=None, height=dp(50), padding=[dp(10), 0], spacing=dp(8), radius=14)
        search.add_widget(Icon("search", MUTED, 22, pos_hint={"center_y": 0.5}))
        box_in = TextInput(multiline=False, hint_text="Type to search, e.g. chest, RTA, fever", font_size=sp(16),
                           background_normal="", background_active="", background_color=(0, 0, 0, 0), foreground_color=TEXT,
                           cursor_color=CRIMSON, hint_text_color=(0.62, 0.62, 0.66, 1), padding=[dp(2), dp(13)], write_tab=False)
        search.add_widget(box_in)
        card.add_widget(search)
        count = line_label("", 12, MUTED, height=18)
        card.add_widget(count)
        scroll = Scroll()
        listbox = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        listbox.bind(minimum_height=listbox.setter("height"))
        scroll.add_widget(listbox)
        card.add_widget(scroll)
        view.add_widget(card)

        def choose(label):
            box_in.focus = False
            view.dismiss()
            self.set(label)

        def fill(*_):
            labels = tl.search_complaints(box_in.text)
            listbox.clear_widgets()
            for lab in labels:
                on = lab == self.text
                row = ClickCard(bg=CRIMSON_TINT if on else CARD, border=CRIMSON if on else BORDER, radius=12,
                                size_hint_y=None, height=dp(48), padding=[dp(12), 0])
                row.add_widget(line_label(lab, 15, CRIMSON if on else TEXT, on or lab == tl.OTHER_COMPLAINT))
                row.bind(on_release=lambda _, l=lab: choose(l))
                listbox.add_widget(row)
            found = len(labels) - 1
            count.text = (f"{len(labels)} complaints" if not box_in.text.strip()
                          else (f"{found} found, plus 'Other complaint'" if found else "Nothing found: choose 'Other complaint' or try another word"))
            scroll.scroll_y = 1
        box_in.bind(text=fill)
        fill()
        view.open()


# ---------------------------------------------------------------- screens
class SplashScreen(Screen):
    """Full-screen brand splash (logo, spinner and tagline are part of the image). Text appears only on a load error."""
    def __init__(self, **kw):
        super().__init__(name="splash", **kw)
        root = FloatLayout()
        with root.canvas.before:
            Color(1, 1, 1, 1)
            self._r = Rectangle(pos=self.pos, size=self.size)
        self.bind(size=lambda *_: setattr(self._r, "size", self.size))
        img = os.path.join(ICONS, "splash_full.jpg")
        if os.path.exists(img):
            self.logo = Image(source=img, fit_mode="cover", size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
        else:
            hero = os.path.join(BASE, SPLASH_FILE)
            self.logo = Image(source=hero if os.path.exists(hero) else "", fit_mode="contain",
                              size_hint=(0.82, 0.32), pos_hint={"center_x": 0.5, "center_y": 0.56})
        root.add_widget(self.logo)
        self.status = WrapLabel(text="", font_size=sp(13), color=ERROR, halign="center", size_hint=(0.9, None),
                                pos_hint={"center_x": 0.5, "y": 0.04})
        root.add_widget(self.status)
        self.add_widget(root)
        self.logo.opacity = 0

    def play(self):
        Animation(opacity=1, duration=0.5).start(self.logo)


class InputScreen(Screen):
    def __init__(self, **kw):
        super().__init__(name="input", **kw)
        self.scroll = Scroll()
        self.box = BoxLayout(orientation="vertical", size_hint_y=None, padding=[dp(16), dp(14)], spacing=dp(10))
        self.box.bind(minimum_height=self.box.setter("height"))
        self.scroll.add_widget(self.box)
        self.add_widget(self.scroll)

        self.box.add_widget(heading("New assessment", "All fields are required. No patient name or ID is stored."))

        self.box.add_widget(section(1, "Age"))
        self.age = AgeField(self.update_progress)
        self.box.add_widget(self.age)

        self.box.add_widget(section(2, "Presenting complaint"))
        self.complaint = ComplaintPicker(lambda label: self._complaint_changed(None, label))
        self.box.add_widget(self.complaint)
        self.danger = Choice(tl.DANGER_OPTIONS, callback=self.update_progress)
        self.danger_box = Optional(note_card(
            "pregnancy", "Pregnancy danger sign present?",
            "Severe headache, visual disturbance, convulsion, upper abdominal pain, shortness of breath, "
            "or swelling of the face or legs.", self.danger))
        self.box.add_widget(self.danger_box)

        self.box.add_widget(section(3, "Level of response"))
        avpu_icons = {"Alert": "avpu_alert", "Voice": "avpu_voice", "Pain": "avpu_pain", "Unresponsive": "avpu_unresponsive"}
        self.avpu = Choice([(l, v, avpu_icons[l]) for l, v in tl.AVPU_OPTIONS], callback=self.update_progress, cols=2)
        self.box.add_widget(self.avpu)

        self.box.add_widget(section(4, "Arrival"))
        arr_icons = {"Walking": "arr_walking", "Assisted": "arr_assisted", "Stretcher": "arr_stretcher"}
        self.mobility = Choice([(l, v, arr_icons[l]) for l, v in tl.MOBILITY_OPTIONS], callback=self.update_progress)
        self.box.add_widget(self.mobility)

        self.box.add_widget(section(5, "Injury (trauma)"))
        self.injury = Choice(tl.INJURY_OPTIONS, callback=self.update_progress)
        self.box.add_widget(self.injury)

        self.box.add_widget(section(6, "Vital signs"))
        self.grid = GridLayout(cols=2, size_hint_y=None, spacing=dp(10), row_default_height=dp(100), row_force_default=True)
        self.grid.bind(minimum_height=self.grid.setter("height"))
        self.fields = {}
        self.order = []
        names = {"resprate": "Respiratory rate", "heartrate": "Pulse rate", "sbp": "Systolic BP", "dbp": "Diastolic BP",
                 "temperature_c": "Temperature", "o2sat": "SpO2"}
        for key, cap, unit, lo, hi in tl.FIELDS:
            f = VitalField(key, names.get(key, cap), unit, lo, hi, self.focus_next, self.update_progress)
            self.fields[key] = f
            self.order.append(key)
            self.grid.add_widget(f)
        self.box.add_widget(self.grid)
        self.box.add_widget(WrapLabel(text="If the keyboard has no decimal point, type 366 for 36.6 °C.",
                                      font_size=sp(12), color=MUTED))

        self.spo2_off = IconButton("SpO2 not available (no pulse oximeter)", "v_o2sat", fill=CARD, size=14, height=50)
        self.spo2_off.bind(on_release=lambda *_: self.toggle_spo2())
        self.box.add_widget(self.spo2_off)
        self.spo2_signs = Choice([("No signs", 0), ("Signs present", 1)], callback=self.update_progress)
        self.spo2_box = Optional(note_card(
            "warning", "Signs of low oxygen?",
            "Visible blueness of the lips or fingers, severe difficulty breathing, or confusion.", self.spo2_signs))
        self.box.add_widget(self.spo2_box)
        self.spo2_unavailable = False

        self.error = WrapLabel(text="", color=ERROR, font_size=sp(14))
        self.box.add_widget(self.error)
        prog = BoxLayout(size_hint_y=None, height=dp(18))
        self.progress_label = line_label("", 12, MUTED)
        prog.add_widget(self.progress_label)
        self.box.add_widget(prog)
        self.progress = Bar()
        self.box.add_widget(self.progress)
        self.go = flat_button("ASSESS PATIENT", colour=CRIMSON, height=58, size=18)
        self.go.bind(on_release=lambda *_: self.compute())
        self.box.add_widget(self.go)
        clear = flat_button("Clear form", colour=SOFT, height=46, size=14)
        clear.bind(on_release=lambda *_: self.reset())
        self.box.add_widget(clear)
        self.box.add_widget(Widget(size_hint_y=None, height=dp(30)))
        self.bind(width=self._relayout)
        self.update_progress()

    def _relayout(self, *_):
        self.grid.cols = 3 if self.width > dp(640) else 2

    def focus_next(self, key):
        i = self.order.index(key)
        nxt = [k for k in self.order[i + 1:] if not (k == "o2sat" and self.spo2_unavailable)]
        if nxt:
            Clock.schedule_once(lambda dt: setattr(self.fields[nxt[0]].input, "focus", True), 0.05)
        else:
            self.fields[key].input.focus = False

    def toggle_spo2(self):
        self.spo2_unavailable = not self.spo2_unavailable
        on = self.spo2_unavailable
        set_fill(self.spo2_off, CRIMSON_TINT if on else CARD)
        f = self.fields["o2sat"]
        f.input.focus = False
        f.input.text = ""
        f.input.disabled = on
        f.input.hint_text = "not available" if on else "e.g. 98"
        f.set_bg((0.94, 0.94, 0.95, 1) if on else CARD)
        self.spo2_box.show(on)
        if not on:
            self.spo2_signs.reset()
        self.update_progress()

    def _complaint_changed(self, _, text):
        show = tl.is_pregnancy_complaint(text)
        self.danger_box.show(show)
        if not show:
            self.danger.reset()
        self.update_progress()

    def update_progress(self, *_):
        if not hasattr(self, "progress"):
            return
        needed = done = 0
        for ok in (self.age.unknown or bool(self.age.text), self.complaint.text in tl._BY_LABEL, self.avpu.value is not None, self.mobility.value is not None,
                   self.injury.value is not None):
            needed += 1
            done += bool(ok)
        for k, f in self.fields.items():
            needed += 1
            if k == "o2sat" and self.spo2_unavailable:
                done += self.spo2_signs.value is not None
            else:
                done += bool(f.text)
        if tl.is_pregnancy_complaint(self.complaint.text):
            needed += 1
            done += self.danger.value is not None
        self.progress.set(done / needed)
        self.progress_label.text = f"{done} of {needed} required fields complete"

    def reset(self):
        for f in self.fields.values():
            f.input.focus = False
        self.age.reset()
        self.complaint.set(None)
        for c in (self.avpu, self.mobility, self.injury, self.danger, self.spo2_signs):
            c.reset()
        for f in self.fields.values():
            f.text = ""
        if self.spo2_unavailable:
            self.toggle_spo2()
        self.error.text = ""
        self.update_progress()
        self.scroll.scroll_y = 1

    def compute(self):
        t_tap = time.perf_counter()
        for f in self.fields.values():
            f.input.focus = False
        app = App.get_running_app()
        raw = {k: f.text for k, f in self.fields.items()}
        raw["temperature_c"] = tl.fix_temperature(raw["temperature_c"])
        self.fields["temperature_c"].text = raw["temperature_c"]
        median = tl.SPO2_MEDIAN_DEFAULT
        try:
            median = app.pipe.ml.medians.get("o2sat", median)
        except Exception:
            pass
        age, age_error = tl.check_age(self.age.text, self.age.unknown)
        values, errors = tl.build_inputs(self.complaint.text, self.avpu.value, self.mobility.value, self.injury.value,
                                         self.danger.value, raw, spo2_unavailable=self.spo2_unavailable,
                                         spo2_signs=self.spo2_signs.value, spo2_median=median)
        errors = ([age_error] if age_error else []) + list(errors or [])
        if age_error == tl.AGE_CHILD_MESSAGE:
            errors = [age_error]          # a child: the other fields do not matter, this tool should not be used
        if errors:
            self.error.text = "\n".join(errors)
            self.scroll.scroll_to(self.error, padding=dp(80), animate=False)
            return
        self.error.text = ""
        app.run_compute(values, self.complaint.text, t_tap, age)


def render_explanation(box, lines):
    card = auto_card()
    row = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(8))
    row.add_widget(Icon("info", CRIMSON, 22, pos_hint={"center_y": 0.5}))
    row.add_widget(line_label("Why this category", 16, TEXT, True))
    card.add_widget(row)
    for line in lines:
        tag, _, text = line.partition(":")
        if tag == "T":
            card.add_widget(WrapLabel(text=text, font_size=sp(15), bold=True))
        elif tag == "B":
            card.add_widget(WrapLabel(text="•  " + text, font_size=sp(14)))
        elif tag in ("N", "S"):
            card.add_widget(WrapLabel(text=text, font_size=sp(12 if tag == "S" else 13), color=MUTED))
    box.add_widget(card)


def vitals_grid(v, measured_spo2=True):
    """Small cards with the readings that went into the decision."""
    grid = GridLayout(cols=3, size_hint_y=None, spacing=dp(8), row_default_height=dp(78), row_force_default=True)
    grid.bind(minimum_height=grid.setter("height"))
    items = [("resprate", "Resp rate", f"{v['resprate']:g}", "/min"), ("heartrate", "Pulse", f"{v['heartrate']:g}", "/min"),
             ("sbp", "Blood pressure", f"{v['sbp']:g}/{v['dbp']:g}", ""), ("temperature_c", "Temp", f"{v['temperature_c']:g}", "°C"),
             ("o2sat", "SpO2", f"{v['o2sat']:g}", "%" + ("" if measured_spo2 else "*"))]
    for key, name, value, unit in items:
        c = Card(orientation="vertical", padding=[dp(6), dp(6)], spacing=0)
        c.add_widget(Icon("v_" + key, CRIMSON, 20, pos_hint={"center_x": 0.5}))
        c.add_widget(line_label(f"{value}{unit}", 15, TEXT, True, halign="center"))
        c.add_widget(line_label(name, 11, MUTED, halign="center"))
        grid.add_widget(c)
    return grid


class ResultScreen(Screen):
    def __init__(self, **kw):
        super().__init__(name="result", **kw)
        self.scroll = Scroll()
        self.add_widget(self.scroll)

    def _place(self, box):
        """Shows new content in a NEW scroll area. Re-using the old one kept its previous scroll position, which could
        leave the view scrolled past the new content (a blank page)."""
        self.remove_widget(self.scroll)
        self.scroll = Scroll()
        self.scroll.add_widget(box)
        self.add_widget(self.scroll)

    def _box(self):
        box = BoxLayout(orientation="vertical", size_hint_y=None, padding=[dp(16), dp(14)], spacing=dp(12))
        box.bind(minimum_height=box.setter("height"))
        return box

    def _banner(self, box, cat, severity, line):
        fg = CATEGORY_TEXT[cat]
        big = Card(bg=CATEGORY_COLOUR[cat], border=None, radius=20, orientation="horizontal", size_hint_y=None,
                   height=dp(150), padding=[dp(16), dp(12)], spacing=dp(14))
        big.add_widget(Icon(CATEGORY_ICON[cat], fg, 56, pos_hint={"center_y": 0.5}))
        col = BoxLayout(orientation="vertical")
        col.add_widget(line_label(cat.upper(), 28, fg, True))
        col.add_widget(line_label(CATEGORY_LINE[cat], 14, fg))
        col.add_widget(line_label(f"Severity {severity:.0f} / 100" if severity is not None else "", 13, fg))
        col.add_widget(line_label(line, 14, fg, True))
        big.add_widget(col)
        box.add_widget(big)

    def _override_note(self, box, e):
        text = tl.override_line(e)
        if text:
            card = auto_card(bg=CRIMSON_TINT, border=CRIMSON, radius=14, padding=[dp(12), dp(10)], spacing=dp(4))
            row = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(8))
            row.add_widget(Icon("override", CRIMSON, 22, pos_hint={"center_y": 0.5}))
            row.add_widget(line_label("Clinician override", 15, CRIMSON, True))
            card.add_widget(row)
            card.add_widget(WrapLabel(text=text.replace("Clinician override: ", ""), font_size=sp(14), color=CRIMSON))
            box.add_widget(card)

    def show(self, pending):
        app = App.get_running_app()
        r, v = pending["result"], pending["values"]
        ov = pending.get("override") or {}
        final = ov.get("category") or r["category"]
        waiting = app.store.waiting()
        probe = {"category": final, "severity": r["severity"], "arrival_ts": time.time()}
        pos = tl.position_if_added(probe, waiting)
        box = self._box()
        box.add_widget(heading("Assessment result",
                               f"{pending['complaint']}  ·  {tl.age_text(pending.get('age'))}  ·  {time.strftime('%H:%M')}"))
        self._banner(box, final, r["severity"], f"Queue position if logged: #{pos} of {len(waiting) + 1}")
        self._override_note(box, dict(ov, system_category=r["category"]))
        box.add_widget(caption("READINGS USED" + ("   (* SpO2 estimated)" if v.get("o2sat_missing") else "")))
        box.add_widget(vitals_grid(v, not v.get("o2sat_missing")))
        render_explanation(box, pending["explanation"])
        box.add_widget(WrapLabel(text="Preliminary decision support. The attending clinician confirms every decision.",
                                 font_size=sp(12), color=MUTED))
        change = IconButton("Override category", "override", fill=CARD, height=50, size=15)
        change.bind(on_release=lambda *_: app.ask_override(r["category"], final, ov, app.set_pending_override))
        box.add_widget(change)
        row = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(10))
        back = flat_button("Edit inputs", colour=SOFT, height=56)
        back.bind(on_release=lambda *_: app.show("input"))
        ok = flat_button("Confirm and log", colour=CRIMSON, height=56)
        ok.bind(on_release=lambda *_: app.confirm_log())
        row.add_widget(back)
        row.add_widget(ok)
        box.add_widget(row)
        box.add_widget(Widget(size_hint_y=None, height=dp(30)))
        self._place(box)

    def show_entry(self, e, back_to):
        app = App.get_running_app()
        box = self._box()
        waiting = tl.ranked(app.store.waiting())
        pos = next((i for i, w in enumerate(waiting, 1) if w["id"] == e["id"]), None)
        status = f"Queue position now: #{pos} of {len(waiting)}" if pos else "Seen by a clinician"
        box.add_widget(heading(f"Patient {e['seq']}", f"{e['complaint']}  ·  {tl.age_text(e.get('age'))}  ·  "
                                                      f"assessed {e['arrival'][11:16]}  ·  session {e['session_no']}"))
        self._banner(box, e["category"], e["severity"], status)
        self._override_note(box, e)
        est = (e.get("o2sat_source") or "measured") != "measured"
        box.add_widget(caption("READINGS USED" + ("   (* SpO2 estimated)" if est else "")))
        box.add_widget(vitals_grid(e, not est))
        box.add_widget(WrapLabel(text=tl.readings_text(e), font_size=sp(12), color=MUTED))
        lines = e["explanation"].split("\n") if e.get("explanation") else ["N:No explanation was saved for this older record."]
        render_explanation(box, lines)
        if e["status"] == "waiting":
            system = e.get("system_category") or e["category"]
            change = IconButton("Override category", "override", fill=CARD, height=50, size=15)
            change.bind(on_release=lambda *_: app.ask_override(
                system, e["category"], e, lambda fields: app.set_entry_override(e["id"], fields, back_to)))
            box.add_widget(change)
        row = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(10))
        b = flat_button("Back", colour=SOFT, height=56)
        b.bind(on_release=lambda *_: app.show(back_to))
        row.add_widget(b)
        if e["status"] == "waiting":
            s = flat_button("Mark as seen", colour=CRIMSON, height=56)
            s.bind(on_release=lambda *_: app.ask_seen(e["id"], e["seq"], then=back_to))
            row.add_widget(s)
        box.add_widget(row)
        box.add_widget(Widget(size_hint_y=None, height=dp(30)))
        self._place(box)


def patient_card(e, app, back_to, pos=None, now=None, compact=False):
    """Queue and log card: category stripe, patient number, complaint, time, category pill, waiting time."""
    cat = e["category"]
    card = ClickCard(orientation="horizontal", size_hint_y=None, height=dp(64 if compact else 84),
                     padding=[0, 0, dp(10), 0], spacing=dp(10))
    card.bind(on_release=lambda *_: app.open_entry(e["id"], back_to))
    card.add_widget(Card(bg=CATEGORY_COLOUR[cat], border=None, radius=6, size_hint_x=None, width=dp(8)))
    if pos is not None:
        chip = Card(bg=CATEGORY_COLOUR[cat], border=None, radius=12, size_hint=(None, None), size=(dp(48), dp(48)),
                    pos_hint={"center_y": 0.5})
        chip.add_widget(Label(text=f"#{pos}", bold=True, font_size=sp(18), color=CATEGORY_TEXT[cat]))
        card.add_widget(chip)
    mid = BoxLayout(orientation="vertical", padding=[0, dp(8)])
    status = "" if e["status"] == "waiting" else "  ·  seen"
    age = "" if e.get("age") is None else f"  ·  {e['age']} y"
    over = bool(e.get("override_category"))
    mid.add_widget(line_label(f"Patient {e['seq']}{age}{status}", 15, TEXT, True))
    if compact:
        mid.add_widget(line_label(("Override  ·  " if over else "") + e["complaint"], 13, CRIMSON if over else MUTED))
    else:
        mid.add_widget(line_label(e["complaint"], 13, MUTED))
        mid.add_widget(line_label(("Override  ·  " if over else "Assessed ") + e["arrival"][11:16], 12, CRIMSON if over else MUTED))
    card.add_widget(mid)
    right = BoxLayout(orientation="vertical", size_hint_x=None, width=dp(104), padding=[0, dp(8)], spacing=dp(4))
    pr = BoxLayout(size_hint_y=None, height=dp(24))
    pr.add_widget(Widget())
    pr.add_widget(Pill(cat, CATEGORY_COLOUR[cat], CATEGORY_TEXT[cat], size=11))
    right.add_widget(pr)
    if now is not None and e["status"] == "waiting":
        right.add_widget(line_label(f"{int((now - e['arrival_ts']) // 60)} min", 18, TEXT, True, halign="right"))
    elif compact:
        right.add_widget(line_label(e["arrival"][11:16], 13, MUTED, halign="right"))
    card.add_widget(right)
    return card


class QueueScreen(Screen):
    def __init__(self, **kw):
        super().__init__(name="queue", **kw)
        outer = BoxLayout(orientation="vertical", padding=[dp(16), dp(14), dp(16), 0], spacing=dp(10))
        outer.add_widget(heading("Patient queue", "Highest priority first. Tap a patient to re-read the explanation.", icon="nav_queue"))
        self.chips = Chips(self.refresh)
        outer.add_widget(self.chips)
        self.scroll = Scroll()
        outer.add_widget(self.scroll)
        self.add_widget(outer)

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self, *_):
        app = App.get_running_app()
        waiting = tl.ranked(app.store.waiting())
        box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10))
        box.bind(minimum_height=box.setter("height"))
        shown = [(i, e) for i, e in enumerate(waiting, 1) if self.chips.value in ("All", e["category"])]
        extra = "" if self.chips.value == "All" else f"  ·  {len(shown)} {self.chips.value}"
        box.add_widget(line_label(f"{len(waiting)} waiting{extra}", 13, MUTED, True, height=20))
        if not shown:
            empty = auto_card(padding=dp(24), spacing=dp(8))
            empty.add_widget(Icon("empty", (0.75, 0.75, 0.78, 1), 64, pos_hint={"center_x": 0.5}))
            empty.add_widget(WrapLabel(text="No patients waiting." if not waiting else "No patients in this category.",
                                       font_size=sp(15), color=MUTED, halign="center"))
            box.add_widget(empty)
        now = time.time()
        for pos, e in shown:
            holder = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(124), spacing=dp(4))
            holder.add_widget(patient_card(e, app, "queue", pos=pos, now=now))
            seen = IconButton("Mark as seen", "check", fill=SOFT, height=36, size=13)
            seen.bind(on_release=lambda _, eid=e["id"], s=e["seq"]: app.ask_seen(eid, s))
            holder.add_widget(seen)
            box.add_widget(holder)
        box.add_widget(Widget(size_hint_y=None, height=dp(24)))
        self.scroll.clear_widgets()
        self.scroll.add_widget(box)


class LogScreen(Screen):
    def __init__(self, **kw):
        super().__init__(name="log", **kw)
        outer = BoxLayout(orientation="vertical", padding=[dp(16), dp(14), dp(16), 0], spacing=dp(10))
        outer.add_widget(heading("Assessment log", "Everything logged in this session. Tap a record to re-read it.", icon="nav_log"))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        b1 = IconButton("Export CSV", "download", fill=CRIMSON, fg=WHITE, height=48, size=14)
        b1.bind(on_release=lambda *_: App.get_running_app().export_csv(self.chips.value))
        b2 = IconButton("Share as text", "share", fill=SOFT, height=48, size=14)
        b2.bind(on_release=lambda *_: App.get_running_app().share_log(self.chips.value))
        row.add_widget(b1)
        row.add_widget(b2)
        outer.add_widget(row)
        self.chips = Chips(self.refresh)
        outer.add_widget(self.chips)
        self.status = WrapLabel(text="", font_size=sp(12), color=MUTED)
        outer.add_widget(self.status)
        self.summary = WrapLabel(text="", font_size=sp(12), color=MUTED)
        outer.add_widget(self.summary)
        self.scroll = Scroll()
        outer.add_widget(self.scroll)
        self.add_widget(outer)

    def on_pre_enter(self, *_):
        self.status.text = ""
        self.refresh()

    def refresh(self, *_):
        app = App.get_running_app()
        entries = app.store.session_entries()
        shown = [e for e in entries if self.chips.value in ("All", e["category"])]
        box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        box.bind(minimum_height=box.setter("height"))
        for e in shown:
            box.add_widget(patient_card(e, app, "log", compact=True))
        if not shown:
            box.add_widget(WrapLabel(text="Nothing logged in this category yet.", font_size=sp(14), color=MUTED))
        box.add_widget(Widget(size_hint_y=None, height=dp(24)))
        self.scroll.clear_widgets()
        self.scroll.add_widget(box)
        taps = [e["tap_to_result_ms"] for e in entries if e["tap_to_result_ms"] is not None]
        what = "" if self.chips.value == "All" else f" Export and Share include only {self.chips.value}."
        if taps:
            self.summary.text = (f"Session {app.store.session_id}: {len(entries)} logged. Time from pressing ASSESS PATIENT to the "
                                 f"result: mean {sum(taps) / len(taps):.0f} ms, longest {max(taps):.0f} ms.{what}")
        else:
            self.summary.text = f"Session {app.store.session_id}: nothing logged yet.{what}"


def settings_card(icon, title):
    card = auto_card()
    row = BoxLayout(size_hint_y=None, height=dp(28), spacing=dp(10))
    row.add_widget(Icon(icon, CRIMSON, 24, pos_hint={"center_y": 0.5}))
    row.add_widget(line_label(title, 16, TEXT, True))
    card.add_widget(row)
    return card


def text_box(hint, password=False, number=False):
    return TextInput(hint_text=hint, password=password, multiline=False, input_filter="int" if number else None,
                     input_type="number" if number else "text", size_hint_y=None, height=dp(46),
                     background_normal="", background_active="", background_color=BG, foreground_color=TEXT,
                     cursor_color=CRIMSON, padding=[dp(12), dp(12)])


class SettingsScreen(Screen):
    def __init__(self, **kw):
        super().__init__(name="settings", **kw)
        scroll = Scroll()
        self.box = BoxLayout(orientation="vertical", size_hint_y=None, padding=[dp(16), dp(14)], spacing=dp(12))
        self.box.bind(minimum_height=self.box.setter("height"))
        scroll.add_widget(self.box)
        self.add_widget(scroll)
        self.box.add_widget(heading("Settings", icon="nav_settings"))

        about = Card(orientation="horizontal", size_hint_y=None, height=dp(96), padding=dp(14), spacing=dp(14))
        ip = os.path.join(BASE, ICON_FILE)
        about.add_widget(Image(source=ip if os.path.exists(ip) else "", size_hint=(None, None), size=(dp(64), dp(64)),
                               pos_hint={"center_y": 0.5}, fit_mode="contain"))
        col = BoxLayout(orientation="vertical", padding=[0, dp(6)])
        col.add_widget(line_label("EdgeTriage", 18, TEXT, True))
        self.about_sub = line_label("", 12, MUTED)
        col.add_widget(self.about_sub)
        col.add_widget(line_label("Offline triage decision support", 12, MUTED))
        about.add_widget(col)
        self.box.add_widget(about)

        s = settings_card("session", "Session")
        self.session_info = WrapLabel(text="", font_size=sp(13), color=MUTED)
        s.add_widget(self.session_info)
        b = flat_button("Start new session (new shift)", colour=TEXT, height=48, size=14)
        b.bind(on_release=lambda *_: App.get_running_app().ask_new_session())
        s.add_widget(b)
        self.box.add_widget(s)

        d = settings_card("pin", "Administrator")
        d.add_widget(WrapLabel(text="Default PIN 1234. Change it before any real use.", font_size=sp(12), color=MUTED))
        self.pin = text_box("Current PIN", password=True, number=True)
        d.add_widget(self.pin)
        c = flat_button("Clear this session's log", colour=SOFT, height=46, size=14)
        c.bind(on_release=lambda *_: App.get_running_app().ask_clear())
        d.add_widget(c)
        self.new_pin = text_box("New PIN (4 to 8 digits)", password=True, number=True)
        d.add_widget(self.new_pin)
        cp = flat_button("Change PIN", colour=SOFT, height=46, size=14)
        cp.bind(on_release=lambda *_: App.get_running_app().change_pin())
        d.add_widget(cp)
        self.pin_msg = WrapLabel(text="", font_size=sp(12), color=MUTED)
        d.add_widget(self.pin_msg)
        self.box.add_widget(d)

        m = settings_card("verify", "Model and verification")
        self.model_info = WrapLabel(text="", font_size=sp(13), color=MUTED)
        m.add_widget(self.model_info)
        t = flat_button("Run self-test (328 stored cases)", colour=SOFT, height=46, size=14)
        t.bind(on_release=lambda *_: App.get_running_app().run_self_test())
        m.add_widget(t)
        self.self_test_out = WrapLabel(text="", font_size=sp(12), color=TEXT)
        m.add_widget(self.self_test_out)
        self.box.add_widget(m)

        sy = settings_card("share", "Sync endpoint (reserved)")
        sy.add_widget(WrapLabel(text="Not used in this version. Patient data are never sent anywhere.", font_size=sp(12), color=MUTED))
        self.sync = text_box("Institutional server address, if one becomes available")
        self.sync.bind(text=lambda _, txt: App.get_running_app().store.set_setting("sync_endpoint", txt))
        sy.add_widget(self.sync)
        self.box.add_widget(sy)

        dv = settings_card("info", "Device and privacy")
        self.device = WrapLabel(text="", font_size=sp(12), color=MUTED)
        dv.add_widget(self.device)
        dv.add_widget(WrapLabel(text="No patient identifiers are collected. Data stay on this device until exported. "
                                     "Research prototype: not a medical device, not validated on live patients.",
                                font_size=sp(12), color=MUTED))
        dv.add_widget(WrapLabel(text="Icons: Material Symbols (Google), Apache License 2.0.", font_size=sp(11), color=MUTED))
        self.box.add_widget(dv)
        self.box.add_widget(Widget(size_hint_y=None, height=dp(30)))

    def on_pre_enter(self, *_):
        app = App.get_running_app()
        self.sync.text = app.store.get_setting("sync_endpoint", "")
        self.about_sub.text = f"Version {tl.APP_VERSION}"
        n_session, n_all = len(app.store.session_entries()), len(app.store.all_entries())
        self.session_info.text = (f"Session {app.store.session_id}: {n_session} record(s), {len(app.store.waiting())} waiting. "
                                  f"{n_all} record(s) stored in total.")
        self.model_info.text = (f"Model and rules: {app.model_version}. XGBoost model with a fuzzy-logic rule base, running on "
                                f"this phone with NumPy. Status: {'loaded' if app.pipe else 'not loaded'}.")
        self.device.text = app.device_text()


class NavBar(BoxLayout):
    """White bottom bar: icon over label; the active tab is a crimson pill."""
    def __init__(self, app, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(66), padding=[dp(8), dp(6)], spacing=dp(6), **kw)
        with self.canvas.before:
            Color(*CARD)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            Color(*BORDER)
            self._top = Line(points=[0, 0, 0, 0], width=dp(1))
        self.bind(pos=self._u, size=self._u)
        self.tabs = {}
        for name, label, icon in (("input", "Input", "nav_input"), ("queue", "Queue", "nav_queue"),
                                  ("log", "Log", "nav_log"), ("settings", "Settings", "nav_settings")):
            t = ClickCard(bg=CARD, border=None, radius=16, orientation="vertical", padding=[0, dp(4)], spacing=0)
            t.icon = Icon(icon, MUTED, 24, pos_hint={"center_x": 0.5})
            t.lab = Label(text=label, font_size=sp(12), bold=True, color=MUTED, size_hint_y=None, height=dp(18))
            t.add_widget(t.icon)
            t.add_widget(t.lab)
            t.bind(on_release=lambda _, n=name: app.show(n))
            self.tabs[name] = t
            self.add_widget(t)

    def _u(self, *_):
        self._bg.pos, self._bg.size = self.pos, self.size
        self._top.points = [self.x, self.top, self.right, self.top]

    def highlight(self, name):
        for n, t in self.tabs.items():
            on = n == name
            t.set_bg(CRIMSON if on else CARD)
            t.icon.color = WHITE if on else MUTED
            t.lab.color = WHITE if on else MUTED


class Header(BoxLayout):
    """Crimson header: logo mark, then the name with the session line under it; Offline ready pill on the right.
    The name is never cut short: on narrow phones or with large system text it steps down in size, and the pill
    shortens to 'Offline'."""
    def __init__(self, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(62), padding=[dp(14), dp(6)], spacing=dp(10), **kw)
        with self.canvas.before:
            Color(*CRIMSON)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda *_: setattr(self._bg, "pos", self.pos), size=lambda *_: setattr(self._bg, "size", self.size))
        mp = os.path.join(BASE, MARK_FILE)
        self._mark = dp(40) if os.path.exists(mp) else 0
        if self._mark:
            self.add_widget(Image(source=mp, fit_mode="contain", size_hint_x=None, width=self._mark))
        left = BoxLayout(orientation="vertical", spacing=0)
        self.name_label = Label(text="EdgeTriage", font_size=sp(20), bold=True, color=WHITE, halign="left", valign="bottom")
        self.name_label.bind(size=lambda w, sz: setattr(w, "text_size", sz))
        left.add_widget(self.name_label)
        self.sub = line_label("", 12, (1, 1, 1, 0.85))
        left.add_widget(self.sub)
        self.add_widget(left)
        self.pill_box = BoxLayout(orientation="vertical", size_hint_x=None)
        self.pill_box.add_widget(Widget())
        self.pill = Pill("Offline ready", (1, 1, 1, 0.18), WHITE, dot=GREEN, size=11)
        self.pill_box.add_widget(self.pill)
        self.pill_box.add_widget(Widget())
        self.add_widget(self.pill_box)
        self.pill.bind(width=lambda *_: setattr(self.pill_box, "width", self.pill.width))
        self.bind(width=self._fit)
        self.sub.bind(text=self._fit)

    @staticmethod
    def _text_width(text, size, bold=True):
        lab = CoreLabel(text=text or " ", font_size=sp(size), bold=bold)
        lab.refresh()
        return lab.texture.size[0]

    def _fit(self, *_):
        if self.width <= 1:
            return
        sub_w = self._text_width(self.sub.text, 12, bold=False)
        for compact in (False, True):
            self.pill.lab.text = "Offline" if compact else "Offline ready"
            pill_w = self._text_width(self.pill.lab.text, 11) + dp(33)
            room = self.width - dp(28) - self._mark - dp(10) * (2 if self._mark else 1) - pill_w
            if sub_w + dp(10) > room and not compact:
                continue
            for size in (20, 18, 16):
                if self._text_width("EdgeTriage", size) + dp(4) <= room:
                    self.name_label.font_size = sp(size)
                    return
        self.name_label.font_size = sp(15)


class EdgeTriageApp(App):
    title = "EdgeTriage"

    def build(self):
        Window.clearcolor = BG
        Window.softinput_mode = "below_target"   # the form slides up so the box being typed in stays above the keyboard
        Window.bind(keyboard_height=self._keyboard)
        self.store = Store(os.path.join(self.user_data_dir, "edgetriage.db"))
        self.pipe = None
        self.model_version = "not loaded"
        self.pending = None
        root = BoxLayout(orientation="vertical")
        self.top = Header()
        self.sm = ScreenManager(transition=NoTransition())
        self.splash = SplashScreen()
        self.screens = {"input": InputScreen(), "result": ResultScreen(), "queue": QueueScreen(), "log": LogScreen(),
                        "settings": SettingsScreen()}
        self.sm.add_widget(self.splash)
        for s in self.screens.values():
            self.sm.add_widget(s)
        self.nav = NavBar(self)
        holder = RelativeLayout()      # the screen manager sits at (0, 0) inside it; otherwise the fade transition
        holder.add_widget(self.sm)     # draws screens shifted down by the header height
        root.add_widget(self.top)
        root.add_widget(holder)
        root.add_widget(self.nav)
        self._hide_chrome()
        self.sm.current = "splash"
        Window.bind(on_keyboard=self._keys)
        return root

    def _keyboard(self, _, h):
        """Hide the navigation bar while the phone keyboard is open, so it never covers keys."""
        if self.sm.current == "splash":
            return
        if h > 0:
            self.nav.opacity, self.nav.height, self.nav.disabled = 0, 0, True
        else:
            self.nav.opacity, self.nav.height, self.nav.disabled = 1, dp(66), False

    def _hide_chrome(self):
        self.top.opacity, self.top.height = 0, 0
        self.nav.opacity, self.nav.height, self.nav.disabled = 0, 0, True

    def on_start(self):
        self.splash.play()
        self._t_start = time.time()
        Clock.schedule_once(self._load, 0.5)
        Clock.schedule_interval(lambda dt: self._tick(), 30)

    def _load(self, dt):
        try:
            from app_pipeline import AppPipeline
            self.pipe = AppPipeline(os.path.join(BASE, "ml_params.json"), os.path.join(BASE, "fuzzy_params.json"))
            self.model_version = self.pipe.fuzzy.version
            Clock.schedule_once(self._enter, max(0.0, 1.8 - (time.time() - self._t_start)))
        except Exception:
            self.splash.status.text = "Could not load the model:\n" + traceback.format_exc(limit=2)

    def _enter(self, dt):
        self.top.opacity, self.top.height = 1, dp(62)
        self.nav.opacity, self.nav.height, self.nav.disabled = 1, dp(66), False
        self.show("input")

    def show(self, name):
        self.sm.current = name
        self.nav.highlight(name if name != "result" else "input")
        self.refresh_header()

    def refresh_header(self):
        self.top.sub.text = f"Session {self.store.session_id}  ·  {len(self.store.waiting())} waiting"

    def _tick(self):
        if self.sm.current == "queue":
            self.screens["queue"].refresh()
        if self.sm.current != "splash":
            self.refresh_header()

    def _keys(self, window, key, *args):
        if key == 27 and self.sm.current not in ("splash", "input"):
            self.show("input")
            return True
        return False

    def device_text(self):
        lines = [f"Window {Window.width} x {Window.height} px, density {Metrics.density:.2f}"]
        try:
            from jnius import autoclass
            Build = autoclass("android.os.Build")
            Version = autoclass("android.os.Build$VERSION")
            lines.append(f"Device {Build.MANUFACTURER} {Build.MODEL}, Android {Version.RELEASE} (API {Version.SDK_INT})")
        except Exception as e:
            lines.append(f"Device details only available on the phone ({type(e).__name__})")
        return "\n".join(lines)

    def popup(self, title, message, on_yes, yes_text="Yes"):
        content = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        content.add_widget(WrapLabel(text=message, font_size=sp(15), color=WHITE))
        row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
        pop = Popup(title=title, content=content, size_hint=(0.9, None), height=dp(250), auto_dismiss=True,
                    separator_color=CRIMSON)
        no = flat_button("Cancel", height=50, size=14)
        no.bind(on_release=lambda *_: pop.dismiss())
        yes = flat_button(yes_text, colour=CRIMSON, height=50, size=14)
        yes.bind(on_release=lambda *_: (pop.dismiss(), on_yes()))
        row.add_widget(no)
        row.add_widget(yes)
        content.add_widget(row)
        pop.open()

    def run_compute(self, values, complaint, t_tap, age=None):
        if self.pipe is None:
            self.screens["input"].error.text = "The model did not load. Restart the app."
            return
        t0 = time.perf_counter()
        try:
            result = self.pipe.decide(values)
            ml = result["ml_score"]
            try:
                _, firing = self.pipe.fuzzy.infer(tl.fuzzy_inputs(values, ml))
            except Exception:
                firing = []
        except Exception:
            self.screens["input"].error.text = "Calculation failed:\n" + traceback.format_exc(limit=1)
            return
        decision_ms = (time.perf_counter() - t0) * 1000
        if result["category"] == "NO VERDICT":
            self.screens["input"].error.text = ("No rule produced a verdict for these readings. Triage this patient on paper "
                                                "and report the readings to the developer.")
            return
        result["override_indices"] = list(getattr(self.pipe.fuzzy, "immediate_rule_indices", []))
        cat, note = tl.apply_app_floor(result["category"], values.get("flag"))
        if note:
            result["category"] = cat
            result.setdefault("notes", []).append(note)
        plain = {"psychiatric complaint floor": "Psychiatric complaints are never rated below Very Urgent, whatever the vital signs.",
                 "named complaint floor": "Chest pain, headache and abdominal pain are never rated below Urgent, whatever the vital signs.",
                 "pregnancy blood pressure floor": "In pregnancy, blood pressure of 160/110 or more is at least Very Urgent; with a danger sign, or systolic 180 or more, it is Immediate."}
        result["notes"] = [plain.get(n, n) for n in result.get("notes", [])]
        try:
            lines = tl.explain(list(self.pipe.fuzzy.rules), firing, values, result)
        except Exception:
            lines = [f"T:{result['category']} (severity {result['severity'] or 0:.0f} / 100)."]
            lines += [f"B:{t}" for _, t in result.get("top_rules", [])]
            lines += ["N:" + n for n in result.get("notes", [])]
            lines.append(f"N:The model's concern score is {result['ml_score']:.2f} (0 is low concern, 1 is high concern).")
        note = (f"N:Age: {tl.age_text(age)}. Age is recorded for the clinician; it does not change the category in this "
                "version.")
        lines.insert(len(lines) - 1 if lines and lines[-1].startswith("S:") else len(lines), note)
        self.pending = dict(values=values, complaint=complaint, result=result, decision_ms=decision_ms, t_tap=t_tap,
                            tap_ms=None, explanation=lines, age=age, override=None)
        self.screens["result"].show(self.pending)
        self.show("result")
        Clock.schedule_once(self._stamp_tap, 0)

    def _stamp_tap(self, dt):
        if self.pending is not None and self.pending["tap_ms"] is None:
            self.pending["tap_ms"] = (time.perf_counter() - self.pending["t_tap"]) * 1000

    def confirm_log(self):
        p = self.pending
        if not p:
            return
        self.store.add_entry(p["values"], p["result"], p["complaint"], p["decision_ms"], p["tap_ms"], self.model_version,
                             explanation="\n".join(p["explanation"]), age=p.get("age"), override=p.get("override"))
        self.pending = None
        self.screens["input"].reset()
        self.show("queue")

    def set_pending_override(self, fields):
        if self.pending is None:
            return
        self.pending["override"] = fields if fields.get("override_category") else None
        self.screens["result"].show(self.pending)

    def set_entry_override(self, entry_id, fields, back_to):
        self.store.set_override(entry_id, fields)
        self.refresh_header()
        self.open_entry(entry_id, back_to)

    def ask_override(self, system_category, current, prior, on_save):
        """The clinician chooses the category and gives a reason. EdgeTriage's own category is always kept in the log."""
        view = ModalView(size_hint=(0.94, 0.9), pos_hint={"center_x": 0.5, "top": 0.97}, background="",
                         background_color=(0, 0, 0, 0), auto_dismiss=False)
        card = Card(orientation="vertical", padding=dp(14), spacing=dp(10), radius=18)
        scroll = Scroll()
        box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10))
        box.bind(minimum_height=box.setter("height"))
        box.add_widget(heading("Override category", f"EdgeTriage decided: {system_category}", icon="override"))
        box.add_widget(caption("CATEGORY YOU DECIDE ON"))
        cats = Choice([(c, c) for c in reversed(tl.CATEGORIES)], cols=2, height=50)
        cats.value = current
        cats._paint()
        box.add_widget(cats)
        box.add_widget(caption("REASON"))
        reasons = Choice([(r, r) for r in tl.OVERRIDE_REASONS], cols=1, height=46)
        if (prior or {}).get("override_reason") in tl.OVERRIDE_REASONS:
            reasons.value = prior["override_reason"]
            reasons._paint()
        box.add_widget(reasons)
        note = TextInput(hint_text="Short note (optional; needed for Other). No names or hospital numbers.",
                         text=(prior or {}).get("override_note") or "", multiline=False, size_hint_y=None, height=dp(48),
                         background_normal="", background_active="", background_color=BG, foreground_color=TEXT,
                         cursor_color=CRIMSON, padding=[dp(12), dp(13)], font_size=sp(14))
        note.bind(text=lambda w, t: setattr(w, "text", t[:tl.NOTE_MAX]) if len(t) > tl.NOTE_MAX else None)
        box.add_widget(note)
        box.add_widget(WrapLabel(text=f"Choosing {system_category} again removes the override. The log keeps EdgeTriage's own "
                                      "category, the one you chose and your reason.", font_size=sp(12), color=MUTED))
        err = WrapLabel(text="", font_size=sp(13), color=ERROR)
        box.add_widget(err)
        scroll.add_widget(box)
        card.add_widget(scroll)
        row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        cancel = flat_button("Cancel", colour=SOFT, height=52, size=15)
        cancel.bind(on_release=lambda *_: (setattr(note, "focus", False), view.dismiss()))
        save = flat_button("Save", colour=CRIMSON, height=52, size=15)

        def do_save(*_):
            fields, problem = tl.check_override(system_category, cats.value, reasons.value, note.text)
            if problem:
                err.text = problem
                scroll.scroll_to(err, animate=False)
                return
            note.focus = False
            view.dismiss()
            on_save(fields)
        save.bind(on_release=do_save)
        row.add_widget(cancel)
        row.add_widget(save)
        card.add_widget(row)
        view.add_widget(card)
        view.open()

    def open_entry(self, entry_id, back_to):
        e = self.store.get_entry(entry_id)
        if e:
            self.screens["result"].show_entry(e, back_to)
            self.sm.current = "result"
            self.nav.highlight(back_to)

    def ask_seen(self, entry_id, seq, then=None):
        def go():
            self.store.mark_seen(entry_id)
            self.refresh_header()
            self.show(then or "queue")
            if (then or "queue") == "queue":
                self.screens["queue"].refresh()
        self.popup("Mark as seen", f"Patient {seq} has been seen by a clinician and leaves the queue?", go)

    def ask_new_session(self):
        def go():
            self.store.new_session()
            self.refresh_header()
            self.screens["queue"].refresh()
            self.screens["settings"].on_pre_enter()
        self.popup("New session", "Start a new session? Patients still waiting stay in the saved log but leave the queue.", go)

    def change_pin(self):
        st = self.screens["settings"]
        cur, new = st.pin.text, st.new_pin.text
        if cur != self.store.get_setting("admin_pin", "1234"):
            st.pin_msg.text = "The current PIN is wrong, so the PIN was not changed."
        elif not (new.isdigit() and 4 <= len(new) <= 8):
            st.pin_msg.text = "The new PIN must be 4 to 8 digits."
        else:
            self.store.set_setting("admin_pin", new)
            st.pin_msg.text = "PIN changed. Keep it somewhere safe: it cannot be recovered from the app."
        st.pin.text = st.new_pin.text = ""

    def ask_clear(self):
        st = self.screens["settings"]
        if st.pin.text != self.store.get_setting("admin_pin", "1234"):
            st.pin_msg.text = "Wrong PIN. (The default PIN is 1234: change it before any real use.)"
            return
        st.pin.text = ""
        self.popup("Clear log", "Delete every entry of THIS session? This cannot be undone. Export first.",
                   lambda: (self.store.clear_session(), self.refresh_header(), st.on_pre_enter()), yes_text="Delete")

    def external_dir(self):
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            d = activity.getExternalFilesDir(None)
            if d is not None:
                return d.getAbsolutePath()
        except Exception:
            pass
        return self.user_data_dir

    def download_dir(self):
        try:
            from jnius import autoclass
            Environment = autoclass("android.os.Environment")
            return Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS).getAbsolutePath()
        except Exception:
            return None

    def _entries_for(self, category):
        entries = self.store.all_entries()
        return entries if category in (None, "All") else [e for e in entries if e["category"] == category]

    def export_csv(self, category="All"):
        entries = self._entries_for(category)
        tag = "" if category in (None, "All") else "_" + category.lower().replace(" ", "_")
        name = f"edgetriage_log{tag}_" + time.strftime("%Y%m%d_%H%M%S") + ".csv"
        text = tl.csv_text(entries)
        what = "all categories" if category in (None, "All") else category
        tried = []
        for folder, where in ((self.download_dir(), "your phone's Download folder (My Files > Download)"),
                              (self.external_dir(), "the app's own folder")):
            if not folder:
                continue
            path = os.path.join(folder, name)
            try:
                with open(path, "w", newline="") as f:
                    f.write(text)
                self.screens["log"].status.text = f"Saved {len(entries)} rows ({what}, all sessions) as {name} in {where}."
                return
            except Exception as e:
                tried.append(f"{folder}: {e}")
        self.screens["log"].status.text = "Export failed. Use 'Share as text' instead.\n" + "\n".join(tried)

    def share_log(self, category="All"):
        text = tl.csv_text(self._entries_for(category))
        try:
            from jnius import autoclass, cast
            Intent = autoclass("android.content.Intent")
            String = autoclass("java.lang.String")
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            intent = Intent()
            intent.setAction(Intent.ACTION_SEND)
            intent.setType("text/plain")
            intent.putExtra(Intent.EXTRA_SUBJECT, cast("java.lang.CharSequence", String("EdgeTriage log")))
            intent.putExtra(Intent.EXTRA_TEXT, cast("java.lang.CharSequence", String(text)))
            activity.startActivity(Intent.createChooser(intent, cast("java.lang.CharSequence", String("Share log"))))
        except Exception as e:
            self.screens["log"].status.text = f"Sharing is only available on the phone ({type(e).__name__}). Use Export CSV."

    def run_self_test(self):
        out = self.screens["settings"].self_test_out
        out.text = "Running..."

        def go(dt):
            try:
                passed, lines = tl.self_test(self.pipe, os.path.join(BASE, "golden_tests.json"))
                out.text = "\n".join(lines)
            except Exception:
                out.text = traceback.format_exc(limit=2)
        Clock.schedule_once(go, 0.1)


if __name__ == "__main__":
    EdgeTriageApp().run()
