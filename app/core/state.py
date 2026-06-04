import time


class _AppState:
    """Mutable application-level state set during lifespan startup."""
    start_time: float = 0.0

    def uptime_seconds(self) -> float:
        if not self.start_time:
            return 0.0
        return round(time.time() - self.start_time, 3)


app_state = _AppState()
