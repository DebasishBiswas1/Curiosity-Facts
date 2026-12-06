"""
Step 3: the animation templates, drawn with Manim (the 3Blue1Brown engine).

Every template:
  - shares the same starfield background and burned-in captions,
  - plays its narration audio,
  - stretches its animation to exactly fill the narration's duration.

The frame is 9 units wide and 16 tall (vertical video). x: -4.5..4.5, y: -8..8.
YouTube Shorts covers the bottom ~15% and a strip on the right with its own buttons,
so important things stay in the middle and captions sit at y = -4.1.
"""
import random
import textwrap

import numpy as np
from manim import (
    BLACK, BOLD, DOWN, LEFT, ORIGIN, PI, RIGHT, UP, WHITE,
    Circle, Create, DashedLine, DashedVMobject, Difference, Dot, Ellipse,
    FadeIn, Flash, GrowFromCenter, Indicate, Rotate, Scene, Text,
    TracedPath, VGroup, VMobject, ValueTracker, Write, always_redraw,
    linear, smooth, there_and_back,
)

BG = "#05060F"
PALETTE = {
    "blue": "#4F8DFD", "red": "#E5533D", "orange": "#F39C34", "yellow": "#F8D748",
    "white": "#F2F2F2", "purple": "#9B6BFF", "green": "#4CC38A", "brown": "#A87449",
    "gray": "#9AA0A6", "teal": "#33C3C3", "pink": "#F07AB0",
}
ACCENT = "#F8D748"
CAPTION_Y = -4.1
SAFE_W = 8.0


# ---------------- helpers ----------------
def wrap(text: str, width: int) -> str:
    return "\n".join(textwrap.wrap(text, width)) or " "


def fit(mob, max_w=SAFE_W):
    if mob.width > max_w:
        mob.scale_to_fit_width(max_w)
    return mob


FONT = "Poppins"  # bundled in fonts/, registered by render.py


def txt(text, size=48, color=WHITE):
    """One line of bold text in the channel font."""
    return Text(text or " ", font=FONT, font_size=size, weight=BOLD, color=color)


def label(text, size=64, color=WHITE, wrap_at=18):
    """Wrapped, centred, outlined text block."""
    lines = VGroup(*[txt(line, size, color) for line in wrap(text, wrap_at).split("\n")])
    lines.arrange(DOWN, buff=0.12, center=True)
    lines.set_stroke(BLACK, width=6, background=True)
    return fit(lines)


def keep_in_frame(mob, margin=0.25):
    """Nudge a mobject sideways so it never runs off the 9-unit-wide frame."""
    lim = 4.5 - margin
    if mob.get_left()[0] < -lim:
        mob.shift(RIGHT * (-lim - mob.get_left()[0]))
    if mob.get_right()[0] > lim:
        mob.shift(LEFT * (mob.get_right()[0] - lim))
    return mob


def starfield(seed: int, n: int = 260) -> VGroup:
    rng = random.Random(seed)
    dots = VGroup()
    for _ in range(n):
        d = Dot(
            point=np.array([rng.uniform(-6, 6), rng.uniform(-9.5, 9.5), 0]),
            radius=rng.choice([0.012, 0.018, 0.025, 0.035]),
            color=rng.choice([WHITE, WHITE, WHITE, "#BFD7FF", "#FFE9C4"]),
        )
        d.set_opacity(rng.uniform(0.25, 0.95))
        dots.add(d)
    return dots


def body(name: str, color: str, radius: float, rings: bool = False, seed: int = 1) -> VGroup:
    """A planet, star or black hole with simple shading. Picks the style from its name."""
    n = (name or "").lower()
    c = PALETTE.get(color, color)
    g = VGroup()

    if "black hole" in n:
        disk = Ellipse(width=radius * 3.4, height=radius * 0.9, color="#F39C34", stroke_width=10).rotate(-0.25)
        glow = Ellipse(width=radius * 3.9, height=radius * 1.2, color="#F8D748", stroke_width=3).rotate(-0.25)
        core = Circle(radius=radius, color=BLACK, fill_opacity=1, stroke_color="#F39C34", stroke_width=3)
        g.add(glow, disk, core)
        return g

    is_star = any(w in n for w in ("sun", "star", "pulsar", "quasar", "supernova"))
    for k, s in enumerate((1.45, 1.25, 1.1)):
        g.add(Circle(radius=radius * s, stroke_width=0, fill_color=c, fill_opacity=0.05 if not is_star else 0.12 + 0.05 * k))
    g.add(Circle(radius=radius, stroke_width=0, fill_color=c, fill_opacity=1))

    rng = random.Random(seed)
    spots = VGroup()
    for _ in range(7 if not is_star else 4):
        r = radius * rng.uniform(0.08, 0.22)
        ang, dist = rng.uniform(0, 2 * PI), radius * rng.uniform(0, 0.7)
        spots.add(Circle(radius=r, stroke_width=0, fill_color=BLACK, fill_opacity=0.18 if not is_star else 0.08)
                  .move_to([dist * np.cos(ang), dist * np.sin(ang), 0]))
    spots.set_z_index(1)
    g.add(spots)
    g.spots = spots

    if not is_star:
        shade = Difference(Circle(radius=radius), Circle(radius=radius).shift(LEFT * radius * 0.5),
                           stroke_width=0, fill_color=BLACK, fill_opacity=0.45)
        shade.set_z_index(2)
        g.add(shade)
    if rings:
        ring = Ellipse(width=radius * 3.3, height=radius * 0.8, stroke_color="#E8D9B0", stroke_width=9).rotate(-0.3)
        ring.set_z_index(3)
        g.add(ring)
    return g


def fmt_number(v: float, final: float) -> str:
    for size, word in ((1e12, " trillion"), (1e9, " billion"), (1e6, " million")):
        if abs(final) >= size:
            return f"{v / size:,.1f}{word}".replace(".0 ", " ")
    if final != int(final):
        return f"{v:,.2f}" if abs(final) < 10 else f"{v:,.1f}"
    return f"{int(round(v)):,}"


# ---------------- base scene ----------------
class SpaceScene(Scene):
    spec = None          # SceneSpec, set by render.py
    audio_path = None    # path to the narration .wav
    clip_len = 5.0       # seconds; the scene ends exactly here
    star_seed = 0
    tail_pause = 0.35

    def construct(self):
        self.camera.background_color = BG
        stars = starfield(self.star_seed)
        stars.add_updater(lambda m, dt: m.rotate(dt * 0.004, about_point=ORIGIN))
        self.add(stars)
        if self.audio_path:
            self.add_sound(str(self.audio_path))
        self.add_captions()
        self.body()
        rest = self.clip_len - self.renderer.time
        if rest > 0.02:
            self.wait(rest)

    def left(self, reserve=0.0):
        """Seconds of narration still left to fill."""
        return max(0.3, self.clip_len - self.renderer.time - reserve)

    def add_captions(self):
        words = self.spec.narration.split()
        chunks = [" ".join(words[i:i + 4]) for i in range(0, len(words), 4)] or [" "]
        speech = max(0.5, self.clip_len - self.tail_pause)
        weights = [len(c) + 4 for c in chunks]
        ends = list(np.cumsum(weights) / sum(weights) * speech)
        state = {"i": -1}

        def make(text):
            t = txt(text, 76)
            t.set_stroke(BLACK, width=10, background=True)
            return fit(t, 7.6).move_to([0, CAPTION_Y, 0])

        cap = make(chunks[0]).set_z_index(20)

        def update(m):
            t = self.renderer.time
            i = next((k for k, e in enumerate(ends) if t < e), len(chunks) - 1)
            if i != state["i"]:
                state["i"] = i
                m.become(make(chunks[i]))
                m.set_z_index(20)

        cap.add_updater(update)
        self.add(cap)

    def body(self):
        raise NotImplementedError


# ---------------- templates ----------------
class Hook(SpaceScene):
    def body(self):
        s = self.spec
        horizon = body("planet", s.color_a or "blue", 6.0, seed=self.star_seed).move_to([0, -13.4, 0])
        title = label(s.headline or s.label_a or "Wait for it...", size=110, color=ACCENT, wrap_at=12).move_to([0, 1.8, 0])
        self.add(horizon)
        self.play(Write(title), horizon.animate.shift(UP * 0.6), run_time=min(1.2, self.left()))
        self.play(title.animate.scale(1.06), horizon.animate.shift(UP * 0.4),
                  run_time=self.left(), rate_func=there_and_back)


class Planet(SpaceScene):
    def body(self):
        s = self.spec
        p = body(s.label_a, s.color_a, 2.3, rings=s.rings, seed=self.star_seed + 3).move_to([0, 1.0, 0])
        name = label(s.label_a or " ", size=88).move_to([0, 5.1, 0])
        self.play(GrowFromCenter(p), FadeIn(name, shift=DOWN * 0.3), run_time=min(1.2, self.left()))
        spin = [Rotate(p.spots, angle=0.25 * self.left(), about_point=p[3].get_center(), rate_func=linear)] if hasattr(p, "spots") else []
        self.play(*spin, p.animate.scale(1.08), run_time=self.left(), rate_func=linear)


class Orbit(SpaceScene):
    def body(self):
        s = self.spec
        center = np.array([0, 1.0, 0])
        big = body(s.label_a, s.color_a, 1.3, seed=self.star_seed + 5).move_to(center)
        path = DashedVMobject(Ellipse(width=7.2, height=3.0, color=WHITE, stroke_width=2).move_to(center),
                              num_dashes=60).set_opacity(0.45)
        small = body(s.label_b, s.color_b, 0.34, seed=self.star_seed + 7)
        ang = ValueTracker(-PI / 2)

        def place(m):
            a = ang.get_value()
            m.move_to(center + np.array([3.6 * np.cos(a), 1.5 * np.sin(a), 0]))
            m.set_z_index(-1 if np.sin(a) > 0.15 else 5)

        small.add_updater(place)
        tag = txt(s.label_b, 46)
        tag.add_updater(lambda m: m.next_to(small, DOWN, buff=0.15).set_z_index(small.z_index))
        title = label(s.label_a or " ", size=80).move_to([0, 5.0, 0])

        self.play(GrowFromCenter(big), Create(path), FadeIn(title), run_time=min(1.2, self.left()))
        self.add(small, tag)
        turns = max(1, round(self.left() / 3.5))
        self.play(ang.animate.set_value(-PI / 2 + 2 * PI * turns), run_time=self.left(), rate_func=linear)


class Compare(SpaceScene):
    def body(self):
        s = self.spec
        half = 1.65 if s.rings else 1.0           # rings stick out past the planet
        gap = 0.7
        shown = min(s.ratio, 60)                  # beyond this, A is just a dot anyway
        rb = min(2.5, (8.2 - gap) / (2 * half + 2 / shown))
        ra = max(rb / shown, 0.06)
        x0 = -(2 * ra + gap + 2 * rb * half) / 2
        a = body(s.label_a, s.color_a, ra, seed=self.star_seed + 11).move_to([x0 + ra, 0.8, 0])
        b = body(s.label_b, s.color_b, rb, rings=s.rings, seed=self.star_seed + 13).move_to([x0 + 2 * ra + gap + rb * half, 0.8, 0])
        la = keep_in_frame(label(s.label_a or "A", size=42, wrap_at=10).next_to(a, DOWN, buff=max(0.3, 0.9 - ra)))
        lb = keep_in_frame(label(s.label_b or "B", size=52, wrap_at=14).move_to([b.get_center()[0], 0.8 - rb - 0.7, 0]))
        ratio = label(f"{s.ratio:,.4g}x wider", size=96, color=ACCENT).move_to([0, 5.1, 0])

        self.play(GrowFromCenter(a), FadeIn(la), run_time=min(1.0, self.left()))
        self.play(GrowFromCenter(b), FadeIn(lb), run_time=min(1.6, self.left()))
        self.play(Write(ratio), run_time=min(1.0, self.left()))
        self.play(Indicate(a, scale_factor=1.6, color=ACCENT), run_time=self.left(), rate_func=there_and_back)


class Number(SpaceScene):
    def body(self):
        s = self.spec
        final = s.value or 1
        v = ValueTracker(0)
        title = label(s.label_a or " ", size=72, wrap_at=20).move_to([0, 4.7, 0])
        num = always_redraw(lambda: fit(txt(fmt_number(v.get_value(), final), 170, ACCENT), 8.2).move_to([0, 1.5, 0]))
        unit = fit(label(s.unit or " ", size=84), 7.0).move_to([0, -0.4, 0])
        self.play(FadeIn(title, shift=DOWN * 0.3), run_time=min(0.6, self.left()))
        self.add(num)
        self.play(v.animate.set_value(final), FadeIn(unit), run_time=min(2.6, self.left() * 0.6), rate_func=smooth)
        self.play(Indicate(unit, color=ACCENT, scale_factor=1.08), run_time=self.left(), rate_func=there_and_back)


class Travel(SpaceScene):
    def body(self):
        s = self.spec
        start, end = np.array([0, -1.1, 0]), np.array([0, 4.6, 0])
        a = body(s.label_a, s.color_a, 0.7, seed=self.star_seed + 17).move_to(start)
        b = body(s.label_b, s.color_b, 0.95, seed=self.star_seed + 19).move_to(end)
        la = txt(s.label_a, 46).next_to(a, DOWN, buff=0.2)
        lb = txt(s.label_b, 52).next_to(b, UP, buff=0.3)
        line = DashedLine(start + UP * 0.8, end + DOWN * 1.05, color=WHITE, stroke_width=2, dash_length=0.12).set_opacity(0.5)
        dot = Dot(start + UP * 0.8, radius=0.13, color=ACCENT)
        trail = TracedPath(dot.get_center, stroke_color=ACCENT, stroke_width=6)
        who = txt(s.headline, 44, ACCENT)
        who.add_updater(lambda m: m.next_to(dot, RIGHT, buff=0.25))

        self.play(FadeIn(a), FadeIn(b), FadeIn(la), FadeIn(lb), Create(line), run_time=min(1.0, self.left()))
        self.add(trail, dot, who)
        self.play(dot.animate.move_to(end + DOWN * 1.05), run_time=max(0.5, self.left(reserve=0.9)), rate_func=linear)
        self.play(Flash(end + DOWN * 1.05, color=ACCENT, line_length=0.4), run_time=min(0.8, self.left()))


class Outro(SpaceScene):
    def body(self):
        s = self.spec
        q = label(s.headline or "What do you think?", size=96, color=ACCENT, wrap_at=14).move_to([0, 3.4, 0])
        c = label("Comment your answer", size=60).move_to([0, 0.6, 0])
        f = label("Follow for a new space fact every day", size=50, wrap_at=22).move_to([0, -1.3, 0])
        self.play(Write(q), run_time=min(1.2, self.left()))
        self.play(FadeIn(c, shift=UP * 0.3), FadeIn(f, shift=UP * 0.3), run_time=min(0.8, self.left()))
        self.play(q.animate.scale(1.05), run_time=self.left(), rate_func=there_and_back)


TEMPLATES = {
    "hook": Hook, "planet": Planet, "orbit": Orbit, "compare": Compare,
    "number": Number, "travel": Travel, "outro": Outro,
}
