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


def recommendations_from_warnings(warnings):
    """Called by risk_service.assess_latest_record() right after every
    risk check, with that check's warning list. Same "not implemented"
    reasoning as get_recommendations() above — this project doesn't
    have a verified scheme/loan eligibility source yet, so this
    returns an empty list rather than inventing scheme names, instead
    of crashing the risk-assessment endpoint (which is what happened
    before this function existed at all: risk_service.py imports it,
    but it was never defined here).

    Once a verified eligibility source exists, this is the place to
    turn "which warnings fired" into "which schemes might be
    relevant" — kept separate from get_recommendations() above since
    that one takes a full business_profile and this one only sees the
    current warning list.
    """
    return []