import {
    setNowQuery,
    setNowFilters,
    setNowDocumentLoading,
    setNowAiLoading,
    updateNowSearchResults,
    updateNowPromptResults,
    searchNowApplicationDocuments,
    indexNowApplicationDocuments,
    cancelNowIndexing,
    fetchNowIndexingStatus,
    clearNowSearch,
    selectNowSearchQuery,
    selectNowSearchFilters,
    selectNowSearchResults,
    selectNowSearchLoading,
    selectNowDocumentLoading,
    selectNowAiLoading,
    selectNowAllFacets,
    selectNowIndexing,
    selectNowCancelling,
    selectNowIndexerStatus,
    selectNowIndexerStatusLoading,
    NowApplicationSearchFilters,
    SearchEventType,
    buildNowSearchFilters
} from '@mds/common/redux/slices/nowApplicationSearchSlice';
import { getStore } from "@mds/common/redux/rootState";
import CustomAxios from "@mds/common/redux/customAxios";
import { createEventSource } from "eventsource-client";

jest.mock('@mds/common/redux/customAxios', () => {
    const mockAxios = {
        post: jest.fn(),
        get: jest.fn(),
        delete: jest.fn(),
    };
    return jest.fn(() => mockAxios);
});

jest.mock('eventsource-client', () => ({
    createEventSource: jest.fn(),
}));

const flushPromises = async () => {
    return new Promise(resolve => setTimeout(resolve, 0));
};

describe('nowApplicationSearchSlice', () => {

    beforeEach(() => {
        jest.clearAllMocks();
    });

    describe('reducers and selectors', () => {
        it('should have the correct initial state', () => {
            const store = getStore();

            expect(selectNowSearchQuery(store.getState())).toBe('');
            expect(selectNowSearchFilters(store.getState())).toEqual([]);
            expect(selectNowSearchResults(store.getState())).toBeNull();
            expect(selectNowSearchLoading(store.getState())).toBeFalsy();
            expect(selectNowDocumentLoading(store.getState())).toBeFalsy();
            expect(selectNowAiLoading(store.getState())).toBeFalsy();
            expect(selectNowAllFacets(store.getState())).toEqual({});
            expect(selectNowIndexing(store.getState())).toBeFalsy();
            expect(selectNowCancelling(store.getState())).toBeFalsy();
            expect(selectNowIndexerStatus(store.getState())).toBeNull();
            expect(selectNowIndexerStatusLoading(store.getState())).toBeFalsy();
        });

        it('should handle setNowQuery action', () => {
            const store = getStore();
            const testQuery = 'test query';

            store.dispatch(setNowQuery(testQuery));

            expect(selectNowSearchQuery(store.getState())).toBe(testQuery);
        });

        it('should handle setNowFilters action', () => {
            const store = getStore();
            const testFilters: NowApplicationSearchFilters = [
                { category: 'Type', value: 'PDF' },
            ];

            store.dispatch(setNowFilters(testFilters));

            expect(selectNowSearchFilters(store.getState())).toEqual(testFilters);
        });

        it('should handle setNowDocumentLoading action', () => {
            const store = getStore();

            store.dispatch(setNowDocumentLoading(true));
            expect(selectNowDocumentLoading(store.getState())).toBe(true);

            store.dispatch(setNowDocumentLoading(false));
            expect(selectNowDocumentLoading(store.getState())).toBe(false);
        });

        it('should handle setNowAiLoading action', () => {
            const store = getStore();

            store.dispatch(setNowAiLoading(true));
            expect(selectNowAiLoading(store.getState())).toBe(true);

            store.dispatch(setNowAiLoading(false));
            expect(selectNowAiLoading(store.getState())).toBe(false);
        });

        it('should handle updateNowSearchResults action', () => {
            const store = getStore();
            const mockResults = {
                documents: [{ content: 'test content', id: '1' }],
                facets: { category: [{ value: 'Type', count: 1 }] }
            };

            store.dispatch(updateNowSearchResults(mockResults as any));

            expect(selectNowSearchResults(store.getState())).toEqual(mockResults);
            expect(selectNowAllFacets(store.getState())).toEqual(mockResults.facets);
        });

        it('should preserve filters when updating search results', () => {
            const store = getStore();
            const testFilters: NowApplicationSearchFilters = [
                { category: 'Type', value: 'PDF' }
            ];

            store.dispatch(setNowFilters(testFilters));

            const mockResults = {
                documents: [{ content: 'test content', id: '1' }],
                facets: { category: [{ value: 'Type', count: 1 }] }
            };

            store.dispatch(updateNowSearchResults(mockResults as any));

            expect(selectNowSearchFilters(store.getState())).toEqual(testFilters);
            expect(selectNowSearchResults(store.getState())).toEqual(mockResults);
        });

        it('should handle updateNowPromptResults action', () => {
            const store = getStore();
            const mockResults = {
                documents: [{ content: 'test content', id: '1' }],
                prompt: null
            };

            store.dispatch(updateNowSearchResults(mockResults as any));
            const promptData = { answers: ['test answer'] };
            store.dispatch(updateNowPromptResults(promptData as any));

            expect(selectNowSearchResults(store.getState())?.prompt).toEqual(promptData);
        });

        it('should clear search state when navigating to a different application', () => {
            const store = getStore();

            store.dispatch(setNowQuery('max annual tonnage'));
            store.dispatch(setNowFilters([{ category: 'Type', value: 'PDF' }]));
            store.dispatch(updateNowSearchResults({ documents: [{ content: 'result', id: '1' }] } as any));

            // Navigate to a different application
            store.dispatch(clearNowSearch('different-guid'));

            expect(selectNowSearchQuery(store.getState())).toBe('');
            expect(selectNowSearchFilters(store.getState())).toEqual([]);
            expect(selectNowSearchResults(store.getState())).toBeNull();
            expect(selectNowAllFacets(store.getState())).toEqual({});
        });

        it('should preserve search state when returning to the same application', () => {
            const store = getStore();
            const guid = 'app-guid-123';

            // Simulate a completed search on this application
            store.dispatch(clearNowSearch(guid)); // sets the stored guid
            store.dispatch(setNowQuery('max annual tonnage'));
            store.dispatch(updateNowSearchResults({ documents: [{ content: 'result', id: '1' }] } as any));

            // Navigate away and back to the same application
            store.dispatch(clearNowSearch(guid));

            expect(selectNowSearchQuery(store.getState())).toBe('max annual tonnage');
            expect(selectNowSearchResults(store.getState())).not.toBeNull();
        });
    });
});

describe('async actions', () => {
    it('should handle indexNowApplicationDocuments', async () => {
        const store = getStore();
        const mockPost = jest.fn().mockResolvedValue({ data: {} });
        (CustomAxios as jest.Mock).mockReturnValue({ post: mockPost });

        const promise = store.dispatch(
            indexNowApplicationDocuments({ mineGuid: 'mine-guid', nowApplicationGuid: 'test-guid' })
        );

        // wait a tick for pending
        expect(selectNowIndexing(store.getState())).toBe(true);

        await promise;
        expect(mockPost).toHaveBeenCalledWith(
            expect.stringContaining('/mines/mine-guid/search/index'),
            { source_types: ['now_application'], mode: 'full', now_application_guid: 'test-guid' },
            expect.anything()
        );
        expect(selectNowIndexing(store.getState())).toBe(false);
    });

    it('should handle cancelNowIndexing', async () => {
        const store = getStore();
        const mockDelete = jest.fn().mockResolvedValue({ data: {} });
        const mockGet = jest.fn().mockResolvedValue({ data: { status: 'cancelled' } });
        (CustomAxios as jest.Mock).mockReturnValue({ delete: mockDelete, get: mockGet });

        const promise = store.dispatch(cancelNowIndexing({ mineGuid: 'mine-guid', nowApplicationGuid: 'test-guid' }));

        expect(selectNowCancelling(store.getState())).toBe(true);

        await promise;
        expect(mockDelete).toHaveBeenCalled();
        expect(selectNowCancelling(store.getState())).toBe(false);
    });

    it('should handle fetchNowIndexingStatus', async () => {
        const store = getStore();
        const mockStatus = { status: 'success', items_processed: 5 };
        const mockGet = jest.fn().mockResolvedValue({ data: mockStatus });
        (CustomAxios as jest.Mock).mockReturnValue({ get: mockGet });

        const promise = store.dispatch(fetchNowIndexingStatus({ mineGuid: 'mine-guid', nowApplicationGuid: 'test-guid' }));

        expect(selectNowIndexerStatusLoading(store.getState())).toBe(true);

        await promise;
        expect(mockGet).toHaveBeenCalledWith(
            expect.stringContaining('/mines/mine-guid/search/index/status?now_application_guid=test-guid'),
            expect.anything()
        );
        expect(selectNowIndexerStatusLoading(store.getState())).toBe(false);
        expect(selectNowIndexerStatus(store.getState())).toEqual(mockStatus);
    });

    it('should handle searchNowApplicationDocuments with SSE success', async () => {
        const store = getStore();
        let onMessageHandler: any;
        let onDisconnectHandler: any;

        const mockClose = jest.fn();

        (createEventSource as jest.Mock).mockImplementation((options) => {
            onMessageHandler = options.onMessage;
            onDisconnectHandler = options.onDisconnect;
            return { close: mockClose };
        });

        const promise = store.dispatch(searchNowApplicationDocuments({
            nowApplicationGuid: 'test-guid',
            query: 'test',
            filters: [{ category: 'Type', value: 'PDF' }]
        }));

        // trigger SSE events
        if (onMessageHandler) {
            onMessageHandler({ event: SearchEventType.AI_START, data: '{}' });
            expect(selectNowAiLoading(store.getState())).toBe(true);

            onMessageHandler({ event: SearchEventType.DOCUMENTS, data: JSON.stringify({ documents: [] }) });
            expect(selectNowDocumentLoading(store.getState())).toBe(false);

            onMessageHandler({ event: SearchEventType.PROMPT, data: JSON.stringify({ answers: ['answer'] }) });

            onMessageHandler({ event: SearchEventType.AI_COMPLETE, data: '{}' });
            expect(selectNowAiLoading(store.getState())).toBe(false);
        }

        if (onDisconnectHandler) {
            onDisconnectHandler();
        }

        await promise;
        expect(createEventSource).toHaveBeenCalled();
    });

    it('should handle searchNowApplicationDocuments with SSE error event', async () => {
        const store = getStore();
        let onMessageHandler: any;

        (createEventSource as jest.Mock).mockImplementation((options) => {
            onMessageHandler = options.onMessage;
            return { close: jest.fn() };
        });

        const promise = store.dispatch(searchNowApplicationDocuments({
            nowApplicationGuid: 'test-guid',
            query: 'test',
            filters: []
        }));

        if (onMessageHandler) {
            onMessageHandler({ event: SearchEventType.ERROR, data: JSON.stringify({ message: 'test error' }) });
        }

        await promise;

        expect(selectNowAiLoading(store.getState())).toBe(false);
        expect(selectNowDocumentLoading(store.getState())).toBe(false);
        const results = selectNowSearchResults(store.getState());
        expect(results?.prompt?.answers?.[0]).toEqual('test error');
    });

    it('should handle searchNowApplicationDocuments eventSource setup failure', async () => {
        const store = getStore();

        (createEventSource as jest.Mock).mockImplementation(() => {
            throw new Error("setup error");
        });

        try {
            await store.dispatch(searchNowApplicationDocuments({
                nowApplicationGuid: 'test-guid',
                query: 'test',
                filters: []
            })).unwrap();
        } catch (e) {
            // expected
        }

        expect(selectNowSearchLoading(store.getState())).toBe(false);
    });

    it('closes an earlier search and ignores its results when a new search starts', async () => {
        const store = getStore();
        const searches = [];

        (createEventSource as jest.Mock).mockImplementation((options) => {
            const search = { onMessage: options.onMessage, onDisconnect: options.onDisconnect, close: jest.fn() };
            searches.push(search);
            return search;
        });
        const search = (query: string) => store.dispatch(searchNowApplicationDocuments({
            nowApplicationGuid: 'test-guid',
            query,
            filters: []
        }));

        await search('first');
        await search('second');
        const [firstSearch, secondSearch] = searches;

        expect(firstSearch.close).toHaveBeenCalled();
        expect(secondSearch.close).not.toHaveBeenCalled();

        secondSearch.onMessage({ event: SearchEventType.DOCUMENTS, data: JSON.stringify({ documents: ['second result'] }) });
        firstSearch.onMessage({ event: SearchEventType.DOCUMENTS, data: JSON.stringify({ documents: ['first result'] }) });
        expect(selectNowSearchResults(store.getState())).toEqual({ documents: ['second result'] });

        // The closed search's loading bar was hidden when it was closed, so only the latest search's remains
        secondSearch.onDisconnect();
        expect(store.getState().loadingBar.default).toBe(0);
    });

    it('closes an earlier search when there are no files to search, so its results do not replace the empty results', async () => {
        const store = getStore();
        const searches = [];

        (createEventSource as jest.Mock).mockImplementation((options) => {
            const search = { onMessage: options.onMessage, onDisconnect: options.onDisconnect, close: jest.fn() };
            searches.push(search);
            return search;
        });

        await store.dispatch(searchNowApplicationDocuments({
            nowApplicationGuid: 'test-guid',
            query: 'test',
            filters: []
        }));
        await store.dispatch(searchNowApplicationDocuments({
            nowApplicationGuid: 'test-guid',
            query: 'test',
            filters: [],
            documentManagerGuids: []
        }));
        const [earlierSearch] = searches;

        expect(searches).toHaveLength(1);
        expect(earlierSearch.close).toHaveBeenCalled();

        earlierSearch.onMessage({ event: SearchEventType.DOCUMENTS, data: JSON.stringify({ documents: ['earlier result'] }) });
        expect(selectNowSearchResults(store.getState())).toEqual({ documents: [], prompt: null });
        expect(store.getState().loadingBar.default).toBe(0);
    });
});

describe('buildNowSearchFilters', () => {
    it('sends no filters when none are selected', () => {
        expect(buildNowSearchFilters([])).toBeUndefined();
    });

    it('groups the selected filters into one "in" condition per category', () => {
        expect(buildNowSearchFilters([
            { category: 'document_type', value: 'Letter' },
            { category: 'document_type', value: 'Map' },
        ])).toEqual({
            operator: 'AND',
            conditions: [{ field: 'document_type', operator: 'in', value: ['Letter', 'Map'] }],
        });
    });

    it('limits the results to the given files, alongside the selected filters', () => {
        expect(buildNowSearchFilters([{ category: 'document_type', value: 'Letter' }], ['dm-1', 'dm-2'])).toEqual({
            operator: 'AND',
            conditions: [
                { field: 'document_type', operator: 'in', value: ['Letter'] },
                { field: 'document_manager_guid', operator: 'in', value: ['dm-1', 'dm-2'] },
            ],
        });
    });

    it('keeps an empty file limit rather than dropping it, which would search every file', () => {
        expect(buildNowSearchFilters([], [])).toEqual({
            operator: 'AND',
            conditions: [{ field: 'document_manager_guid', operator: 'in', value: [] }],
        });
    });

    it('sends the file limit with the search request', async () => {
        const store = getStore();
        (createEventSource as jest.Mock).mockImplementation(() => ({ close: jest.fn() }));

        store.dispatch(searchNowApplicationDocuments({
            nowApplicationGuid: 'test-guid',
            query: 'test',
            filters: [],
            documentManagerGuids: ['dm-1'],
        }));
        await Promise.resolve();

        const { body } = (createEventSource as jest.Mock).mock.calls.at(-1)[0];
        expect(JSON.parse(body).filters).toEqual({
            operator: 'AND',
            conditions: [{ field: 'document_manager_guid', operator: 'in', value: ['dm-1'] }],
        });
    });

    it("shows no results without searching when there are no files to search", async () => {
        const store = getStore();
        (createEventSource as jest.Mock).mockClear();

        await store.dispatch(searchNowApplicationDocuments({
            nowApplicationGuid: 'test-guid',
            query: 'test',
            filters: [{ category: 'document_type', value: 'Letter' }],
            documentManagerGuids: [],
        }));

        expect(createEventSource).not.toHaveBeenCalled();
        expect(selectNowSearchResults(store.getState())).toEqual({ documents: [], prompt: null });
        expect(selectNowSearchQuery(store.getState())).toBe('test');
        expect(selectNowSearchFilters(store.getState())).toEqual([{ category: 'document_type', value: 'Letter' }]);
        expect(selectNowSearchLoading(store.getState())).toBe(false);
        expect(selectNowDocumentLoading(store.getState())).toBe(false);
        expect(selectNowAiLoading(store.getState())).toBe(false);
    });
});
