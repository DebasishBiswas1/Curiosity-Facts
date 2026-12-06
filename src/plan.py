"""
The 'plan' is the recipe for one video: title, tags, and a list of scenes.
Each scene = one narration line + one animation template + a few template settings.
Pydantic fills in safe defaults, so a slightly sloppy AI answer still renders.
"""
from typing import List, Literal
from pydantic import BaseModel, Field, field_validator

TEMPLATES = ("hook", "planet", "orbit", "compare", "number", "travel", "outro")
COLORS = ("blue", "red", "orange", "yellow", "white", "purple", "green", "brown", "gray", "teal", "pink")

# Shown to Gemini so it knows what each template can draw.
TEMPLATE_GUIDE = """
Animation templates (pick the one that best illustrates each narration line):
- hook:    big headline text over a starfield. Fields: headline (max 6 words).
- planet:  one rotating planet/star/moon. Fields: label_a (its name), color_a, rings (true/false).
- orbit:   a small body orbiting a big one. Fields: label_a (big body), label_b (small body), color_a, color_b.
- compare: two bodies side by side at relative size. Fields: label_a (smaller), label_b (bigger),
           ratio (how many times wider B is than A, the real number), color_a, color_b.
- number:  a big number counting up. Fields: value (number), unit (short, e.g. "km/s"), label_a (what it measures).
- travel:  something travelling from A to B. Fields: label_a (start), label_b (destination), headline (traveller, e.g. "Light").
- outro:   closing question to drive comments. Fields: headline (the question, max 8 words).
Colors allowed: blue, red, orange, yellow, white, purple, green, brown, gray, teal, pink.
"""


class SceneSpec(BaseModel):
    template: Literal[TEMPLATES] = "planet"
    narration: str
    headline: str = ""
    label_a: str = ""
    label_b: str = ""
    color_a: str = "blue"
    color_b: str = "orange"
    value: float = 0
    unit: str = ""
    ratio: float = 3
    rings: bool = False

    @field_validator("template", mode="before")
    @classmethod
    def _tpl(cls, v):
        v = str(v or "").lower().strip()
        return v if v in TEMPLATES else "planet"

    @field_validator("color_a", "color_b", mode="before")
    @classmethod
    def _color(cls, v):
        v = str(v or "").lower().strip()
        return v if v in COLORS else "blue"

    @field_validator("ratio", mode="before")
    @classmethod
    def _ratio(cls, v):
        try:
            return min(max(float(v), 1.0), 5000.0)
        except (TypeError, ValueError):
            return 3.0

    @field_validator("value", mode="before")
    @classmethod
    def _value(cls, v):
        try:
            return float(str(v).replace(",", ""))
        except (TypeError, ValueError):
            return 0.0

    @field_validator("headline", "label_a", "label_b", "unit", "narration", mode="before")
    @classmethod
    def _text(cls, v):
        return "" if v is None else str(v).strip()


def spoken(text: str) -> str:
    """Narration without the *emphasis* markers, for the voice."""
    return text.replace("*", "")


class Plan(BaseModel):
    topic: str
    title: str
    description: str = ""
    tags: List[str] = Field(default_factory=list)
    scenes: List[SceneSpec]

    @field_validator("title")
    @classmethod
    def _title(cls, v):
        return v.strip()[:90]

    def word_count(self) -> int:
        return sum(len(spoken(s.narration).split()) for s in self.scenes)
