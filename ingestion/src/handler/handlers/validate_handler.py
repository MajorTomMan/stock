from ingestion.src.model.k_line_bar import KLineBar


class ValidateHandler:
    def validate(self, data: KLineBar):
        raise NotImplementedError
