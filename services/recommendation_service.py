"""Scheme/loan/training recommendations for the 'Support' tab.

templates/index.html already has a Support section stating this is
"planned for the next stage" once 3-6 months of business history
exists. This service is a placeholder so the module boundary exists
ahead of that work — nothing in this iteration calls it, and no route
exposes it yet.
"""


def get_recommendations(business_profile):
    """Not implemented yet — there is no verified source of scheme/loan
    eligibility data to draw from. Returns an explicit not-available
    status rather than fabricating recommendations."""
    return {
        "status": "not_available",
        "message": (
            "Recommendations are not implemented yet — this needs a "
            "verified source of government scheme / loan eligibility "
            "data before it can produce anything trustworthy."
        ),
    }