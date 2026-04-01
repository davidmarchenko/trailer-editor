"""Structured logging and observability setup."""

import logging
import sys
from datetime import datetime
from typing import Any
import structlog

# Map string levels to logging module levels
LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}


def setup_logging(level: str = "INFO", json_output: bool = False) -> None:
    """Configure structured logging with structlog.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR)
        json_output: If True, output JSON logs (for production)
    """
    # Get numeric log level
    log_level = LOG_LEVELS.get(level.upper(), logging.INFO)

    # Shared processors for all outputs
    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
    ]

    if json_output:
        # JSON output for production/structured logging
        processors = shared_processors + [
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ]
    else:
        # Console output for development
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(colors=True),
        ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = None) -> structlog.stdlib.BoundLogger:
    """Get a configured logger instance.

    Args:
        name: Optional logger name for context

    Returns:
        Configured structlog logger
    """
    logger = structlog.get_logger()
    if name:
        logger = logger.bind(logger_name=name)
    return logger


class PipelineLogger:
    """Helper class for logging pipeline stage transitions."""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.logger = get_logger("pipeline")
        self.stage_start_times: dict[str, datetime] = {}

    def log_stage_start(self, stage: str, **context: Any) -> None:
        """Log the start of a pipeline stage.

        Args:
            stage: Stage name (e.g., "music_generation", "footage_generation")
            **context: Additional context to log
        """
        self.stage_start_times[stage] = datetime.now()
        self.logger.info(
            f"Stage started: {stage}",
            session_id=self.session_id,
            stage=stage,
            stage_number=self._get_stage_number(stage),
            **context,
        )

    def log_stage_complete(self, stage: str, **context: Any) -> None:
        """Log the completion of a pipeline stage.

        Args:
            stage: Stage name
            **context: Additional context to log
        """
        duration = None
        if stage in self.stage_start_times:
            duration = (
                datetime.now() - self.stage_start_times[stage]
            ).total_seconds()

        self.logger.info(
            f"Stage completed: {stage}",
            session_id=self.session_id,
            stage=stage,
            stage_number=self._get_stage_number(stage),
            duration_seconds=duration,
            **context,
        )

    def log_stage_error(self, stage: str, error: Exception, **context: Any) -> None:
        """Log a stage error.

        Args:
            stage: Stage name
            error: The exception that occurred
            **context: Additional context to log
        """
        self.logger.error(
            f"Stage failed: {stage}",
            session_id=self.session_id,
            stage=stage,
            stage_number=self._get_stage_number(stage),
            error=str(error),
            error_type=type(error).__name__,
            **context,
        )

    def _get_stage_number(self, stage: str) -> int:
        """Get the stage number for ordering."""
        stages = [
            "music_generation",
            "music_analysis",
            "music_editing",
            "shot_planning",
            "footage_generation",
            "assembly",
            "final_response",
        ]
        try:
            return stages.index(stage) + 1
        except ValueError:
            return 0


def log_progress(
    session_id: str,
    stage: str,
    status: str,
    message: str = "",
    **context: Any,
) -> dict:
    """Log progress for observability.

    This function is designed to be called as a tool by the agent.

    Args:
        session_id: Unique session identifier
        stage: Current pipeline stage
        status: Status (started, in_progress, completed, failed)
        message: Optional message
        **context: Additional context

    Returns:
        Log record as dict for tool response
    """
    logger = get_logger("progress")

    log_data = {
        "session_id": session_id,
        "stage": stage,
        "status": status,
        "message": message,
        "timestamp": datetime.now().isoformat(),
        **context,
    }

    if status == "failed":
        logger.error("Progress update", **log_data)
    else:
        logger.info("Progress update", **log_data)

    return log_data
