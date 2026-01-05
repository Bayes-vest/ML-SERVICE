"""
Task scheduler for batch jobs
"""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime

from app.core.config import settings
from app.core.logging import app_logger
from app.services.data_fetcher import daily_data_update, daily_batch_predictions


class JobScheduler:
    """Scheduler for background jobs"""
    
    def __init__(self):
        self.scheduler = AsyncIOScheduler()
    
    def setup_jobs(self):
        """Setup scheduled jobs"""
        
        # Parse time strings
        data_hour, data_minute = map(int, settings.DATA_UPDATE_TIME.split(':'))
        pred_hour, pred_minute = map(int, settings.BATCH_PREDICTION_TIME.split(':'))
        
        # Daily data update (runs at configured time, e.g., 01:00)
        self.scheduler.add_job(
            daily_data_update,
            trigger=CronTrigger(hour=data_hour, minute=data_minute),
            id='daily_data_update',
            name='Daily Stock Data Update',
            replace_existing=True
        )
        app_logger.info(
            f"Scheduled daily data update at {settings.DATA_UPDATE_TIME}"
        )
        
        # Daily batch predictions (runs after data update, e.g., 02:00)
        self.scheduler.add_job(
            daily_batch_predictions,
            trigger=CronTrigger(hour=pred_hour, minute=pred_minute),
            id='daily_batch_predictions',
            name='Daily Batch Predictions',
            replace_existing=True
        )
        app_logger.info(
            f"Scheduled daily batch predictions at {settings.BATCH_PREDICTION_TIME}"
        )
    
    def start(self):
        """Start the scheduler"""
        self.scheduler.start()
        app_logger.info("Job scheduler started")
    
    def shutdown(self):
        """Shutdown the scheduler"""
        self.scheduler.shutdown()
        app_logger.info("Job scheduler shutdown")


# Global scheduler instance
scheduler = JobScheduler()
