_EXCHANGES = {"sh": "SSE", "sz": "SZSE"}



class SymbolUtil:

    @classmethod
    def split_code(self,code: str) -> tuple[str, str]:
        prefix, _, symbol = code.partition(".")
        exchange = _EXCHANGES.get(prefix.lower())
        if exchange is None or len(symbol) != 6 or not symbol.isdigit():
            raise ValueError(f"无法识别的证券代码: {code!r}")
        return exchange, symbol