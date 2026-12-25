"""Hover menus for the navbar and st.menu_button, and links that switch pages without reloading the app."""

from urllib.parse import parse_qsl, urlsplit

import streamlit as st

from components import game

PAGES = {
    "/teams": "views/teams.py",
    "/player": "views/player.py",
    "/schedule": "views/schedule.py",
    "/leaders": "views/leaders.py",
    "/history": "views/history.py",
}

# Links keep real hrefs, so keyboard use, middle-click and "open in new tab" still work.
# The menus still open by click or keyboard; hovering is an extra for mouse users.
JS = """
export default function ({ setTriggerValue }) {
  window.__nbaNav?.abort();
  const controller = new AbortController();
  window.__nbaNav = controller;
  const options = { capture: true, signal: controller.signal };
  const SECTION = '[data-testid="stTopNavSection"], [data-testid="stMenuButtonButton"]';
  const MENU = '[data-testid="stTopNavPopoverBody"], [data-testid="stMenuButtonBody"]';
  const isOpen = (button) => button.getAttribute('aria-expanded') === 'true';
  const openSections = () => [...document.querySelectorAll(SECTION)].filter(isOpen);
  let hovering = false;
  let timer = null;

  document.addEventListener('pointerover', (event) => {
    if (event.pointerType !== 'mouse' || !(event.target instanceof Element)) return;
    const section = event.target.closest(SECTION);
    if (section) {
      clearTimeout(timer);
      timer = null;
      openSections().filter((b) => b !== section).forEach((b) => b.click());
      if (!isOpen(section)) section.click();
      hovering = true;
    } else if (event.target.closest(MENU)) {
      clearTimeout(timer);
      timer = null;
    } else if (hovering && !timer) {
      timer = setTimeout(() => {
        const closing = openSections();
        closing.forEach((b) => b.click());
        // Closing returns focus to the button; drop it so no outline is left behind.
        setTimeout(() => closing.forEach((b) => b.blur()), 50);
        hovering = false;
        timer = null;
      }, 250);
    }
  }, options);

  document.addEventListener('click', (event) => {
    if (!event.isTrusted || !(event.target instanceof Element)) return;
    // A mouse click on a menu that hovering already opened should not close it again.
    const section = event.target.closest(SECTION);
    if (section && hovering && event.detail > 0 && isOpen(section)) {
      event.preventDefault();
      event.stopPropagation();
      return;
    }
    const link = event.target.closest('.nba a[href^="/"]');
    if (!link || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    setTriggerValue('href', link.getAttribute('href'));
  }, options);

  return () => controller.abort();
}
"""

_component = st.components.v2.component("nba_nav", js=JS)


def mount():
    """Add the behavior to the page and follow any dashboard link that was just clicked."""
    href = _component(key="nba_nav", on_href_change=lambda: None).href
    if href:
        parts = urlsplit(href)
        params = dict(parse_qsl(parts.query))
        if "game" in params:  # game details open over the current page
            game.open_if_requested(params["game"])
        elif parts.path in PAGES:
            st.switch_page(PAGES[parts.path], query_params=params)
    elif "game" in st.query_params:
        # Opened from a link in a new tab. Drop the id so the next click does not reopen it.
        game.open_if_requested(st.query_params.pop("game"))
