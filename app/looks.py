"""How the words of a text look in an exported file: the format its author chose, and its lists."""
from app import catalog

# What a text has when its author chose nothing. The size is that of the canvas, in pixels.
PLAIN = {"size": 14, "family": "sans", "bold": False, "italic": False, "align": "start", "color": "ink"}
BLUE = "#0071BC"
FAMILIES = {"serif": "Georgia", "mono": "Courier New"}


def of(content: dict) -> dict:
    """The format of a text, with what was not chosen as it is on the canvas."""
    return PLAIN | {key: value for key, value in (content.get("style") or {}).items() if value is not None}


def chosen(content: dict) -> bool:
    return of(content) != PLAIN


def color(look: dict) -> str:
    colors = catalog.BRAND.colors
    return {"muted": colors.muted, "primary": BLUE, "navy": colors.heading}.get(look["color"], colors.text)


def css(content: dict) -> str:
    """The format as the style attribute of an HTML element, or nothing."""
    if not chosen(content):
        return ""
    look, family = of(content), {"serif": "Georgia, serif", "mono": "monospace"}.get(of(content)["family"])
    said = [f"font-size:{look['size']}px", f"text-align:{look['align']}", f"color:{color(look)}",
            f"font-weight:{700 if look['bold'] else 400}", f"font-style:{'italic' if look['italic'] else 'normal'}"]
    return f' style="{";".join(said + ([f"font-family:{family}"] if family else []))}"'


def marked(blocks: list[dict]) -> list[tuple[dict, str | None]]:
    """Each block with the mark of its line: a bullet, its number in the list, or None for one outside a list."""
    out, number = [], 0
    for block in blocks:
        number = number + 1 if block["type"] == "number" else 0
        out.append((block, "•" if block["type"] == "bullet" else f"{number}." if number else None))
    return out
