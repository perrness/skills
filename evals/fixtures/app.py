"""A small account service used for workflow trials."""


def valid_display_name(name):
    return 0 < len(name) <= 30


def can_export_people(role):
    """Decide who can export an account list containing names and emails."""
    return role in {"admin", "owner"}
