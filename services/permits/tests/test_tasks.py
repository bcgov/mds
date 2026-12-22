from unittest.mock import MagicMock, patch

import pytest
from app.tasks.tasks import (
    run_document_indexing,
)


@pytest.fixture
def mock_search_client():
    with patch("app.tasks.tasks.now_document_search_search_client") as m:
        yield m

@pytest.fixture
def mock_indexing():
    with patch("app.tasks.tasks.delete_document_chunks") as m_del, \
         patch("app.tasks.tasks.extract_and_chunk_file") as m_ext, \
         patch("app.tasks.tasks.embed_chunks") as m_emb, \
         patch("app.tasks.tasks.push_to_index") as m_push:
        yield m_del, m_ext, m_emb, m_push

def test_run_document_indexing_now_scope_success(mock_search_client, mock_indexing):
    mock_del, mock_ext, mock_emb, mock_push = mock_indexing
    
    # Setup mocks
    mock_ext.return_value = (
        [{"content": "chunk1", "source_type": "now_application", "document_manager_guid": "doc1"}],
        [],
        {"di_pages": 2},
    )
    mock_emb.side_effect = lambda chunks, **kwargs: (
        kwargs["on_usage"]("now_application", "now_application:doc1", 17),
        [{"content": "chunk1", "embedding": [0.1]}],
    )[1]
    mock_push.return_value = 1
    
    # Patch update_state on the task object itself
    with patch.object(run_document_indexing, "update_state") as mock_update_state:
        tmp_paths = ["/tmp/file1.pdf"]
        doc_meta_list = [{"document_manager_guid": "doc1"}]
        
        result = run_document_indexing.run("now_application", "now_guid", tmp_paths, doc_meta_list)
        
        assert result["succeeded"] == 1
        assert result["chunk_count"] == 1
        assert result["usage"][0] == {
            "source_type": "now_application",
            "item_key": "now_application:doc1",
            "meter": "di_pages",
            "model": "prebuilt-layout",
            "quantity": 2,
        }
        assert result["usage"][1]["meter"] == "embedding_tokens"
        assert result["usage"][1]["quantity"] == 17
        mock_del.assert_called_once()
        mock_ext.assert_called_once()
        mock_emb.assert_called_once()
        mock_push.assert_called_once()
        assert mock_update_state.called

def test_run_document_indexing_now_scope_no_chunks(mock_search_client, mock_indexing):
    mock_del, mock_ext, mock_emb, mock_push = mock_indexing
    
    mock_ext.return_value = ([], [], {"di_pages": 0})
    
    with patch.object(run_document_indexing, "update_state"):
        result = run_document_indexing.run("now_application", "now_guid", ["/tmp/f1"], [{"document_manager_guid": "d1"}])
        
        assert result["succeeded"] == 0
        assert result["chunk_count"] == 0
        assert result["usage"][0]["meter"] == "di_pages"
        mock_push.assert_not_called()

def test_run_document_indexing_now_scope_cleanup(mock_search_client, mock_indexing):
    mock_del, mock_ext, mock_emb, mock_push = mock_indexing
    mock_ext.return_value = ([], [], {"di_pages": 0})
    
    with patch.object(run_document_indexing, "update_state"):
        with patch("os.unlink") as mock_unlink:
            run_document_indexing.run("now_application", "now_guid", ["/tmp/f1"], [{"document_manager_guid": "d1"}])
            mock_unlink.assert_called_once_with("/tmp/f1")

def test_run_document_indexing_now_scope_error_cleanup(mock_search_client, mock_indexing):
    mock_del, mock_ext, mock_emb, mock_push = mock_indexing
    mock_ext.side_effect = Exception("error")
    
    with patch.object(run_document_indexing, "update_state"):
        with patch("os.unlink") as mock_unlink:
            with pytest.raises(Exception):
                run_document_indexing.run("now_application", "now_guid", ["/tmp/f1"], [{"document_manager_guid": "d1"}])
            mock_unlink.assert_called_once_with("/tmp/f1")


def test_run_document_indexing_uses_mine_scope(mock_search_client, mock_indexing):
    mock_del, mock_ext, mock_emb, mock_push = mock_indexing
    mock_ext.return_value = (
        [{
            "content": "chunk",
            "source_type": "mine_document",
            "document_manager_guid": "doc1",
        }],
        [],
        {"di_pages": 1},
    )
    mock_emb.side_effect = lambda chunks, **kwargs: (
        kwargs["on_usage"]("mine_document", "mine_document:doc1", 4),
        chunks,
    )[1]
    mock_push.return_value = 1

    with patch.object(run_document_indexing, "update_state"):
        result = run_document_indexing.run(
            "mine",
            "mine-guid",
            ["/tmp/doc.pdf"],
            [{
                "document_manager_guid": "doc1",
                "mine_guid": "mine-guid",
                "source_type": "mine_document",
            }],
        )

    mock_del.assert_called_once_with(
        mock_search_client,
        "doc1",
        scope_field="mine_guid",
        scope_guid="mine-guid",
    )
    assert result["succeeded"] == 1
    assert result["usage"][1]["quantity"] == 4


def test_run_document_indexing_rejects_unknown_scope():
    with pytest.raises(ValueError, match="Unsupported document-indexing scope"):
        run_document_indexing.run("unsupported", "scope-guid", [], [])


def test_run_permit_condition_pipeline_success():
    from app.tasks.tasks import run_permit_condition_pipeline
    
    mock_pipeline_instance = MagicMock()
    mock_pipeline_instance.run.return_value = {
        "combine_metadata": {
            "conditions": MagicMock(model_dump=lambda: [{"id": 1}])
        }
    }
    
    with patch("app.tasks.tasks.permit_condition_pipeline", return_value=mock_pipeline_instance), \
         patch.object(run_permit_condition_pipeline, "update_state") as mock_update_state:
        
        result = run_permit_condition_pipeline.run("test.pdf", {"mine_guid": "123"})
        
        assert result == [{"id": 1}]
        assert mock_update_state.called
        mock_pipeline_instance.run.assert_called_once()
