"""A profile's Apify budget: one account per profile, its day shared by every source that goes through Apify.

The day is the profile's `apify_daily_usd`, else `apify.daily_usd` (config/settings.yaml); each source may spend its
share of it (`apify.shares`), and never more than what is left of the whole day."""


def daily_usd(profile: dict, config: dict) -> float:
    """Dollars a day the profile's Apify account may spend, every source together."""
    return float(profile["apify_daily_usd"] if "apify_daily_usd" in profile else config["apify"]["daily_usd"])


def share(config: dict, source: str) -> float:
    """The part of a profile's Apify day `source` may spend (0 to 1); 0 for a source with no share."""
    return float(((config.get("apify") or {}).get("shares") or {}).get(source, 0))


def budget_left(profile: dict, config: dict, source: str, spent_today: float, spent_by_source: float) -> float:
    """Dollars `source` may still spend today for the profile: what is left of its share (`spent_by_source` spent
    by it today), at most what is left of the profile's whole Apify day (`spent_today` spent by every source)."""
    day = daily_usd(profile, config)
    return max(min(share(config, source) * day - spent_by_source, day - spent_today), 0.0)
