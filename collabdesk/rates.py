"""rates.py — Indian creator sponsorship rate estimator (CPM-based, stdlib only).

Written by GLM 5.3, reviewed and integrated by the coordinator.
Rates are starting-point estimates for negotiation, not market guarantees.
"""

_CPM = {  # INR per 1000 avg views, by niche
    "finance": 900, "tech": 750, "education": 600, "beauty": 550,
    "fitness": 500, "food": 450, "travel": 500, "gaming": 400,
    "entertainment": 350, "general": 450,
}
_MULT = {  # deliverable multipliers
    "integration_60s": 1.0, "dedicated_video": 2.2, "short_reel": 0.6,
    "story": 0.25, "community_post": 0.15, "live_mention": 0.4,
}
DELIVERABLES = tuple(_MULT)
NICHES = tuple(_CPM)


def _r100(x):
    return int(round(x / 100.0) * 100)


def estimate_rate(followers, avg_views, engagement_rate, niche, deliverable):
    """Estimate INR sponsorship rates for one deliverable."""
    if deliverable not in _MULT:
        raise ValueError(f"unknown deliverable: {deliverable!r}")
    cpm = float(_CPM.get(str(niche).lower().strip(), _CPM["general"]))
    mult = _MULT[deliverable]
    est = not avg_views or avg_views <= 0
    views = followers * 0.08 if est else avg_views
    er = engagement_rate or 0.0
    if er > 6:
        adj, note = 1.2, "engagement >6%: +20%"
    elif er < 1.5:
        adj, note = 0.75, "engagement <1.5%: -25%"
    else:
        adj, note = 1.0, "typical engagement"
    fair = views / 1000.0 * cpm * mult * adj
    vtxt = (f"{views:,.0f} views (est. 8% of {followers:,} followers)"
            if est else f"{views:,.0f} avg views")
    return {
        "low": _r100(fair * 0.7),
        "fair": _r100(fair),
        "high": _r100(fair * 1.4),
        "basis": f"₹{cpm:.0f} CPM ({niche}) × {vtxt} × {mult} ({deliverable}); {note}",
        "cpm_used": cpm,
    }


def rate_card(profile):
    """List of estimates for every deliverable.
    profile keys: followers, avg_views, engagement_rate, niche."""
    g = profile.get
    f, v = g("followers", 0), g("avg_views", 0)
    er, niche = g("engagement_rate", 0), g("niche", "general")
    return [{**estimate_rate(f, v, er, niche, d), "deliverable": d} for d in _MULT]
