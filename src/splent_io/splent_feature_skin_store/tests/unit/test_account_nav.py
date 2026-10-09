"""
The account entry of the store header, on a bare Flask app.

The entry is composed from what the product installs: each link appears
only when its endpoint exists, and the admin panel only for a role that may
open it. These tests build an app with exactly the endpoints a case needs,
so no database and no other feature is involved.
"""

import sys
import types

import flask_login.utils as flask_login_utils
import pytest
from flask import Blueprint, Flask
from flask_babel import Babel

from splent_framework.hooks import template_hooks
from splent_io.splent_feature_skin_store import hooks

ALL = ("auth", "apikeys", "admin")


def _app(*features):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "test"
    Babel(app)
    routes = {
        "auth": [
            ("/login", "login"),
            ("/logout", "logout"),
            ("/account", "my_account"),
        ],
        "apikeys": [("/developer/tokens", "index")],
        "admin": [("/admin", "dashboard")],
    }
    for name in features:
        bp = Blueprint(name, __name__)
        for rule, endpoint in routes[name]:
            bp.add_url_rule(rule, endpoint, lambda: "")
        app.register_blueprint(bp)
    return app


class _User:
    def __init__(self, role="user", active=True, email="dev@example.com"):
        self.is_authenticated = True
        self.role = role
        self.active = active
        self.email = email


class _Anonymous:
    is_authenticated = False


@pytest.fixture
def render(monkeypatch):
    """Render the entry for a user on an app with the given features."""
    monkeypatch.setattr(hooks, "get_config", lambda feature: {})

    def _render(user, features=ALL, path="/"):
        monkeypatch.setattr(flask_login_utils, "_get_user", lambda: user)
        with _app(*features).test_request_context(path):
            return str(hooks.store_auth_link())

    return _render


def test_anonymous_visitors_get_one_log_in_link(render):
    html = render(_Anonymous())
    assert html.count("<a ") == 1
    assert 'class="store-auth-link"' in html
    assert 'href="/login"' in html
    assert ">Log in</a>" in html


def test_a_signed_in_user_gets_account_tokens_and_log_out(render):
    html = render(_User(role="user"))
    assert 'href="/account"' in html and "My account" in html
    assert 'href="/developer/tokens"' in html and "API tokens" in html
    assert 'href="/logout"' in html and "Log out" in html
    assert 'href="/admin"' not in html
    assert 'href="/login"' not in html


def test_the_account_menu_names_who_is_signed_in(render):
    html = render(_User(email="dev@example.com"))
    assert "dev@example.com" in html


def test_the_email_is_escaped(render):
    html = render(_User(email="<b>x</b>@example.com"))
    assert "<b>x</b>" not in html
    assert "&lt;b&gt;" in html


def test_an_administrator_also_gets_the_admin_panel(render):
    html = render(_User(role="admin"))
    assert 'href="/admin"' in html and "Admin panel" in html


def test_an_inactive_administrator_does_not(render):
    """role_required refuses an inactive account, so the link would 403."""
    html = render(_User(role="admin", active=False))
    assert 'href="/admin"' not in html


def test_the_panel_roles_come_from_the_admin_feature(render, monkeypatch):
    """Staff open the dashboard in a product whose admin feature says so."""
    fake = types.ModuleType("splent_io.splent_feature_admin.routes")
    fake.PANEL_ROLES = ("admin", "staff")
    monkeypatch.setitem(sys.modules, fake.__name__, fake)
    assert 'href="/admin"' in render(_User(role="staff"))


def test_without_a_say_from_the_admin_feature_only_admins_get_it(render, monkeypatch):
    monkeypatch.delitem(
        sys.modules, "splent_io.splent_feature_admin.routes", raising=False
    )
    assert 'href="/admin"' not in render(_User(role="staff"))
    assert 'href="/admin"' in render(_User(role="admin"))


def test_links_to_absent_features_are_left_out(render):
    html = render(_User(role="admin"), features=("auth",))
    assert 'href="/developer/tokens"' not in html
    assert 'href="/admin"' not in html
    assert 'href="/account"' in html and 'href="/logout"' in html


def test_the_page_being_read_is_marked_current(render):
    html = render(_User(), path="/developer/tokens")
    assert 'href="/developer/tokens" class="is-current" aria-current="page"' in html


def test_without_auth_there_is_nothing_to_render(render):
    assert render(_Anonymous(), features=()) == ""
    assert render(_User(), features=()) == ""


@pytest.mark.parametrize("user", [_Anonymous(), _User(role="admin")])
def test_the_auth_header_setting_turns_the_entry_off(render, monkeypatch, user):
    """auth's 'Log in link in the header' switch governs this entry too, so
    the admin setting has a visible effect on the store."""
    monkeypatch.setattr(hooks, "get_config", lambda feature: {"nav_login": False})
    assert render(user) == ""


def test_the_entry_takes_over_the_slot_auth_fills(monkeypatch):
    """One entry, never two: the store's entry replaces auth's own link at
    the far right of the header instead of sitting next to it."""
    fake = types.ModuleType("splent_io.splent_feature_auth.hooks")

    def public_nav_account():
        return "auth"

    fake.public_nav_account = public_nav_account
    monkeypatch.setitem(sys.modules, fake.__name__, fake)
    monkeypatch.setattr(template_hooks, "_hooks", {})
    template_hooks.register_template_hook("layout.nav.end", public_nav_account)

    hooks.take_over_auth_header_entry()

    assert public_nav_account not in template_hooks.get_template_hooks("layout.nav.end")


def test_taking_over_is_soft_without_auth(monkeypatch):
    monkeypatch.setitem(sys.modules, "splent_io.splent_feature_auth.hooks", None)
    hooks.take_over_auth_header_entry()  # no exception


def test_the_entry_renders_at_the_far_right_of_the_header():
    assert hooks.store_auth_link in template_hooks.get_template_hooks("layout.nav.end")
    assert hooks.store_auth_link not in template_hooks.get_template_hooks("layout.nav")
