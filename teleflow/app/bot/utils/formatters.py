"""UI text formatters."""

from teleflow.app.db.models.campaign import Campaign


def format_campaign_summary(campaign: Campaign) -> str:
    return (
        f"Campaign: {campaign.title}\n"
        f"Status: {campaign.status.value}\n"
        f"Mode: {campaign.schedule_mode.value}\n"
        f"Targets: {len(campaign.targets)}"
    )

