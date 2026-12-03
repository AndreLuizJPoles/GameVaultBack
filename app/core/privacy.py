"""Privacy settings helpers for public profiles.

Defaults (applied when a key is missing from user_profiles.privacy_settings):

- profile_public: true
- show_library: true
- show_ratings: true
- show_lists: true
- show_followers: true

Private profile (profile_public=false): only the owner can see profile details and
sub-resources (library, ratings, lists, followers). Viewers get 404.
"""

from typing import Any

DEFAULT_PRIVACY_SETTINGS: dict[str, bool] = {
    "profile_public": True,
    "show_library": True,
    "show_ratings": True,
    "show_lists": True,
    "show_followers": True,
}


def merge_privacy_settings(raw: dict[str, Any] | None) -> dict[str, bool]:
    merged = dict(DEFAULT_PRIVACY_SETTINGS)
    if not raw:
        return merged
    for key in DEFAULT_PRIVACY_SETTINGS:
        if key in raw:
            merged[key] = bool(raw[key])
    return merged


def is_profile_public(privacy: dict[str, bool]) -> bool:
    return bool(privacy.get("profile_public", True))


def can_view_section(*, privacy: dict[str, bool], section: str, is_owner: bool) -> bool:
    if is_owner:
        return True
    if not is_profile_public(privacy):
        return False
    key = f"show_{section}"
    return bool(privacy.get(key, DEFAULT_PRIVACY_SETTINGS.get(key, True)))
