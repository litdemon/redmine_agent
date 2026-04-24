"""
Centralized logging configuration for the Redmine Agent.
Integrates with FastAPI and provides structured logging for langgraph nodes.
"""

import logging
import logging.handlers
import os
import json
from datetime import datetime
from pathlib import Path


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""
    
    def format(self, record):
        log_data = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
        }
        
        # Add extra fields if present
        if hasattr(record, 'node_name'):
            log_data['node'] = record.node_name
        if hasattr(record, 'user_id'):
            log_data['user_id'] = record.user_id
        if hasattr(record, 'execution_time'):
            log_data['execution_time_ms'] = record.execution_time
        if hasattr(record, 'state_keys'):
            log_data['state_keys'] = record.state_keys
        if hasattr(record, 'tool_name'):
            log_data['tool'] = record.tool_name
            
        return json.dumps(log_data, ensure_ascii=False)


class ColoredFormatter(logging.Formatter):
    """Custom formatter with color support for console output"""
    
    COLORS = {
        'DEBUG': '\033[36m',      # Cyan
        'INFO': '\033[32m',       # Green
        'WARNING': '\033[33m',    # Yellow
        'ERROR': '\033[31m',      # Red
        'CRITICAL': '\033[41m',   # Red background
    }
    RESET = '\033[0m'
    
    def format(self, record):
        log_color = self.COLORS.get(record.levelname, self.RESET)
        
        # Format timestamp
        ct = self.converter(record.created)
        timestamp = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S')
        
        # Build base message
        msg = f"{log_color}[{timestamp}] [{record.levelname:8s}] {record.getMessage()}{self.RESET}"
        
        # Add context if available
        if hasattr(record, 'node_name'):
            msg = f"{log_color}[{timestamp}] [{record.levelname:8s}] [NODE: {record.node_name}] {record.getMessage()}{self.RESET}"
        
        if hasattr(record, 'execution_time'):
            msg += f" ({record.execution_time:.2f}ms)"
            
        return msg


def setup_logging(app_name: str = "redmine-agent", log_level: str = "INFO") -> logging.Logger:
    """
    Configure logging for the application.
    
    Args:
        app_name: Name of the application for log identification
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    
    Returns:
        Configured logger instance
    """
    
    # Create logs directory if it doesn't exist
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # Create logger
    logger = logging.getLogger(app_name)
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    
    # Remove existing handlers to prevent duplicates
    logger.handlers.clear()
    
    # Console Handler (with color)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    console_formatter = ColoredFormatter()
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # File Handler (JSON format)
    file_handler = logging.handlers.RotatingFileHandler(
        filename=log_dir / f"{app_name}.json.log",
        maxBytes=10485760,  # 10MB
        backupCount=5
    )
    file_handler.setLevel(logging.DEBUG)
    file_formatter = JSONFormatter()
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)
    
    # Text File Handler (for easy reading)
    text_handler = logging.handlers.RotatingFileHandler(
        filename=log_dir / f"{app_name}.log",
        maxBytes=10485760,  # 10MB
        backupCount=5
    )
    text_handler.setLevel(logging.DEBUG)
    text_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    text_handler.setFormatter(text_formatter)
    logger.addHandler(text_handler)
    
    return logger


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance for a specific module"""
    return logging.getLogger(f"redmine-agent.{name}")


def log_node_execution(node_name: str, status: str, execution_time: float = None, 
                      state_keys: list = None, user_id: str = None, **kwargs):
    """
    Log node execution with structured information.
    
    Args:
        node_name: Name of the langgraph node
        status: Execution status (START, SUCCESS, ERROR, SKIP)
        execution_time: Time taken to execute in milliseconds
        state_keys: Keys present in the state
        user_id: User ID if applicable
        **kwargs: Additional context information
    """
    logger = get_logger("agent")
    
    message = f"[{node_name}] {status}"
    
    extra = {
        'node_name': node_name,
    }
    
    if execution_time is not None:
        extra['execution_time'] = execution_time
    
    if state_keys:
        extra['state_keys'] = state_keys
    
    if user_id:
        extra['user_id'] = user_id
    
    for key, value in kwargs.items():
        extra[key] = value
    
    if status == "ERROR":
        logger.error(message, extra=extra)
    elif status == "SUCCESS":
        logger.info(message, extra=extra)
    else:
        logger.debug(message, extra=extra)


# Create a filter for adding context to all log records
class ContextFilter(logging.Filter):
    """Filter to add context information to log records"""
    
    def __init__(self):
        super().__init__()
        self.user_id = None
        self.request_id = None
    
    def filter(self, record):
        if self.user_id:
            record.user_id = self.user_id
        if self.request_id:
            record.request_id = self.request_id
        return True


# Global context filter
context_filter = ContextFilter()


def set_request_context(user_id: str = None, request_id: str = None):
    """Set request context for logging"""
    context_filter.user_id = user_id
    context_filter.request_id = request_id
