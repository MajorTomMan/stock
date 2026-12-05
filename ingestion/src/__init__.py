"""Market-data ingestion package."""

from pathlib import Path

from dotenv import load_dotenv


# 统一加载采集端环境变量，部署环境中的变量优先
ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(ENV_PATH, override=False)
