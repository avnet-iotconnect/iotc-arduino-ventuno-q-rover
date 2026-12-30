# SPDX-License-Identifier: MIT
# Copyright (C) 2026 Avnet
# Authors: Zackary Andraka <zackary.andraka@avnet.com> et al.

# /IOTCONNECT sometimes delivers a command seconds late, or only when the next one is sent. The
# web dashboard adds the tag "#<id>@<send time, Unix ms>" to the end of each command, and re-sends
# it with the same id until the rover's telemetry shows that id. This filter runs only the first
# copy, and drops one that arrives too late to be safe to drive on. Commands without a tag, such as
# those from the /IOTCONNECT console, always run.

import re
from collections import deque

TAG_RE = re.compile(r"^#([A-Za-z0-9]{6,16})@(\d{10,13})$")
MAX_AGE_S = 5
# An age past this means the board's clock is wrong, not that the command is late.
CLOCK_SANITY_S = 86400


def split_tag(args):
    args = list(args or [])
    match = TAG_RE.match(args[-1]) if args else None
    if not match:
        return args, None, None
    return args[:-1], match.group(1), int(match.group(2)) / 1000


class DeliveryFilter:
    def __init__(self):
        self.recent_ids = deque(maxlen=50)
        self.newest_sent_at = 0.0

    # Returns (args without the tag, None) for a command to run, or (args, result) for one to skip.
    def check(self, args, now):
        args, command_id, sent_at = split_tag(args)
        if command_id is None:
            return args, None
        if command_id in self.recent_ids:
            return args, "ok: already received"
        age = now - sent_at
        if MAX_AGE_S < age < CLOCK_SANITY_S:
            # The id isn't remembered, so the dashboard's re-send, with a fresh time, still runs.
            return args, f"failed: expired, /IOTCONNECT delivered it {age:.0f} s after it was sent"
        self.recent_ids.append(command_id)
        if sent_at < self.newest_sent_at:
            return args, "failed: skipped, a newer command already ran"
        self.newest_sent_at = sent_at
        return args, None
