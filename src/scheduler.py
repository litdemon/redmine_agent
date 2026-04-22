import os
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime

class ScheduleManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ScheduleManager, cls).__new__(cls)
            cls._instance._init_scheduler()
        return cls._instance

    def _init_scheduler(self):
        jobstores = {
            'default': SQLAlchemyJobStore(url='sqlite:///jobs.sqlite')
        }
        self.scheduler = BackgroundScheduler(jobstores=jobstores)
        self.scheduler.start()

    def add_job(self, func, trigger_type, job_id, **kwargs):
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
        
        if trigger_type == 'cron':
            trigger = CronTrigger(**kwargs)
        else:
            # interval or date can be added here
            trigger = trigger_type

        return self.scheduler.add_job(func, trigger, id=job_id, replace_existing=True)

    def remove_job(self, job_id):
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
            return True
        return False

    def list_jobs(self):
        jobs = self.scheduler.get_jobs()
        return [{"id": job.id, "next_run_time": str(job.next_run_time)} for job in jobs]

scheduler_manager = ScheduleManager()
