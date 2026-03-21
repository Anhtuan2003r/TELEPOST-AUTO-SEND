"""Reporting service."""

from teleflow.app.db.models.campaign import Campaign


class ReportService:
    """Summarize campaign execution information."""

    def summarize_campaign(self, campaign: Campaign) -> dict[str, object]:
        last_run = campaign.runs[-1] if campaign.runs else None
        return {
            "campaign_id": campaign.id,
            "title": campaign.title,
            "last_run_time": last_run.finished_at if last_run else None,
            "next_run_time": campaign.schedule.next_run_at if campaign.schedule else None,
            "recent_errors": last_run.error_summary if last_run else None,
        }

