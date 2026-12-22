import { AsyncThunkPayloadCreator } from "@reduxjs/toolkit";
import { createEventSource } from "eventsource-client";
import { hideLoading, showLoading } from "react-redux-loading-bar";
import { createRequestHeader } from "../utils/RequestHeaders";

export enum SearchEventType {
  DOCUMENTS = "documents",
  AI_START = "ai_start",
  PROMPT = "prompt",
  AI_COMPLETE = "ai_complete",
  COMPLETE = "complete",
  ERROR = "error",
}

type ScopedSearchThunkApi<TPayload> = Parameters<
  AsyncThunkPayloadCreator<null, TPayload>
>[1];

export type ScopedSearchExecutor<TPayload> = AsyncThunkPayloadCreator<null, TPayload>;

interface ScopedSearchConfig<TPayload, TContext> {
  url: (payload: TPayload) => string;
  requestBody: (payload: TPayload) => unknown;
  beforeSearch?: (
    payload: TPayload,
    thunkApi: ScopedSearchThunkApi<TPayload>
  ) => TContext;
  shouldSkip?: (payload: TPayload) => boolean;
  onSkip?: (payload: TPayload, thunkApi: ScopedSearchThunkApi<TPayload>) => void;
  onMessage: (
    event: string,
    payload: unknown,
    thunkApi: ScopedSearchThunkApi<TPayload>,
    context: TContext | undefined
  ) => void;
  setDocumentLoading: (
    thunkApi: ScopedSearchThunkApi<TPayload>,
    value: boolean
  ) => void;
  setAiLoading: (thunkApi: ScopedSearchThunkApi<TPayload>, value: boolean) => void;
  errorLabel: string;
}

export const createScopedSearchSlice = <TPayload, TContext = undefined>(
  config: ScopedSearchConfig<TPayload, TContext>
): ScopedSearchExecutor<TPayload> => {
  let latestEventSource: ReturnType<typeof createEventSource> | null = null;

  return async (payload, thunkApi) => {
    const context = config.beforeSearch?.(payload, thunkApi);

    if (latestEventSource) {
      latestEventSource.close();
      latestEventSource = null;
      thunkApi.dispatch(hideLoading());
    }

    if (config.shouldSkip?.(payload)) {
      config.onSkip?.(payload, thunkApi);
      config.setDocumentLoading(thunkApi, false);
      config.setAiLoading(thunkApi, false);
      return null;
    }

    thunkApi.dispatch(showLoading());
    config.setDocumentLoading(thunkApi, true);
    config.setAiLoading(thunkApi, true);

    let eventSource: ReturnType<typeof createEventSource> | null = null;
    try {
      const headers = createRequestHeader();
      eventSource = createEventSource({
        url: config.url(payload),
        body: JSON.stringify(config.requestBody(payload)),
        fetch,
        method: "POST",
        headers: {
          ...headers.headers,
          Accept: "text/event-stream",
          "Content-Type": "application/json",
        },
        onMessage: ({ event, data }) => {
          if (eventSource !== latestEventSource) {
            return;
          }
          config.onMessage(event, JSON.parse(data), thunkApi, context);
        },
        onDisconnect: () => {
          eventSource?.close();
          if (eventSource === latestEventSource) {
            latestEventSource = null;
          }
          thunkApi.dispatch(hideLoading());
        },
      });
      latestEventSource = eventSource;
      return null;
    } catch (error) {
      console.error(`${config.errorLabel}:`, error);
      thunkApi.dispatch(hideLoading());
      config.setDocumentLoading(thunkApi, false);
      config.setAiLoading(thunkApi, false);
      eventSource?.close();
      throw error;
    }
  };
};
