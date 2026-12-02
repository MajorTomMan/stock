import logging

from ingestion.src.config import CONFIG


class RunLogHandler(logging.Handler):

    def __init__(self):
        super().__init__()
        self.console = logging.StreamHandler()
        self.console.setFormatter(logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s - %(message)s"
        ))

    def emit(self,record: logging.LogRecord):
        # 在 Prefect 运行上下文中使用运行日志，独立执行时输出到终端
        try:
            from prefect import get_run_logger
            from prefect.exceptions import MissingContextError
        except ImportError:
            self.console.emit(record)
            return

        try:
            logger = get_run_logger()
        except MissingContextError:
            self.console.emit(record)
            return

        try:
            logger.log(record.levelno,record.getMessage(),exc_info=record.exc_info)
        except Exception:
            self.handleError(record)


def get_logger(name: str) -> logging.Logger:
    if not name.startswith("ingestion."):
        name = f"ingestion.{name}"

    return logging.getLogger(name)


root_logger = logging.getLogger("ingestion")
root_logger.setLevel(CONFIG["logging"]["level"])
root_logger.propagate = False

if not any(isinstance(handler,RunLogHandler) for handler in root_logger.handlers):
    root_logger.addHandler(RunLogHandler())
