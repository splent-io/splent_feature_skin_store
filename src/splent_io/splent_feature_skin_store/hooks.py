"""Storefront header hooks.

The store skin hides the CMS admin toolbar (see skin_store.css), so the
public header is the only place a signed-in reader finds their account. It
renders ONE entry at the far right of the header (``layout.nav.end``, past
the language switcher):

* "Log in" for anonymous visitors;
* an "Account" menu for signed-in readers, composed from what the product
  installs: My account, the API tokens page, the admin panel for a role
  that may open it, and Log out. A link appears only when its endpoint
  exists, so a product without apikeys or admin simply has fewer entries.

auth fills the same slot with its own Log in / Log out link. The store's
entry takes that slot over (:func:`take_over_auth_header_entry`) instead of
sitting next to it, and honours auth's "Log in link in the header" setting
(``AUTH_NAV_LOGIN``, or the Access panel), so there is never a second way in
and switching it off in the panel hides the entry on the store too.

SOFT dependency on every feature named here: in a product without auth (no
``auth.login``/``auth.logout`` endpoints or no ``flask_login``) the hook
renders nothing instead of breaking the page.
"""

import importlib
import sys

from flask_babel import gettext as _
from markupsafe import Markup

from splent_framework.hooks.template_hooks import (
    register_template_hook,
    remove_template_hook,
)
from splent_framework.settings.settings_schema import get_config

# The roles that may open the admin dashboard when the admin feature does
# not say (an older admin without PANEL_ROLES): the strictest reading.
_DEFAULT_PANEL_ROLES = ("admin",)

_CARET = (
    '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>'
)


def _panel_roles():
    """The roles the admin feature lets into its dashboard.

    Read from the admin feature's own PANEL_ROLES rather than copied here,
    so the link follows the gate. The routes module is already imported
    whenever its endpoints exist, so this never imports anything.
    """
    routes = sys.modules.get("splent_io.splent_feature_admin.routes")
    roles = getattr(routes, "PANEL_ROLES", None)
    return tuple(roles) if roles else _DEFAULT_PANEL_ROLES


def _account_links(user, endpoints):
    """(endpoint, label) of every account link this product can offer."""
    links = []
    if "auth.my_account" in endpoints:
        links.append(("auth.my_account", _("My account")))
    if "apikeys.index" in endpoints:
        links.append(("apikeys.index", _("API tokens")))
    if (
        "admin.dashboard" in endpoints
        and getattr(user, "active", False)
        and getattr(user, "role", None) in _panel_roles()
    ):
        links.append(("admin.dashboard", _("Admin panel")))
    return links


def _menu_item(endpoint, label, current):
    from flask import url_for

    mark = (
        Markup(' class="is-current" aria-current="page"') if endpoint == current else ""
    )
    return Markup('<li><a href="{}"{}>{}</a></li>').format(
        url_for(endpoint), mark, label
    )


def store_auth_link():
    try:
        from flask import current_app, request, url_for
        from flask_login import current_user

        if not get_config("auth").get("nav_login", True):
            return ""

        link = Markup('<a class="store-auth-link" href="{}">{}</a>')
        if not (current_user and getattr(current_user, "is_authenticated", False)):
            return link.format(url_for("auth.login"), _("Log in"))

        logout_url = url_for("auth.logout")
        links = _account_links(current_user, current_app.view_functions)
        if not links:
            return link.format(logout_url, _("Log out"))

        current = request.endpoint
        email = getattr(current_user, "email", None)
        who = (
            Markup('<li class="store-account__who">{}</li>').format(email)
            if email
            else ""
        )
        items = Markup("").join(_menu_item(ep, label, current) for ep, label in links)
        active = " is-active" if current in {ep for ep, _label in links} else ""
        return Markup(
            '<div class="site-nav__group store-account{}">'
            '<a class="store-account__link" href="{}">{}</a>'
            '<button class="site-nav__caret" type="button" aria-haspopup="true" '
            'aria-expanded="false" aria-label="{}">{}</button>'
            '<ul class="site-nav__menu store-account__menu">{}{}'
            '<li class="store-account__out"><a href="{}">{}</a></li></ul></div>'
        ).format(
            active,
            url_for(links[0][0]),
            _("Account"),
            _("Account menu"),
            Markup(_CARET),
            who,
            items,
            logout_url,
            _("Log out"),
        )
    except Exception:
        return ""


def take_over_auth_header_entry():
    """Remove auth's own header link, which this entry replaces.

    Looked up by module name, like a service_proxy lookup and never a static
    import, so a product without auth (or with an auth that has no header
    link) simply has nothing to remove.
    """
    try:
        auth_hooks = importlib.import_module("splent_io.splent_feature_auth.hooks")
        remove_template_hook("layout.nav.end", auth_hooks.public_nav_account)
    except Exception:
        pass


_THEME_ICONS = (
    '<svg class="icon-moon" width="16" height="16" viewBox="0 0 24 24" fill="none'
    '" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linej'
    'oin="round" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 '
    '0 21 12.79z"/></svg>'
    '<svg class="icon-sun" width="16" height="16" viewBox="0 0 24 24" fill="none"'
    ' stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejo'
    'in="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v'
    "2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.0"
    '7l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>'
)


def theme_script():
    """Set the light or dark theme in <head>, before the first paint.

    The same file splent.io and docs.splent.io load: the choice is one for the
    three sites.
    """
    try:
        from flask import url_for

        src = url_for("skin_store.assets", subfolder="js", filename="splent-theme.js")
        return Markup('<script src="{}"></script>').format(src)
    except Exception:
        return ""


def theme_toggle():
    label = _("Toggle color theme")
    return Markup(
        '<button class="store-theme" type="button" data-theme-toggle '
        'aria-label="{}" title="{}">{}</button>'
    ).format(label, label, Markup(_THEME_ICONS))


register_template_hook("layout.head", theme_script)
register_template_hook("layout.nav.end", theme_toggle)
register_template_hook("layout.nav.end", store_auth_link)
