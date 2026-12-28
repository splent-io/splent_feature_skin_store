"""
Functional tests for splent_feature_skin_store.

They pin the load-bearing work of init_feature — the storefront loses its
whole skin if any of this silently breaks — plus the storefront chrome:
the CMS admin toolbar is hidden and a minimal auth control renders in the
public header.
"""

import re

import pytest

from splent_io.splent_feature_skin_store import STORE_TOKENS


@pytest.fixture(autouse=True)
def _header_entry_on(test_client, monkeypatch):
    """The header entry follows auth's AUTH_NAV_LOGIN, and the environment
    the suite runs in may have it off (a product that hid auth's link before
    the store's entry honoured the setting). These tests pin the default,
    and the one about the setting turns it off itself."""
    monkeypatch.setitem(test_client.application.config, "AUTH_NAV_LOGIN", True)


def _skin_css(test_client):
    """The skin stylesheet as linked by a real public page."""
    response = test_client.get("/", follow_redirects=True)
    assert response.status_code == 200
    html = response.data.decode("utf-8")
    match = re.search(r'href="([^"]*skin_store[^"]*\.css[^"]*)"', html)
    assert match, "public pages must link the skin_store stylesheet"
    asset = test_client.get(match.group(1))
    assert asset.status_code == 200
    return html, asset.data.decode("utf-8")


def test_theme_tokens_are_the_store_tokens(test_client):
    assert test_client.application.config["THEME_TOKENS"] == STORE_TOKENS


def test_public_page_links_the_skin_and_the_asset_is_served(test_client):
    html, css = _skin_css(test_client)
    assert "store-hero" in css  # sanity: it is the storefront stylesheet


def test_skin_hides_the_cms_admin_toolbar(test_client):
    """The admin feature injects a WordPress-style toolbar on every public
    page for authenticated users; the storefront skin suppresses it."""
    _, css = _skin_css(test_client)
    adminbar_rule = css.split("#sp-adminbar")[1].split("}")[0]
    assert "display: none" in adminbar_rule


def test_header_shows_log_in_for_anonymous_visitors(test_client):
    response = test_client.get("/", follow_redirects=True)
    html = response.data.decode("utf-8")
    assert 'class="store-auth-link"' in html
    assert ">Log in</a>" in html
    assert ">Log out</a>" not in html


def test_header_shows_log_out_for_authenticated_users(test_client, monkeypatch):
    import flask_login.utils as flask_login_utils

    class _AuthenticatedUser:
        is_authenticated = True

    monkeypatch.setattr(flask_login_utils, "_get_user", lambda: _AuthenticatedUser())
    response = test_client.get("/", follow_redirects=True)
    html = response.data.decode("utf-8")
    assert ">Log out</a>" in html
    assert ">Log in</a>" not in html
    # The CMS admin toolbar is suppressed for authenticated users too:
    # init_feature removes the layout.body_start hook of the admin feature.
    assert "sp-adminbar" not in html


# ── One account entry in the header ──────────────────────────────────────


def _home(test_client):
    return test_client.get("/", follow_redirects=True).data.decode("utf-8")


def test_the_header_has_one_way_in_never_two(test_client):
    """auth draws its own Log in link at the far right of the public header;
    the store's entry takes that slot over instead of sitting beside it."""
    html = _home(test_client)
    assert html.count(">Log in</a>") == 1
    assert "site-nav__account" not in html


def test_the_access_setting_hides_the_entry(test_client, monkeypatch):
    """Settings > Access > 'Log in link in the header' (AUTH_NAV_LOGIN) has
    a visible effect on the store."""
    monkeypatch.setitem(test_client.application.config, "AUTH_NAV_LOGIN", False)
    html = _home(test_client)
    assert 'class="store-auth-link"' not in html
    assert ">Log in</a>" not in html


def test_a_signed_in_reader_gets_an_account_menu(test_client, monkeypatch):
    import flask_login.utils as flask_login_utils

    class _User:
        is_authenticated = True
        is_active = True
        active = True
        role = "user"
        email = "reader@example.com"

    monkeypatch.setattr(flask_login_utils, "_get_user", lambda: _User())
    html = _home(test_client)
    views = test_client.application.view_functions
    assert 'class="site-nav__group store-account' in html
    assert "reader@example.com" in html
    if "auth.my_account" in views:
        assert ">My account</a>" in html
    if "apikeys.index" in views:
        assert ">API tokens</a>" in html
    # A plain user is not let into the panel, so it is not offered.
    assert ">Admin panel</a>" not in html
    assert html.count(">Log out</a>") == 1


def test_log_in_renders_in_the_store_shell(test_client, monkeypatch):
    """With AUTH_LOGIN_LAYOUT=public_base.html the sign-in page has the
    store's header and footer, not the admin sidebar."""
    monkeypatch.setitem(
        test_client.application.config, "AUTH_LOGIN_LAYOUT", "public_base.html"
    )
    html = test_client.get("/login").data.decode("utf-8")
    assert 'class="cms-public"' in html
    assert 'class="form-page"' in html
    assert "sidebar-header" not in html


def test_an_administrator_also_reaches_the_panel(test_client, monkeypatch):
    """The admin panel is offered to a role the admin feature lets in."""
    import flask_login.utils as flask_login_utils

    class _Admin:
        is_authenticated = True
        is_active = True
        active = True
        role = "admin"
        email = "admin@example.com"

    monkeypatch.setattr(flask_login_utils, "_get_user", lambda: _Admin())
    html = _home(test_client)
    if "admin.dashboard" in test_client.application.view_functions:
        assert ">Admin panel</a>" in html
    assert html.count(">Log out</a>") == 1


def test_the_theme_is_set_in_head_and_switched_from_the_header(test_client):
    """The script runs before the body, so a page never paints in the other
    theme first, and the button it listens to is in the header."""
    html, css = _skin_css(test_client)
    head, body = html.split("</head>", 1)
    match = re.search(r'<script src="([^"]*splent-theme\.js[^"]*)"></script>', head)
    assert match, "the theme script must load in <head>, without defer"
    assert test_client.get(match.group(1)).status_code == 200
    header = body.split("</header>", 1)[0]
    assert header.count("data-theme-toggle") == 1
    assert 'html[data-theme="dark"]' in css
