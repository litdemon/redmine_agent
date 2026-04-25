from langchain_core.tools import tool
from src.scheduler import scheduler_manager
from src.logger import get_logger
import json

logger = get_logger("schedule_tools")

@tool
def manage_schedule(action: str, job_id: str = None, cron_expression: str = None, task_description: str = None):
    """
    Manages scheduled tasks for the agent.
    
    Args:
        action: 'add', 'remove', or 'list'.
        job_id: Unique identifier for the job.
        cron_expression: Cron format (e.g., '0 9 * * *' for daily at 9am). 
                         Supported fields: minute, hour, day, month, day_of_week.
        task_description: Description of the task to perform when triggered.
    """
    if action == 'list':
        return json.dumps(scheduler_manager.list_jobs())
    
    if action == 'remove':
        if not job_id: return "Error: job_id is required for removal."
        success = scheduler_manager.remove_job(job_id)
        return f"Job {job_id} {'removed' if success else 'not found'}."
    
    if action == 'add':
        if not all([job_id, cron_expression, task_description]):
            return "Error: job_id, cron_expression, and task_description are required to add a job."
        
        # Simple cron parsing: 'min hour day month day_of_week'
        parts = cron_expression.split()
        if len(parts) != 5:
            return "Error: cron_expression must have 5 parts (min hour day month day_of_week)."
        
        cron_kwargs = {
            "minute": parts[0],
            "hour": parts[1],
            "day": parts[2],
            "month": parts[3],
            "day_of_week": parts[4]
        }
        
        # In a real scenario, this would trigger an agent run with the task_description
        # For now, we'll just log the trigger
        def scheduled_task():
            logger.info("Scheduled task triggered: id=%s task=%s", job_id, task_description)
            # Here we could call a function that invokes the agent graph
            
        scheduler_manager.add_job(scheduled_task, 'cron', job_id, **cron_kwargs)
        return f"Job {job_id} added successfully for {cron_expression}."

    return "Error: Invalid action."
