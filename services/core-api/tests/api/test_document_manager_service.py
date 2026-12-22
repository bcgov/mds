from io import BytesIO
from unittest.mock import MagicMock, patch

from app.api.services.document_manager_service import DocumentManagerService
from app.config import Config


def test_download_document_to_file_accepts_empty_headers_without_request_context():
    response = MagicMock()
    response.status_code = 200
    response.headers = {"content-disposition": "attachment; filename=document.pdf"}
    response.iter_content.return_value = [b"document content"]
    target = BytesIO()

    with (
        patch.object(
            DocumentManagerService, "create_download_token", return_value="test-token"
        ),
        patch(
            "app.api.services.document_manager_service.requests.get",
            return_value=response,
        ) as get,
    ):
        filename, result = DocumentManagerService.download_document_to_file(
            "document-guid",
            target,
            headers={},
        )

    assert filename == "document.pdf"
    assert result.getvalue() == b"document content"
    get.assert_called_once_with(
        url=f"{Config.DOCUMENT_MANAGER_URL}/documents?token=test-token",
        headers={},
        stream=True,
    )
