"""
Step 3: the animation templates, drawn with Manim (the 3Blue1Brown engine).

Shared by every scene (the "channel look"):
  - colourful drifting nebula + twinkling stars
  - Cosmo, the channel's little astronaut mascot (bobs, blinks, hops at every new scene)
  - word-by-word pop captions: current word in yellow, *emphasis* words in cyan
  - a progress bar along the top (people stay to see it fill)
  - a white flash + whoosh at every scene change, bouncy "pop-in" entrances

The frame is 9 units wide and 16 tall (vertical video). x: -4.5..4.5, y: -8..8.
YouTube covers the bottom ~15% and a strip on the right with its buttons,
so key things stay in the middle, captions sit at y = -4.1 and Cosmo stands bottom-left.
"""
import math
import random
import textwrap

import numpy as np
from manim import (
    BLACK, BOLD, DOWN, LEFT, ORIGIN, PI, RIGHT, UP, WHITE,
    Circle, Create, DashedLine, DashedVMobject, Difference, Dot, Ellipse,
    FadeIn, FadeOut, Flash, GrowFromCenter, Indicate, Line, Rectangle, Rotate,
    RoundedRectangle, Scene, Text, TracedPath, VGroup, ValueTracker, Write,
    always_redraw, linear, smooth, there_and_back,
)
from manim.utils.rate_functions import ease_out_back, ease_out_bounce

BG = "#070818"
PALETTE = {
    "blue": "#4F8DFD", "red": "#FF5A4E", "orange": "#FF9F2E", "yellow": "#FFD84D",
    "white": "#F4F4F4", "purple": "#A274FF", "green": "#3FD68F", "brown": "#C0814F",
    "gray": "#A3A9B3", "teal": "#2FD3D3", "pink": "#FF6FB5",
}
ACCENT = "#FFD84D"      # current caption word, big numbers
EMPH = "#4DE1FF"        # *emphasis* words
NEBULA = ["#7B3FE4", "#1FB5C9", "#E0479E", "#3557E6"]
CAPTION_Y = -4.1
SAFE_W = 8.0
FONT = "Poppins"        # bundled in fonts/, registered by render.py


# ---------------- text helpers ----------------
def wrap(text: str, width: int) -> str:
    return "\n".join(textwrap.wrap(text, width)) or " "


def fit(mob, max_w=SAFE_W):
    if mob.width > max_w:
        mob.scale_to_fit_width(max_w)
    return mob


def keep_in_frame(mob, margin=0.25):
    """Nudge a mobject sideways so it never runs off the 9-unit-wide frame."""
    lim = 4.5 - margin
    if mob.get_left()[0] < -lim:
        mob.shift(RIGHT * (-lim - mob.get_left()[0]))
    if mob.get_right()[0] > lim:
        mob.shift(LEFT * (mob.get_right()[0] - lim))
    return mob


def txt(text, size=48, color=WHITE):
    # ligatures off so there's exactly one glyph per visible character (needed by rich())
    return Text(text or " ", font=FONT, font_size=size, weight=BOLD, color=color, disable_ligatures=True)


def is_emph(word: str) -> bool:
    w = word.strip(".,!?;:\"'")
    return w.startswith("*") or w.endswith("*")


def rich(words, size, colors):
    """One line of text (proper spacing + shared baseline), each word in its own colour.
    Returns the Text and the glyph range of every word, so words can be recoloured later."""
    clean = [w.replace("*", "") for w in words]
    full = " ".join(clean)
    t = txt(full, size)
    # Manim keeps one sub-object per character; depending on version, spaces count or not
    with_spaces = len(t.submobjects) == len(full)
    ranges, k = [], 0
    for w in clean:
        n = len(w) if with_spaces else len(w.replace(" ", ""))
        ranges.append((k, k + n))
        k += n + (1 if with_spaces else 0)
    if with_spaces or k == len(t.submobjects):
        for (a, b), c in zip(ranges, colors):
            t[a:b].set_color(c)
    else:  # unexpected glyph count: fall back to one colour
        t.set_color(colors[0] if colors else WHITE)
        ranges = None
    t.word_groups = [VGroup(*t[a:b]) for a, b in ranges] if ranges else [t]
    return t, ranges


def label(text, size=64, color=WHITE, wrap_at=18):
    """Wrapped, centred, outlined text block. *word* is drawn in the emphasis colour."""
    rows = VGroup()
    for line in wrap(text, wrap_at).split("\n"):
        words = line.split()
        rows.add(rich(words, size, [EMPH if is_emph(w) else color for w in words])[0])
    rows.arrange(DOWN, buff=0.12, center=True)
    rows.set_stroke(BLACK, width=7, background=True)
    return fit(rows)


# ---------------- background ----------------
def starfield(seed: int, n: int = 240) -> VGroup:
    rng = random.Random(seed)
    dots = VGroup()
    for _ in range(n):
        d = Dot(point=np.array([rng.uniform(-6, 6), rng.uniform(-9.5, 9.5), 0]),
                radius=rng.choice([0.014, 0.02, 0.028, 0.04]),
                color=rng.choice([WHITE, WHITE, WHITE, "#BFD7FF", "#FFE9C4"]))
        d.base_opacity = rng.uniform(0.3, 1.0)
        d.phase = rng.uniform(0, 2 * PI)
        d.twinkles = rng.random() < 0.18
        d.set_opacity(d.base_opacity)
        dots.add(d)
    return dots


def nebula(seed: int) -> VGroup:
    """Soft colour clouds: stacks of faint circles fake a blur."""
    rng = random.Random(seed + 99)
    clouds = VGroup()
    for k in range(4):
        color = NEBULA[(seed + k) % len(NEBULA)]
        r = rng.uniform(2.6, 4.2)
        blob = VGroup(*[Circle(radius=r * f, stroke_width=0, fill_color=color, fill_opacity=0.045)
                        for f in (1.0, 0.85, 0.7, 0.55, 0.4, 0.28)])
        blob.move_to([rng.uniform(-4, 4), rng.uniform(-6.5, 7), 0])
        blob.velocity = np.array([rng.uniform(-0.05, 0.05), rng.uniform(-0.04, 0.04), 0])
        clouds.add(blob)
    return clouds


# ---------------- Cosmo, the mascot ----------------
def mascot() -> VGroup:
    """An original little astronaut. Parts are kept as attributes so they can be animated."""
    body = RoundedRectangle(corner_radius=0.22, width=0.86, height=0.62, stroke_color="#C9D3FF", stroke_width=3,
                            fill_color=WHITE, fill_opacity=1).shift(DOWN * 0.78)
    badge = Circle(radius=0.09, stroke_width=0, fill_color="#FF6FB5", fill_opacity=1).move_to(body.get_center() + UP * 0.05)
    arm_l = RoundedRectangle(corner_radius=0.08, width=0.17, height=0.42, stroke_width=0, fill_color=WHITE,
                             fill_opacity=1).move_to(body.get_left() + LEFT * 0.06 + DOWN * 0.05).rotate(-0.4)
    arm_r = arm_l.copy().move_to(body.get_right() + RIGHT * 0.06 + DOWN * 0.05).rotate(0.8)
    helmet = Circle(radius=0.62, stroke_color="#C9D3FF", stroke_width=4, fill_color=WHITE, fill_opacity=1)
    visor = RoundedRectangle(corner_radius=0.26, width=0.98, height=0.64, stroke_color=EMPH, stroke_width=3,
                             fill_color="#1B2350", fill_opacity=1).shift(DOWN * 0.03)
    eye_l = Ellipse(width=0.14, height=0.22, stroke_width=0, fill_color=EMPH, fill_opacity=1).move_to(visor.get_center() + LEFT * 0.19)
    eye_r = eye_l.copy().move_to(visor.get_center() + RIGHT * 0.19)
    shine = Ellipse(width=0.22, height=0.09, stroke_width=0, fill_color=WHITE, fill_opacity=0.55).move_to(visor.get_corner(UP + LEFT) + RIGHT * 0.25 + DOWN * 0.12).rotate(0.3)
    stick = Line(helmet.get_top(), helmet.get_top() + UP * 0.32, stroke_color=WHITE, stroke_width=4)
    ball = Dot(stick.get_end(), radius=0.09, color="#FF6FB5")
    g = VGroup(arm_l, arm_r, body, badge, helmet, visor, eye_l, eye_r, shine, stick, ball)
    g.eyes, g.arm_r, g.ball = VGroup(eye_l, eye_r), arm_r, ball
    return g


# ---------------- planets, stars, black holes ----------------
def body(name: str, color: str, radius: float, rings: bool = False, seed: int = 1) -> VGroup:
    n = (name or "").lower()
    c = PALETTE.get(color, color)
    g = VGroup()

    if "black hole" in n:
        glow = Ellipse(width=radius * 3.9, height=radius * 1.2, color="#FFD84D", stroke_width=3).rotate(-0.25)
        disk = Ellipse(width=radius * 3.4, height=radius * 0.9, color="#FF9F2E", stroke_width=10).rotate(-0.25)
        core = Circle(radius=radius, color=BLACK, fill_opacity=1, stroke_color="#FF9F2E", stroke_width=3)
        g.add(glow, disk, core)
        return g

    is_star = any(w in n for w in ("sun", "star", "pulsar", "quasar", "supernova"))
    for k, s in enumerate((1.5, 1.28, 1.12)):
        g.add(Circle(radius=radius * s, stroke_width=0, fill_color=c,
                     fill_opacity=(0.07 if not is_star else 0.14 + 0.06 * k)))
    g.add(Circle(radius=radius, stroke_width=0, fill_color=c, fill_opacity=1))

    rng = random.Random(seed)
    spots = VGroup()
    for _ in range(7 if not is_star else 4):
        r = radius * rng.uniform(0.08, 0.22)
        ang, dist = rng.uniform(0, 2 * PI), radius * rng.uniform(0, 0.7)
        spots.add(Circle(radius=r, stroke_width=0, fill_color=BLACK, fill_opacity=0.16 if not is_star else 0.07)
                  .move_to([dist * np.cos(ang), dist * np.sin(ang), 0]))
    spots.set_z_index(1)
    g.add(spots)
    g.spots = spots
    g.core = g[3]

    if not is_star:
        shade = Difference(Circle(radius=radius), Circle(radius=radius).shift(LEFT * radius * 0.5),
                           stroke_width=0, fill_color=BLACK, fill_opacity=0.42)
        shade.set_z_index(2)
        g.add(shade)
    if rings:
        ring = Ellipse(width=radius * 3.3, height=radius * 0.8, stroke_color="#F0E2B6", stroke_width=9).rotate(-0.3)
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


def burst(center, color=ACCENT, n=14, length=1.4) -> VGroup:
    """Rays shooting outwards: used when a number lands or the hook hits."""
    rays = VGroup()
    for k in range(n):
        a = 2 * PI * k / n
        d = np.array([math.cos(a), math.sin(a), 0])
        rays.add(Line(center + d * 0.6, center + d * (0.6 + length), stroke_color=color, stroke_width=6))
    return rays


# ---------------- base scene ----------------
class SpaceScene(Scene):
    spec = None
    audio_path = None
    clip_len = 5.0
    star_seed = 0
    tail_pause = 0.35
    word_times = None
    video_offset = 0.0
    video_total = 45.0
    scene_index = 0
    scene_count = 1
    sfx = None
    show_mascot = True
    surprised = False   # Cosmo's eyes go big (number / compare scenes)

    # ----- timeline -----
    def now(self):
        return self.renderer.time

    def left(self, reserve=0.0):
        return max(0.3, self.clip_len - self.now() - reserve)

    def sound(self, name, at=0.0, gain=-12):
        if self.sfx and name in self.sfx:
            self.add_sound(self.sfx[name], time_offset=at, gain=gain)

    # ----- shared layers -----
    def construct(self):
        self.camera.background_color = BG
        self.add_background()
        if self.audio_path:
            self.add_sound(str(self.audio_path))
        if self.scene_index > 0:
            self.sound("whoosh", gain=-15)
        self.add_progress_bar()
        if self.show_mascot:
            self.add_mascot()
        self.add_captions()
        self.add_flash()
        self.body()
        rest = self.clip_len - self.now()
        if rest > 0.02:
            self.wait(rest)

    def add_background(self):
        clouds = nebula(self.star_seed)
        for c in clouds:
            c.shift(c.velocity * self.video_offset)
            c.add_updater(lambda m, dt: m.shift(m.velocity * dt))
        stars = starfield(self.star_seed)

        def twinkle(m):
            t = self.video_offset + self.now()
            for d in m:
                if d.twinkles:
                    d.set_opacity(d.base_opacity * (0.55 + 0.45 * math.sin(3 * t + d.phase)))
        stars.add_updater(twinkle)
        self.add(clouds, stars)

    def add_flash(self):
        if self.scene_index == 0:
            return
        flash = Rectangle(width=10, height=17, stroke_width=0, fill_color=WHITE, fill_opacity=0.22).set_z_index(30)
        flash.add_updater(lambda m: m.set_fill(opacity=max(0.0, 0.22 * (1 - self.now() / 0.22))))
        self.add(flash)

    def add_progress_bar(self):
        track = RoundedRectangle(corner_radius=0.05, width=8.4, height=0.1, stroke_width=0,
                                 fill_color=WHITE, fill_opacity=0.18).move_to([0, 7.55, 0])

        def make():
            frac = min(1.0, (self.video_offset + self.now()) / max(self.video_total, 0.1))
            w = max(0.1, 8.4 * frac)
            return RoundedRectangle(corner_radius=0.05, width=w, height=0.1, stroke_width=0,
                                    fill_color=ACCENT, fill_opacity=1).align_to(track, LEFT).set_y(7.55)
        bar = always_redraw(make)
        self.add(track, bar)
        track.set_z_index(15)
        bar.set_z_index(16)

    def add_mascot(self, where=(-3.25, -2.2, 0), scale=0.92):
        cosmo = mascot().scale(scale)
        home = np.array(where)
        eye_h = cosmo.eyes[0].height
        cosmo.set_z_index(12)
        state = {"blink_seed": random.Random(self.star_seed + self.scene_index)}
        blink_at = [state["blink_seed"].uniform(0.8, 2.5)]

        def live(m):
            t = self.now()
            hop = 0.55 * math.sin(PI * t / 0.45) if t < 0.45 else 0.0          # hop when a scene starts
            bob = 0.1 * math.sin(2.6 * (self.video_offset + t))
            m.move_to(home + UP * (bob + hop))
            big = 1.35 if (self.surprised and t > 0.5) else 1.0
            blinking = blink_at[0] <= t < blink_at[0] + 0.13
            if t >= blink_at[0] + 0.13:
                blink_at[0] = t + state["blink_seed"].uniform(2.0, 3.5)
            for e in m.eyes:
                c = e.get_center()
                e.stretch_to_fit_height(eye_h * big * (0.12 if blinking else 1.0))
                e.stretch_to_fit_width(eye_h * 0.64 * big)
                e.move_to(c)
        cosmo.add_updater(live)
        self.cosmo = cosmo
        self.add(cosmo)
        return cosmo

    def add_captions(self):
        raw = self.spec.narration.split()
        times = self.word_times or []
        if len(times) != len(raw):          # fallback: spread words evenly
            speech = max(0.5, self.clip_len - self.tail_pause)
            times = [(speech * i / len(raw), speech * (i + 1) / len(raw)) for i in range(len(raw))]

        # chunk into groups of <= 3 words, breaking after punctuation
        chunks, cur = [], []
        for i, w in enumerate(raw):
            cur.append(i)
            if len(cur) == 3 or w.rstrip("*\"'").endswith((".", ",", "!", "?", ";", ":")):
                chunks.append(cur)
                cur = []
        if cur:
            chunks.append(cur)
        chunk_of = {i: c for c, idxs in enumerate(chunks) for i in idxs}
        cache = {}

        def base(c):
            if c not in cache:
                words = [raw[i] for i in chunks[c]]
                colors = [EMPH if is_emph(w) else WHITE for w in words]
                t, ranges = rich(words, 88, colors)
                t.set_stroke(BLACK, width=12, background=True)
                fit(t, 7.8).move_to([0, CAPTION_Y, 0])
                cache[c] = (t, ranges, colors)
            return cache[c]

        state = {"chunk": -1, "since": 0.0}
        cap = base(0)[0].copy().set_z_index(20)

        def update(m):
            t = self.now()
            k = 0
            for i, (s, _) in enumerate(times):
                if t >= s - 0.05:
                    k = i
            c = chunk_of[k]
            if c != state["chunk"]:
                state["chunk"], state["since"] = c, t
            text, ranges, colors = base(c)
            new = text.copy()
            if ranges:
                a, b = ranges[chunks[c].index(k)]
                new[a:b].set_color(ACCENT)          # the word being spoken right now
            pop = min(1.0, (t - state["since"]) / 0.16)
            new.scale(0.72 + 0.28 * ease_out_back(pop), about_point=new.get_center())
            m.become(new)
            m.set_z_index(20)

        cap.add_updater(update)
        self.add(cap)

    def body(self):
        raise NotImplementedError


# ---------------- templates ----------------
class Hook(SpaceScene):
    """First 3 seconds: words punch in one by one, with a riser, a burst and a little shake."""

    def body(self):
        s = self.spec
        self.sound("riser", gain=-16)
        horizon = body("planet", s.color_a or "blue", 6.0, seed=self.star_seed).move_to([0, -13.4, 0])
        title = label(s.headline or s.label_a or "Wait for it...", size=118, color=ACCENT, wrap_at=11).move_to([0, 2.0, 0])
        title.set_z_index(5)
        words = [w for row in title for w in row.word_groups]
        for w in words:
            w.save_state()
            w.scale(2.6).set_opacity(0)
        self.add(horizon, title)
        step = min(0.2, max(0.08, (self.left() * 0.35) / max(len(words), 1)))
        for i, w in enumerate(words):
            self.sound("pop", gain=-14)
            self.play(w.animate(rate_func=ease_out_back).restore(), horizon.animate.shift(UP * 0.12), run_time=step)
        rays = burst(title.get_center(), ACCENT, n=18, length=2.2).set_opacity(0.8)
        self.play(FadeIn(rays, scale=0.4), title.animate.scale(1.08), run_time=min(0.25, self.left()))
        shake = [RIGHT * 0.08, LEFT * 0.14, RIGHT * 0.1, LEFT * 0.04]
        for d in shake:
            self.play(title.animate.shift(d), run_time=min(0.04, self.left()), rate_func=linear)
        self.play(FadeOut(rays, scale=1.6), title.animate.scale(1 / 1.08), run_time=min(0.35, self.left()))
        self.play(title.animate.scale(1.05), horizon.animate.shift(UP * 0.35),
                  run_time=self.left(), rate_func=there_and_back)


class Planet(SpaceScene):
    def body(self):
        s = self.spec
        p = body(s.label_a, s.color_a, 2.3, rings=s.rings, seed=self.star_seed + 3).move_to([0, 1.0, 0])
        name = label(s.label_a or " ", size=96).move_to([0, 5.1, 0])
        name_target = name.get_center()
        name.shift(UP * 3)
        self.sound("pop", at=0.1, gain=-10)
        self.play(GrowFromCenter(p, rate_func=ease_out_back), name.animate(rate_func=ease_out_bounce).move_to(name_target),
                  run_time=min(0.9, self.left()))
        p.add_updater(lambda m, dt: m.shift(UP * 0.12 * math.cos(2 * self.now()) * dt))
        anims = [p.animate.scale(1.1)]
        if hasattr(p, "spots"):
            anims.append(Rotate(p.spots, angle=0.3 * self.left(), about_point=p.core.get_center(), rate_func=linear))
        self.play(*anims, run_time=self.left(), rate_func=linear)


class Orbit(SpaceScene):
    def body(self):
        s = self.spec
        center = np.array([0, 1.0, 0])
        big = body(s.label_a, s.color_a, 1.3, seed=self.star_seed + 5).move_to(center)
        path = DashedVMobject(Ellipse(width=7.2, height=3.0, color=WHITE, stroke_width=2).move_to(center),
                              num_dashes=60).set_opacity(0.4)
        small = body(s.label_b, s.color_b, 0.36, seed=self.star_seed + 7)
        ang = ValueTracker(-PI / 2)

        def place(m):
            a = ang.get_value()
            m.move_to(center + np.array([3.6 * np.cos(a), 1.5 * np.sin(a), 0]))
            m.set_z_index(-1 if np.sin(a) > 0.15 else 5)

        small.add_updater(place)
        place(small)
        trail = TracedPath(lambda: small.get_center(), stroke_color=PALETTE.get(s.color_b, ACCENT),
                           stroke_width=5, dissipating_time=0.8)
        tag = txt(s.label_b, 46)
        tag.add_updater(lambda m: m.next_to(small, DOWN, buff=0.15).set_z_index(small.z_index))
        title = label(s.label_a or " ", size=88).move_to([0, 5.0, 0])

        self.sound("pop", at=0.1, gain=-10)
        self.play(GrowFromCenter(big, rate_func=ease_out_back), Create(path),
                  FadeIn(title, shift=DOWN * 0.6), run_time=min(0.9, self.left()))
        self.add(trail, small, tag)
        turns = max(1, round(self.left() / 3.2))
        self.play(ang.animate.set_value(-PI / 2 + 2 * PI * turns), run_time=self.left(), rate_func=linear)


class Compare(SpaceScene):
    surprised = True

    def body(self):
        s = self.spec
        half = 1.65 if s.rings else 1.0
        gap = 0.7
        shown = min(s.ratio, 60)
        rb = min(2.5, (8.2 - gap) / (2 * half + 2 / shown))
        ra = max(rb / shown, 0.06)
        x0 = -(2 * ra + gap + 2 * rb * half) / 2
        a = body(s.label_a, s.color_a, ra, seed=self.star_seed + 11).move_to([x0 + ra, 0.8, 0])
        b = body(s.label_b, s.color_b, rb, rings=s.rings, seed=self.star_seed + 13).move_to([x0 + 2 * ra + gap + rb * half, 0.8, 0])
        la = keep_in_frame(label(s.label_a or "A", size=44, wrap_at=10).next_to(a, DOWN, buff=max(0.3, 0.9 - ra)))
        lb = keep_in_frame(label(s.label_b or "B", size=54, wrap_at=14).move_to([b.get_center()[0], 0.8 - rb - 0.7, 0]))
        ratio = label(f"{s.ratio:,.4g}x wider", size=104, color=ACCENT).move_to([0, 5.1, 0])

        self.sound("pop", at=0.05, gain=-10)
        self.play(GrowFromCenter(a, rate_func=ease_out_back), FadeIn(la), run_time=min(0.7, self.left()))
        self.play(GrowFromCenter(b, rate_func=ease_out_back), FadeIn(lb), run_time=min(1.3, self.left()))
        self.sound("ding", gain=-12)
        self.play(GrowFromCenter(ratio, rate_func=ease_out_back), run_time=min(0.5, self.left()))
        self.play(Indicate(a, scale_factor=1.8, color=ACCENT), run_time=self.left(), rate_func=there_and_back)


class Number(SpaceScene):
    surprised = True

    def body(self):
        s = self.spec
        final = s.value or 1
        v = ValueTracker(0)
        title = label(s.label_a or " ", size=74, wrap_at=20).move_to([0, 4.8, 0])
        num = always_redraw(lambda: fit(txt(fmt_number(v.get_value(), final), 176, ACCENT), 8.2).move_to([0, 1.6, 0]).set_z_index(5))
        unit = fit(label(s.unit or " ", size=86), 7.0).move_to([0, -0.3, 0])
        self.play(FadeIn(title, shift=DOWN * 0.4), run_time=min(0.5, self.left()))
        self.add(num)
        count = min(2.2, self.left() * 0.55)
        self.sound("ding", at=count, gain=-10)
        self.play(v.animate.set_value(final), FadeIn(unit, shift=UP * 0.3), run_time=count, rate_func=smooth)
        rays = burst(np.array([0, 1.6, 0]), ACCENT, n=16, length=1.2).set_opacity(0.85)
        self.play(FadeIn(rays, scale=0.5), unit.animate.set_color(ACCENT).scale(1.06), run_time=min(0.25, self.left()))
        self.play(FadeOut(rays, scale=1.8), run_time=min(0.4, self.left()))
        self.play(unit.animate.scale(1.03), run_time=self.left(), rate_func=there_and_back)


class Travel(SpaceScene):
    def body(self):
        s = self.spec
        start, end = np.array([0, -1.1, 0]), np.array([0, 4.6, 0])
        a = body(s.label_a, s.color_a, 0.7, seed=self.star_seed + 17).move_to(start)
        b = body(s.label_b, s.color_b, 0.95, seed=self.star_seed + 19).move_to(end)
        la = txt(s.label_a, 46).next_to(a, DOWN, buff=0.2)
        lb = txt(s.label_b, 52).next_to(b, UP, buff=0.3)
        line = DashedLine(start + UP * 0.8, end + DOWN * 1.05, color=WHITE, stroke_width=2, dash_length=0.12).set_opacity(0.45)
        dot = Dot(start + UP * 0.8, radius=0.15, color=ACCENT)
        glow = Dot(start + UP * 0.8, radius=0.32, color=ACCENT).set_opacity(0.3)
        glow.add_updater(lambda m: m.move_to(dot.get_center()))
        trail = TracedPath(dot.get_center, stroke_color=ACCENT, stroke_width=7)
        who = txt(s.headline, 46, ACCENT)
        who.add_updater(lambda m: m.next_to(dot, RIGHT, buff=0.3))

        self.play(GrowFromCenter(a, rate_func=ease_out_back), GrowFromCenter(b, rate_func=ease_out_back),
                  FadeIn(la), FadeIn(lb), Create(line), run_time=min(0.9, self.left()))
        self.add(trail, glow, dot, who)
        self.sound("whoosh", gain=-14)
        travel = max(0.5, self.left(reserve=0.9))
        self.sound("pop", at=travel, gain=-8)
        self.play(dot.animate.move_to(end + DOWN * 1.05), run_time=travel, rate_func=linear)
        self.play(Flash(end + DOWN * 1.05, color=ACCENT, line_length=0.5, num_lines=14), run_time=min(0.8, self.left()))


class Outro(SpaceScene):
    """Big Cosmo waves and asks the question."""
    show_mascot = False

    def body(self):
        s = self.spec
        cosmo = self.add_mascot(where=(0, -0.6, 0), scale=1.9)
        arm, pivot_shift = cosmo.arm_r, np.array([0, -0.35, 0])
        arm.add_updater(lambda m, dt: m.rotate(2.6 * math.cos(9 * self.now()) * dt,
                                               about_point=m.get_center() + pivot_shift * 1.9))
        q = label(s.headline or "What do you think?", size=100, color=ACCENT, wrap_at=14).move_to([0, 4.6, 0])
        c = label("Comment your answer!", size=60).move_to([0, 2.35, 0])
        self.sound("pop", gain=-10)
        self.play(GrowFromCenter(q, rate_func=ease_out_back), run_time=min(0.6, self.left()))
        self.play(FadeIn(c, shift=UP * 0.3), run_time=min(0.5, self.left()))
        self.play(q.animate.scale(1.05), run_time=self.left(), rate_func=there_and_back)


TEMPLATES = {
    "hook": Hook, "planet": Planet, "orbit": Orbit, "compare": Compare,
    "number": Number, "travel": Travel, "outro": Outro,
}
