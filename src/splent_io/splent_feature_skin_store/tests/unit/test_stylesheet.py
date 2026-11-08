"""
Layout and legibility rules of skin_store.css that need no app.

Each test pins a defect found on the real storefront: the configurator
widened a phone to 790px, commands and identifiers broke in the middle of a
word, the publish steps sat 40px off the page grid, a button icon touched
its label, and muted text failed WCAG AA contrast. They read the stylesheet
the feature ships, so a later edit that brings one back fails here.
"""

import re
from pathlib import Path

import pytest

CSS_PATH = Path(__file__).resolve().parents[2] / "assets" / "css" / "skin_store.css"


def _css():
    text = CSS_PATH.read_text(encoding="utf-8")
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def _blocks(css):
    """(media condition or "", selector list, declarations) for every rule.

    A two-level reader is all this stylesheet needs: plain rules, and plain
    rules inside @media or @supports.
    """
    out = []
    pos = 0
    while True:
        open_at = css.find("{", pos)
        if open_at < 0:
            return out
        head = css[pos:open_at].strip()
        if head.startswith("@"):
            depth, i = 1, open_at + 1
            while depth:
                depth += {"{": 1, "}": -1}.get(css[i], 0)
                i += 1
            for _, sel, body in _blocks(css[open_at + 1 : i - 1]):
                out.append((head, sel, body))
            pos = i
            continue
        close_at = css.find("}", open_at)
        out.append(("", head, css[open_at + 1 : close_at]))
        pos = close_at + 1


def _decls(body):
    pairs = (d.split(":", 1) for d in body.split(";") if ":" in d)
    return {k.strip(): v.strip() for k, v in pairs}


def _rules(selector, media=None):
    """Declarations of every rule whose selector list names ``selector``."""
    found = []
    for cond, sel, body in _blocks(_css()):
        if media is not None and media not in cond:
            continue
        if selector in (s.strip() for s in sel.split(",")):
            found.append(_decls(body))
    return found


def _merged(selector, media=None):
    merged = {}
    for decls in _rules(selector, media):
        merged.update(decls)
    return merged


# ── 1. The configurator fits a phone ──────────────────────────────────────


@pytest.mark.parametrize("selector", [".cfg-cols", ".store-cols"])
def test_single_column_track_can_shrink_below_its_content(selector):
    """A bare 1fr track is at least as wide as its widest unbreakable
    content, so one long command line made the page 790px wide on a 390px
    phone. minmax(0, 1fr) lets the column follow the viewport."""
    collapsed = _merged(selector, media="max-width: 980px")
    assert collapsed["grid-template-columns"].replace(" ", "") == "minmax(0,1fr)"


def test_build_commands_wrap_in_the_narrow_column():
    """Every command stays readable in the side panel and on a phone: lines
    wrap instead of scrolling the feature name out of sight."""
    pre = _merged(".store-terminal--lines pre")
    assert pre["white-space"] == "pre-wrap"
    assert pre.get("word-break", "normal") == "normal"
    assert _merged(".store-terminal--lines").get("overflow-x") != "auto"


def test_wrapped_command_lines_get_a_hanging_indent():
    """A continuation line is indented under its command, so a wrapped line
    never reads as the start of a new one."""
    hanging = _merged(".store-terminal--lines pre", media="@supports")
    assert "hanging" in hanging["text-indent"]
    assert "each-line" in hanging["text-indent"]


# ── 4. Identifiers break between words, not inside them ───────────────────


def test_no_rule_breaks_words_anywhere():
    """word-break: break-all cut 'feature:create' and package names in the
    middle; a long identifier may only break as a last resort."""
    assert "break-all" not in _css()


def test_terminal_commands_wrap_at_spaces_first():
    code = _merged(".store-terminal code")
    assert code["white-space"] == "pre-wrap"
    assert code.get("word-break", "normal") == "normal"


def test_a_long_default_stays_inside_the_configuration_table():
    """A default URL wider than its cell pushed the table past its column and
    over the help text. On a wide screen the cell lifts the 16rem cap, and
    the value may break anywhere, which lets the column shrink to fit."""
    cell = _merged(".store-table__default", media="min-width: 561px")
    assert cell["max-width"] == "none"
    code = _merged(".store-table__default .store-code", media="min-width: 561px")
    assert code["overflow-wrap"] == "anywhere"
    assert code["max-width"] == "100%"


def test_contract_rows_stack_on_a_phone():
    """With the label beside them the route and hook chips had about 200px
    on a phone and broke mid-identifier; stacked, they get the full width."""
    row = _merged(".store-contract-row", media="max-width: 560px")
    assert row["flex-direction"] == "column"


def test_publish_steps_sit_on_the_page_grid():
    """The steps are an <ol>: without this the browser's 40px list padding
    pushed them off the hero's left edge."""
    howto = _merged(".store-howto")
    assert howto["padding-left"] == "0"
    assert howto["list-style"] == "none"


def test_product_line_button_separates_icon_and_label():
    cta = _merged(".store-spl-row__cta")
    assert cta["display"] == "inline-flex"
    assert "gap" in cta


# ── 4. WCAG AA contrast of text ───────────────────────────────────────────


def _luminance(hex_color):
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    channels = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(fg, bg):
    hi, lo = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# Text colours and the lightest background each one is drawn on.
TEXT_ON_BACKGROUND = [
    (".store-chiprow__label", "#ffffff"),
    (".store-card__meta", "#ffffff"),
    (".store-crumbs", "#ffffff"),
    (".store-install__hint", "#ffffff"),
    (".store-meta-row__label", "#ffffff"),
    (".store-muted", "#ffffff"),
    (".store-warn", "#ffffff"),
    (".store-spl-block__label", "#ffffff"),
    (".store-spl-group__kind", "#f7fafd"),
    (".cfg-spl-card__count", "#ffffff"),
    (".cfg-field__help", "#ffffff"),
    (".cfg-section__hint", "#ffffff"),
    (".cfg-aside-block__hint", "#fffdf4"),
    # A selected option card is pale blue.
    (".cfg-option__pkg", "#eaf3fb"),
    (".store-fold__hint", "#ffffff"),
    (".store-chip-link__ext", "#f4f6f9"),
    (".cfg-option__ext", "#eaf3fb"),
    (".store-search__input::placeholder", "#ffffff"),
    (".cms-public .site-footer__legal", "#0a0f1a"),
    # The feature sheet's sections.
    (".store-section__note", "#ffffff"),
    (".store-cmdlist__help", "#ffffff"),
    (".store-install__env", "#e3f3f5"),
    (".store-badge--env", "#e3f3f5"),
    (".store-badge--required", "#fdeeee"),
    (".store-table__must", "#ffffff"),
    (".store-port__host", "#ffffff"),
    (".store-lines__note", "#ffffff"),
    (".store-rule__verb", "#ffffff"),
]


@pytest.mark.parametrize("selector,background", TEXT_ON_BACKGROUND)
def test_text_meets_wcag_aa(selector, background):
    color = _merged(selector)["color"]
    assert _contrast(color, background) >= 4.5, (
        f"{selector} {color} on {background} is "
        f"{_contrast(color, background):.2f}:1, below 4.5:1"
    )


# ── Configurator: a required card keeps its amber state ──────────────────


def test_no_rule_draws_a_note_outside_the_card():
    """A pseudo-element on the card's label drew 'required by your selection'
    as a pale strip outside the card; the configurator now puts the note
    inside the card itself."""
    for _, sel, _ in _blocks(_css()):
        assert "::after" not in sel or ".cfg-option" not in sel


def test_a_required_card_stays_amber_although_it_is_checked():
    """The configurator checks a required card and marks it
    .cfg-option--required; the store's blue checked state must not win."""
    box = _merged(".cfg-option--required .cfg-option__input:checked + .cfg-option__box")
    assert box["background"] == "#fffdf4"


def test_structured_command_arguments_stay_whole():
    """Plain text also breaks after a hyphen ('splent-' / 'io/...'), which
    no CSS can prevent; a page that marks each argument gets it kept whole."""
    arg = _merged(".store-terminal .store-cmd__arg")
    assert arg["display"] == "inline-block"
    assert arg["max-width"] == "100%"
    cmd = _merged(".store-terminal .store-cmd")
    assert cmd["display"] == "block"
    assert cmd["text-indent"].startswith("-")


def test_the_login_button_uses_the_page_font():
    assert "inherit" in _merged(".cms-public .form-page .btn-primary")["font"]


# ── 5. The phone audit ────────────────────────────────────────────────────


def test_the_install_box_comes_first_on_a_one_column_sheet():
    """At 980px and below the Install box sat under every section, the last
    thing a reader reached. The sheet becomes one flex column, the side
    column dissolves and the box is ordered first."""
    media = "max-width: 980px"
    assert _merged(".store-cols--sheet", media)["display"] == "flex"
    assert _merged(".store-cols--sheet", media)["align-items"] == "stretch"
    assert _merged(".store-cols--sheet .store-side", media)["display"] == "contents"
    assert _merged(".store-cols--sheet .store-install--lead", media)["order"] == "-1"


def test_card_meta_items_wrap_whole():
    """At 360px "used by 1" broke over two lines and a category ran out of
    the card."""
    assert _merged(".store-card__meta")["flex-wrap"] == "wrap"
    assert _merged(".store-meta-item")["white-space"] == "nowrap"


def test_filters_are_one_scrolling_row_on_a_phone():
    row = _merged(".store-chiprow", media="max-width: 560px")
    assert row["flex-wrap"] == "nowrap"
    assert row["overflow-x"] == "auto"


def test_the_search_stays_one_row_with_a_thumb_sized_button():
    search = _merged(".store-search", media="max-width: 560px")
    assert search.get("flex-direction", "row") == "row"
    button = _merged(".store-search__btn", media="max-width: 560px")
    assert button["min-height"] == "44px"
    assert button["min-width"] == "44px"


def test_the_monogram_stays_beside_the_name_on_a_phone():
    head = _merged(".store-detail-head", media="max-width: 560px")
    assert head.get("flex-direction", "row") == "row"
    mono = _merged(".store-detail-head .store-mono--lg", media="max-width: 560px")
    assert mono["width"] == "52px"


def test_a_group_hint_takes_its_own_line_on_a_phone():
    """ "choose exactly one" wrapped beside the label and pushed the count
    into the middle of the row."""
    assert (
        _merged(".store-fold__summary", media="max-width: 560px")["flex-wrap"] == "wrap"
    )
    assert (
        _merged(".store-fold__hint", media="max-width: 560px")["flex-basis"] == "100%"
    )


def test_product_lines_share_one_left_edge_on_a_phone():
    media = "max-width: 560px"
    assert _merged(".store-spl-row__title > .store-icon", media)["display"] == "none"
    assert _merged(".store-spl-row__cta", media)["width"] == "100%"


def test_publish_steps_put_the_number_on_the_title_line():
    media = "max-width: 560px"
    assert _merged(".store-howto__step > div", media)["display"] == "contents"
    assert (
        _merged(".store-howto__step > div > .store-howto__title", media)["grid-column"]
        == "2"
    )


def test_a_link_icon_never_wraps_alone():
    assert _merged(".store-nowrap")["white-space"] == "nowrap"


def test_tags_wrap_with_room_between_them():
    tags = _merged(".store-tags")
    assert tags["flex-wrap"] == "wrap"
    assert "gap" in tags
