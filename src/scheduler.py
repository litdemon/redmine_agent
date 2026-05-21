from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.triggers.cron import CronTrigger


class ScheduleManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def _init_scheduler(self):
        jobstores = {"default": SQLAlchemyJobStore(url="sqlite:///jobs.sqlite")}
        self.scheduler = BackgroundScheduler(jobstores=jobstores)
        self._initialized = True

    def start(self):
        if not self._initialized:
            self._init_scheduler()
        if not self.scheduler.running:
            self.scheduler.start()

    def add_job(self, func, trigger_type, job_id, **kwargs):
        if not self._initialized:
            self._init_scheduler()
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
        trigger = CronTrigger(**kwargs) if trigger_type == "cron" else trigger_type
        return self.scheduler.add_job(func, trigger, id=job_id, replace_existing=True)

    def remove_job(self, job_id):
        if self._initialized and self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
            return True
        return False

    def list_jobs(self):
        if not self._initialized:
            return []
        return [{"id": job.id, "next_run_time": str(job.next_run_time)} for job in self.scheduler.get_jobs()]


scheduler_manager = ScheduleManager()
