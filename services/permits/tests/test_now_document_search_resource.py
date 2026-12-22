import asyncio
from unittest.mock import patch

from app.pipelines.document_search.resources import document_search_resource as resource
from app.pipelines.permit_condition_search.models.search_models import SearchParams


def test_now_search_keeps_path_scope_when_caller_supplies_scope_filter():
    application_guid = "3978b722-0416-4f3d-b8c1-f587f77a90e3"
    caller_guid = "74b59058-4be8-4efb-9a4f-2d991e4e63a2"

    class RetrievalPipeline:
        async def run_async_generator(self, data, include_outputs_from):
            self.data = data
            yield {"retriever": {"documents": []}}

    pipeline = RetrievalPipeline()

    async def read_events():
        return [
            event
            async for event in resource._stream_search_results(
                application_guid,
                SearchParams(
                    query="permit",
                    filters={
                        "operator": "OR",
                        "conditions": [
                            {
                                "field": "now_application_guid",
                                "operator": "==",
                                "value": caller_guid,
                            }
                        ],
                    },
                ),
            )
        ]

    with patch.object(resource, "now_document_search_retrieval_pipeline", pipeline):
        asyncio.run(read_events())

    filters = pipeline.data["retriever"]["filters"]
    assert filters["operator"] == "AND"
    assert filters["conditions"][0]["conditions"][0]["value"] == application_guid
    assert filters["conditions"][1]["conditions"][0]["value"] == caller_guid


def test_now_indexing_endpoints_are_retained():
    routes = {
        (method, route.path)
        for route in resource.router.routes
        for method in route.methods
    }

    assert ("POST", "/document_search/{now_application_guid}/index") in routes
    assert ("DELETE", "/document_search/{now_application_guid}/index") in routes
    assert ("GET", "/document_search/{now_application_guid}/index/status") in routes
