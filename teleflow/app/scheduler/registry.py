"""In-memory job registry."""


class JobRegistry:
    """Track scheduled campaign jobs."""

    def __init__(self) -> None:
        self._jobs: dict[str, str] = {}

    def set(self, campaign_key: str, job_id: str) -> None:
        self._jobs[campaign_key] = job_id

    def get(self, campaign_key: str) -> str | None:
        return self._jobs.get(campaign_key)

    def remove(self, campaign_key: str) -> None:
        self._jobs.pop(campaign_key, None)
