"""Switchable defects.

The application is correct by default. Each name below can be listed in the
SHOPFRONT_BUGS environment variable to inject one known defect, so that a test
suite can be checked for its ability to catch it (a simple form of mutation testing).
"""

from __future__ import annotations

from shopfront.config import Settings

#: name -> what goes wrong when the defect is switched on
CATALOG: dict[str, str] = {
    "coupon_after_tax": "The coupon discount is taken off after tax, so the tax is too high.",
    "slow_search": "Search takes about two seconds to answer.",
    "oversell": "Checkout does not check stock, so stock can go negative.",
    "sort_price_desc": "Sorting by 'price, high to low' returns low to high.",
    "free_shipping_off_by_one": "Free shipping starts above the threshold, not at it.",
}


def is_on(settings: Settings, name: str) -> bool:
    """Return True if the named defect is switched on."""
    if name not in CATALOG:
        raise KeyError(f"unknown bug: {name}")
    return name in settings.bugs
