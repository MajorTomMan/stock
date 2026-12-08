from ingestion.src.source.bao.bao_stock import BaoStock


k_line = BaoStock().fetch_k_line("sz.002084", "w", "2023-01-03", "2023-12-21")
print(k_line)