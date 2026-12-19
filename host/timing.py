"""Classify samples within one run using board time only."""

from .decoder import Frame

HALF_RANGE = 1 << 31


class Timeline:
    def __init__(self):
        self._latest: Frame | None = None
        self._adjacent = False
        self.missing_seq = 0

    def observe(self, frame: Frame) -> tuple[str, int | None]:
        """Return an event and the eligible acquisition interval in microseconds."""
        prev = self._latest
        dt = None
        if prev is None:
            event = "start"
        elif frame.boot_id != prev.boot_id:
            event = "restart"
        else:
            step = (frame.seq - prev.seq) % (1 << 32)
            if step == 0 or step > HALF_RANGE:
                # Preserve the forward reference, but break timing adjacency.
                self._adjacent = False
                return ("duplicate" if step == 0 else "late"), None
            if step == HALF_RANGE:
                event = "ambiguous"
            elif frame.t_us <= prev.t_us:
                event = "clock_discontinuity"
            elif step > 1:
                self.missing_seq += step - 1
                event = f"gap:{step - 1}"
            else:
                event = "next"
                if self._adjacent:
                    dt = frame.t_us - prev.t_us

        self._latest = frame
        self._adjacent = True
        return event, dt
