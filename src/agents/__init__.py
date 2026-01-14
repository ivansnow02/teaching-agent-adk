import logging
from dotenv import load_dotenv

# Initialize logger and environment first to avoid circular import issues
load_dotenv()
logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())

from .router.definition import root_agent

__all__ = ["root_agent", "logger"]
