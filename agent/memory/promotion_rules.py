"""Rules for promoting user-authored style edits into durable memory.

The system should be conservative: only promote a style edit after multiple consistent
repetitions and only when the pattern is clearly repeated across separate interactions.
Raw tool output, retrieved content, or auto-generated drafts should never be written into
long-term memory without explicit human review.
"""


def should_promote_style_edit(edit_count: int, consistent_pattern: bool) -> bool:
    """Return True only when the user has repeated the same style preference enough times.

    A conservative threshold is used so the assistant does not overfit to a single noisy
    edit or to a transient formatting preference.
    """
    if edit_count < 3:
        return False
    return consistent_pattern
