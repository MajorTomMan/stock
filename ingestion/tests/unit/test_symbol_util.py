import unittest

from ingestion.src.utils.symbol_util import SymbolUtil


class SplitCodeTest(unittest.TestCase):
    def test_shanghai_and_shenzhen(self):
        self.assertEqual(SymbolUtil.split_code("sh.600000"), ("SSE", "600000"))
        self.assertEqual(SymbolUtil.split_code("sz.000001"), ("SZSE", "000001"))

    def test_leading_zeros_are_kept(self):
        self.assertEqual(SymbolUtil.split_code("sz.000004")[1], "000004")

    def test_unsupported_codes_raise(self):
        for bad in ("bj.430047", "600000", "sh.6000", "sh.60000a", ""):
            with self.subTest(code=bad):
                with self.assertRaises(ValueError):
                    SymbolUtil.split_code(bad)


if __name__ == "__main__":
    unittest.main()
