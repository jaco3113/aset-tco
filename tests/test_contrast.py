"""G3: contrasto WCAG 2.1 dei colori del tema (web/static/style.css), testo normale ≥ 4,5:1."""
import re
from pathlib import Path

import pytest

CSS = (Path(__file__).resolve().parents[1] / "web" / "static" / "style.css").read_text(encoding="utf-8")
TOKENS = dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})", CSS.split("}", 1)[0]))


def luminance(hex_color: str) -> float:
    def ch(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(hex_color[i:i + 2]) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_ratio_reference_values():
    assert ratio("#FFFFFF", "#000000") == pytest.approx(21)
    assert ratio("#777777", "#FFFFFF") == pytest.approx(4.48, abs=0.01)


@pytest.mark.parametrize("fg", ["ink", "text", "muted", "green", "green-3", "warn", "error"])
@pytest.mark.parametrize("bg", ["bg", "surface", "surface-2", "tint", "tint-2"])
def test_text_on_backgrounds(fg, bg):
    assert ratio(TOKENS[fg], TOKENS[bg]) >= 4.5, f"{fg} su {bg}: {ratio(TOKENS[fg], TOKENS[bg]):.2f}"


def test_button_text():
    assert ratio(TOKENS["on-primary"], TOKENS["sage-hover"]) >= 4.5
    assert ratio(TOKENS["on-primary"], "#1D4ED8") >= 4.5           # pulsante al passaggio del mouse


def test_white_text_never_on_light_blue():
    """Il blu chiaro --sage (3,7:1 col bianco) non fa da fondo a testo bianco: si usa --sage-hover."""
    root = Path(__file__).resolve().parents[1] / "web" / "static"
    for css in root.glob("*.css"):
        for rule in re.findall(r"[^{}]+\{[^}]*\}", css.read_text(encoding="utf-8")):
            body = rule.split("{", 1)[1]
            white = re.search(r"(?<!-)color:\s*(#fff\b|#ffffff\b|var\(--on-primary\))", body, re.I)
            if white:
                assert not re.search(r"background:\s*var\(--sage\)", body), f"{css.name}: {rule.strip()[:80]}"


def test_charts_use_one_palette():
    """8/12 punto 6: i colori dei grafici vengono tutti da chart_theme.js (P5Theme), non scritti a mano nei file."""
    root = Path(__file__).resolve().parents[1] / "web" / "static"
    for name in ("app.js", "interview.js", "story.js"):
        text = (root / name).read_text(encoding="utf-8")
        hits = re.findall(r"(?:backgroundColor|borderColor|color)\s*:\s*\[?\s*\"#[0-9A-Fa-f]{6}\"", text)
        assert hits == [], (name, hits)
        assert "P5Theme." in text
    for page in ("index.html", "intervista.html", "come-e-calcolato.html"):
        html = (root / page).read_text(encoding="utf-8")
        assert html.index("chart.umd.min.js") < html.index("chart_theme.js") < html.index(".js\" defer></script>", html.index("chart_theme.js") + 20)
