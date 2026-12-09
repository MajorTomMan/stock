STOCK_FIELDS = {
    # 公共字段
    "basic": {
        "daily": {
            # 基础信息
            "trade_date": "trade_date",
            "code": "code",
            # 价格信息
            "open": "open",
            "high": "high",
            "low": "low",
            "close": "close",
            "pre_close": "pre_close",
            # 成交信息
            "volume": "volume",
            "amount": "amount",
            "pct_change": "pct_change",
        },
        # 周线、月线
        "period": {
            # 基础信息
            "trade_date": "trade_date",
            "code": "code",
            # 价格信息
            "open": "open",
            "high": "high",
            "low": "low",
            "close": "close",
            # 成交信息
            "volume": "volume",
            "amount": "amount",
            "pct_change": "pct_change",
        },
        # 分钟线
        "minute": {
            # 基础信息
            "trade_date": "trade_date",
            "trade_time": "trade_time",
            "code": "code",
            # 价格信息
            "open": "open",
            "high": "high",
            "low": "low",
            "close": "close",
            # 成交信息
            "volume": "volume",
            "amount": "amount",
        },
    },
    # BaoStock 数据源字段映射
    "bao": {
        "daily": {
            # 基础信息
            "trade_date": "date",
            "code": "code",
            # 价格信息
            "pre_close": "preclose",
            # 成交信息
            "pct_change": "pctChg",
            "turnover_rate": "turn",
            # 复权信息
            "adjust_flag": "adjustflag",
            # 交易状态
            "trade_status": "tradestatus",
            "is_st": "isST",
            # 估值指标
            "pe_ttm": "peTTM",
            "pb_mrq": "pbMRQ",
            "ps_ttm": "psTTM",
            "pcf_ncf_ttm": "pcfNcfTTM",
        },
        # 周线、月线
        "period": {
            # 基础信息
            "trade_date": "date",
            "code": "code",
            # 成交信息
            "pct_change": "pctChg",
            "turnover_rate": "turn",
            # 复权信息
            "adjust_flag": "adjustflag",
        },
        # 分钟线
        "minute": {
            # 基础信息
            "trade_date": "date",
            "trade_time": "time",
            "code": "code",
            # 复权信息
            "adjust_flag": "adjustflag",
        },
        # 证券基本信息
        "stock_basic": {
            "code": "code",
            "name": "code_name",
            "ipo_date": "ipoDate",
            "out_date": "outDate",
            "security_type": "type",
            "status": "status",
        },
    },
}

VALIDATE_RULE = {
    "bao": {
        "basic": {
            "code": ["required"],
            "trade_date": ["required"],
            "open": ["required", "non_negative"],
            "high": ["required", "non_negative", {"compare": "low"}],
            "low": ["required", "non_negative"],
            "close": ["required", "non_negative"],
            "volume": ["non_negative"],
            "amount": ["non_negative"],
        },
        "daily": {},
        "period": {
            "volume": ["required"],
            "amount": ["required"],
        },
        "minute": {
            "trade_time": ["required"],
            "volume": ["required"],
            "amount": ["required"],
        }
    }
}