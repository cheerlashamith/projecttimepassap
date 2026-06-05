import logging
import json
import sys
import os
from datetime import datetime

class JSONFormatter(logging.Formatter):
    """Custom formatter to output JSON logs for observability"""
    def format(self, record):
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "funcName": record.funcName,
        }
        if hasattr(record, "division"):
            log_data["division"] = record.division
        if hasattr(record, "agent"):
            log_data["agent"] = record.agent
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_data)

def setup_logger(name: str = "AVPMAS") -> logging.Logger:
    """Sets up a structured JSON logger for the AVPMAS system."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JSONFormatter())
        logger.addHandler(handler)
    return logger

logger = setup_logger()
