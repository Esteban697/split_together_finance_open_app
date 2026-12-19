"""Allowed avatar colors and a deterministic default for new users."""

from typing import Literal

AvatarColor = Literal[
    "mint",
    "sky",
    "violet",
    "amber",
    "rose",
    "lime",
    "cyan",
    "fuchsia",
    "orange",
    "emerald",
]

AVATAR_COLORS: tuple[str, ...] = (
    "mint",
    "sky",
    "violet",
    "amber",
    "rose",
    "lime",
    "cyan",
    "fuchsia",
    "orange",
    "emerald",
)


def default_avatar_color(seed: str) -> str:
    """Pick a stable color for a user without a saved preference."""
    return AVATAR_COLORS[sum(ord(character) for character in seed) % len(AVATAR_COLORS)]
