"""Elapsed time display for a small command-line timer."""


def format_elapsed(seconds: int) -> str:
    """Display a non-negative duration, preserving minutes and seconds."""
    if seconds < 0:
        raise ValueError("seconds must be non-negative")
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes % 60:02d}:{seconds:02d}"
