from __future__ import annotations


def compute_effective_pts_ms(trigger_pts_ms: int, latency_offset_ms: int, duration_ms: int) -> int:
    """
    Wrap (trigger_pts_ms + latency_offset_ms) onto the circular loop [0, duration_ms).
    Negative offsets near 00:00 wrap cleanly to the tail of the preceding loop.
    """
    if duration_ms <= 0:
        raise ValueError(f"duration_ms must be > 0, got {duration_ms}")
    return (trigger_pts_ms + latency_offset_ms) % duration_ms


def evaluate_loop_crossing(
    prev_pts_ms: int,
    prev_loop: int,
    curr_pts_ms: int,
    curr_loop: int,
    target_pts_ms: int,
) -> int | None:
    """
    Determine if playback advanced across target_pts_ms between (prev_loop, prev_pts_ms)
    and (curr_loop, curr_pts_ms). Returns the loop index in which the trigger fired, or None.
    """
    if curr_loop < prev_loop:
        return None

    if curr_loop == prev_loop:
        if prev_pts_ms < target_pts_ms <= curr_pts_ms:
            return curr_loop
        return None

    # Playback wrapped across one or more loop boundaries
    if target_pts_ms > prev_pts_ms:
        return prev_loop
    if target_pts_ms <= curr_pts_ms:
        return curr_loop
    if (curr_loop - prev_loop) > 1:
        return curr_loop - 1
    return None
