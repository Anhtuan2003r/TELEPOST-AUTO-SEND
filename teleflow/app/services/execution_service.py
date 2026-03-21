"""Campaign execution engine."""

import asyncio
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from teleflow.app.core.time import choose_delay, utc_now
from teleflow.app.db.models.campaign import Campaign, CampaignContentType, CampaignStatus
from teleflow.app.db.models.campaign_run import CampaignRun, CampaignRunItem, RunItemStatus, RunStatus
from teleflow.app.telegram_clients.factory import TelegramClientFactory

logger = logging.getLogger(__name__)


class ExecutionService:
    """Deliver campaign content target by target with retry and delay logic."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def run_campaign(
        self,
        campaign: Campaign,
        decrypted_session: str,
        *,
        cancel_event: asyncio.Event | None = None,
    ) -> CampaignRun:
        """Execute one campaign run."""

        campaign.status = CampaignStatus.RUNNING
        await self.session.commit()

        run = CampaignRun(
            campaign_id=campaign.id,
            started_at=utc_now(),
            status=RunStatus.STARTED,
            total_targets=len(campaign.targets),
            success_count=0,
            failed_count=0,
        )
        self.session.add(run)
        await self.session.flush()
        await self.session.commit()
        await self.session.refresh(run)

        client = TelegramClientFactory.create(decrypted_session, campaign.telegram_account.session_type)
        try:
            await client.connect()
            for target in sorted(campaign.targets, key=lambda item: item.position):
                if cancel_event is not None and cancel_event.is_set():
                    break
                item = await self._deliver_target(client, campaign, run.id, target.chat_id, target.topic_id)
                self.session.add(item)
                if item.status == RunItemStatus.SENT:
                    run.success_count += 1
                else:
                    run.failed_count += 1
                    if campaign.stop_on_fatal_error:
                        await self.session.commit()
                        break
                await self.session.commit()
                delay_seconds = choose_delay(campaign.min_delay_seconds, campaign.max_delay_seconds)
                if cancel_event is not None:
                    try:
                        await asyncio.wait_for(cancel_event.wait(), timeout=delay_seconds)
                        break
                    except asyncio.TimeoutError:
                        pass
                else:
                    await asyncio.sleep(delay_seconds)
        finally:
            await client.disconnect()

        was_cancelled = cancel_event is not None and cancel_event.is_set()
        run.status = RunStatus.PARTIAL if was_cancelled else (RunStatus.COMPLETED if run.failed_count == 0 else RunStatus.PARTIAL)
        run.finished_at = utc_now()
        if was_cancelled:
            campaign.status = CampaignStatus.PAUSED
        else:
            campaign.status = CampaignStatus.COMPLETED if run.failed_count == 0 else CampaignStatus.FAILED
        await self.session.commit()
        return run

    async def _deliver_target(
        self,
        client,
        campaign: Campaign,
        campaign_run_id: int,
        chat_id: int,
        topic_id: int | None,
    ) -> CampaignRunItem:
        """Send to one target with retry support."""

        attempts = 0
        last_error: Exception | None = None
        while attempts <= campaign.retry_limit:
            attempts += 1
            try:
                if campaign.content_type == CampaignContentType.TEXT:
                    response = await client.send_text(chat_id, campaign.message_text or "", topic_id)
                elif campaign.content_type == CampaignContentType.PHOTO:
                    response = await client.send_photo(chat_id, campaign.media_path or "", campaign.message_text or "", topic_id)
                else:
                    response = await client.send_video(chat_id, campaign.media_path or "", campaign.message_text or "", topic_id)
                return CampaignRunItem(
                    campaign_run_id=campaign_run_id,
                    chat_id=chat_id,
                    topic_id=topic_id,
                    status=RunItemStatus.SENT,
                    sent_message_id=response.get("message_id"),
                    attempt_count=attempts,
                    executed_at=utc_now(),
                )
            except Exception as exc:  # pragma: no cover - Telegram-side failures are integration-specific
                logger.warning("Delivery failed for chat_id=%s attempt=%s error=%s", chat_id, attempts, exc)
                last_error = exc

        return CampaignRunItem(
            campaign_run_id=campaign_run_id,
            chat_id=chat_id,
            topic_id=topic_id,
            status=RunItemStatus.FAILED,
            attempt_count=attempts,
            error_code=last_error.__class__.__name__ if last_error else None,
            error_message=str(last_error) if last_error else None,
            executed_at=utc_now(),
        )

