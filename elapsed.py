"""Elapsed time display for a small command-line timer."""


def format_elapsed(seconds: int) -> str:
    """Display elapsed time as MM:SS or, from one hour onward, HH:MM:SS."""
    if seconds < 0:
        raise ValueError("seconds must be non-negative")
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"
