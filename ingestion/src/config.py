import tomllib
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo


CONFIG_PATH = Path(__file__).resolve().parents[1] / "config.toml"


def load_config(path: Path = CONFIG_PATH) -> dict:
    with open(path,"rb") as file:
        config = tomllib.load(file)

    collection = config["collection"]
    start = date.fromisoformat(collection["start_date"])
    end = date.fromisoformat(collection["end_date"])

    if start > end:
        raise ValueError("初始化开始日期不能大于结束日期")

    for section,key,minimum in [
        ("collection","interval_days",1),
        ("collection","task_limit",0),
        ("collection","data_delay_days",0),
        ("scheduler","concurrency_limit",1),
        ("calendar","cache_days",1),
        ("retry","times",0)
    ]:
        value = config[section][key]
        if type(value) is not int or value < minimum:
            raise ValueError(f"配置 {section}.{key} 必须为不小于 {minimum} 的整数")

    scheduler = config["scheduler"]
    ZoneInfo(scheduler["timezone"])
    for key in ["name","cron"]:
        if not isinstance(scheduler[key],str) or not scheduler[key].strip():
            raise ValueError(f"配置 scheduler.{key} 不能为空")

    retry = config["retry"]
    delays = retry["delays"]
    if not isinstance(delays,list) or len(delays) != retry["times"]:
        raise ValueError("重试间隔数量必须与重试次数一致")
    for delay in delays:
        if type(delay) is not int or delay < 0:
            raise ValueError("重试间隔必须为非负整数")

    level = config["logging"]["level"]
    if level not in ["DEBUG","INFO","WARNING","ERROR","CRITICAL"]:
        raise ValueError("不支持的日志级别")

    return config


CONFIG = load_config()
