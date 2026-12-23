class PdfModuleError(Exception):
    """Base error. `status_code` is used by the API layer."""
    status_code = 400


class PaperNotFound(PdfModuleError):
    status_code = 404


class DocumentNotFound(PdfModuleError):
    status_code = 404


class InvalidPaperData(PdfModuleError):
    status_code = 422


class UnsupportedText(InvalidPaperData):
    pass


class IntegrityFailure(PdfModuleError):
    status_code = 409
