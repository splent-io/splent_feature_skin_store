"""The store's face is Inter as the theme serves it itself, from its own
build, and not from another site."""

from splent_io.splent_feature_skin_store import STORE_TOKENS


def test_the_face_is_the_theme_s_own_inter():
    assert STORE_TOKENS["font_url"] == "theme:inter"
    for token in ("font_body", "font_heading", "font_display"):
        assert STORE_TOKENS[token].startswith("'Inter',")
