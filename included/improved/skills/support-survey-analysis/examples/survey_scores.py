"""Score one closed invitation cohort without imputing missing responses."""

from collections.abc import Iterable


def score(invitations: Iterable[tuple[str, int | None]], *, instrument: str) -> dict[str, int | float | None]:
    """Use one row per eligible invitation, with None for a missing rating.

    Supported instruments are integer NPS (0 to 10) and top-two-box
    satisfaction (1 to 5). Reject conflicting IDs and invalid values.
    """
    if instrument not in ("nps", "csat_1_5"):
        raise ValueError("Choose nps or csat_1_5")
    seen: set[str] = set()
    responses = favorable = detractors = 0
    for identity, rating in invitations:
        if not isinstance(identity, str) or not identity.strip() or identity in seen:
            raise ValueError("Expected one row per distinct nonblank invitation ID")
        seen.add(identity)
        if rating is None:
            continue
        if type(rating) is not int:
            raise ValueError("Expected an integer rating or None")
        responses += 1
        if instrument == "nps" and 0 <= rating <= 10:
            favorable += rating >= 9
            detractors += rating <= 6
        elif instrument == "csat_1_5" and 1 <= rating <= 5:
            favorable += rating >= 4
        else:
            raise ValueError("Rating outside the instrument scale")
    result: dict[str, int | float | None] = {
        "invitations": len(seen),
        "responses": responses,
        "response_percent": 100 * responses / len(seen) if seen else None,
    }
    if instrument == "nps":
        result.update(
            promoters=favorable,
            passives=responses - favorable - detractors,
            detractors=detractors,
            nps=100 * (favorable - detractors) / responses if responses else None,
        )
    else:
        result.update(satisfied=favorable, csat_percent=100 * favorable / responses if responses else None)
    return result
