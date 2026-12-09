import logging
import re
import tempfile
import unittest
from pathlib import Path

from ingestion.src.config import CONFIG, CONFIG_PATH, load_config
from ingestion.src.utils.log_util import RunLogHandler, get_logger


class ConfigTest(unittest.TestCase):

    def test_load_config(self):
        config = load_config()
        self.assertEqual(config,CONFIG)

    def test_invalid_task_limit(self):
        content = CONFIG_PATH.read_text(encoding="utf-8")
        content = re.sub(r"(?m)^task_limit\s*=.*$","task_limit = -1",content)
        # 独立测试配置，不修改正式配置
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text(content,encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(path)


class LogTest(unittest.TestCase):

    def test_get_logger(self):
        logger = get_logger(__name__)
        self.assertIs(logger,get_logger(__name__))
        self.assertEqual(logger.getEffectiveLevel(),getattr(logging,CONFIG["logging"]["level"]))

    def test_log_handler(self):
        root = logging.getLogger("ingestion")
        handlers = [handler for handler in root.handlers if isinstance(handler,RunLogHandler)]
        self.assertEqual(len(handlers),1)
        self.assertFalse(root.propagate)

    def test_log_message(self):
        logger = get_logger(__name__)
        with self.assertLogs(logger,level="INFO") as logs:
            logger.info("采集任务: %s","test")
        self.assertIn("采集任务: test",logs.output[0])


if __name__ == "__main__":
    unittest.main()
