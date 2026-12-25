"""A tab's icon shows the first thing to read: 🚨 blocked, 🔄 working, ✅ finished spin-off, 🧵 spin-off, else its model (Claude, Antigravity).

cmux 2.0 has one color slot on a tab, left of the name, and draws emojis in names gray, so names carry none. The icon also remembers
the model and kind behind it: icons that look the same differ by one invisible pixel. cmux-compat and cmux2.snapshot() put 🧵 / ✅ back
in front of the names they return, so scripts still read and write them there; cmux-compat's rename-tab moves them into the icon.
The left rail keeps its own copy of these ids: ~/Projects/cmux-addons/extensions/action-rail/src/marks.ts.
"""
import hashlib
from pathlib import Path

DIR = Path(__file__).resolve().parent / "tab_icons"
FILES = {f.stem: f for f in (DIR / "tabs").glob("*.png")}  # claude, claude-spinoff, claude-done+blocked, agy+working, ...
PICTURES = {f.stem: f for d in ("models", "marks") for f in (DIR / d).glob("*.png")}  # one thing each, for the phone page and the rail
ICONS = {name: f"image:sha256-{hashlib.sha256(f.read_bytes()).hexdigest()}" for name, f in FILES.items()}
PREFIX = {"spinoff": "🧵 ", "done": "✅ "}
EARLIER = {  # icons from the first versions, still on some tabs
    "d6360329001150853b0754f536487c91d9c97539502bc6301ca9f4dfec9da3e3": "agy",
    "d2c4cb9620d75355e94d5602bfa37070f9da94dc915a822bc4fc8573962bd796": "agy-done",
    "b050e0f8cf2e0f0331d7a726f712cd2edea5d9cee1e26468f2cf1d867a1060a4": "agy-spinoff",
    "2fd00dfd2ac5e974b367fb2baebe1744623ef5db1b2e4388b7515ef3999ec21a": "claude",
    "c10eb13a75bbd0d823ee141e867de80b0618eb040f7c29dded09716550899700": "claude-done",
    "3eb2eb7771354e9e8f9291b02bca8f01e53a9e4b01aa414a4ca6b2e6089a6e6b": "claude-spinoff",
    "0e00375ea24c21d36f688bb9f0351a561d0062c09e614e3dcbd121c4830a895f": "claude-spinoff",
    "1f5800fe2da59bde7b28cf0f3da8aea6ad58aa61e9ee624dee473ebc015e5643": "claude-done",
    "942644dd19f39432024fb04f63bc9b5d85700d7017853a7cee28b1090944fe1d": "claude",
    "43d46930e44bf82cda68ac82054ae571e7d139c4f1e6c72543d4bd18975c88ee": "claude",
    "c3781ca1ca28059d2bab9a52f8e2c9c0feada46bb8b0383383d0e06d754843ac": "claude-spinoff",
    "c784d277d2a85cdaca3697e67fc576ea8f15547886321a04bcaeae996af46d87": "claude-spinoff",
    "6367c5fbd9ee8f74f8878025fff95185824809db5f5d864dd2e92165edcdaa60": "claude-done",
    "a6b02a989345e2bd80b9f3fdde54ecbf93f5790327ad441bbe69ea21d9f74f9d": "claude-done",
}
NAME = {**{icon: name for name, icon in ICONS.items()}, **{f"image:sha256-{h}": name for h, name in EARLIER.items()}}


def icon_of(tab):
    return (tab.get("extra") or {}).get("icon")


def kind(icon):
    """(model, "spinoff" | "done" | None) of one of our icons; (None, None) for any other."""
    model, _, role = NAME.get(icon, "").partition("+")[0].partition("-")
    return model or None, role or None


def with_role(icon, role):
    """The same model's icon for a spin-off or a finished one. A new tab has no icon yet: spin-offs run Claude."""
    return ICONS[f"{kind(icon)[0] or 'claude'}-{role}"]


def split(title):
    """("spinoff" | "done" | None, the title without its mark)"""
    for role, mark in PREFIX.items():
        if title.startswith(mark.strip()):
            return role, title[len(mark.strip()):].strip()
    return None, title


def marked(name, icon):
    """The name with its mark in front, as scripts expect it."""
    return PREFIX.get(kind(icon)[1], "") + name if name and not split(name)[0] else name
