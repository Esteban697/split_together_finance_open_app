"""Domain constants shared by schemas and services."""

EXPENSE_CATEGORIES = frozenset(
    {
        "food_drink",
        "groceries",
        "housing",
        "transportation",
        "travel",
        "shopping",
        "entertainment",
        "health",
        "utilities",
        "other",
    }
)

DEFAULT_EXPENSE_CATEGORY = "other"
