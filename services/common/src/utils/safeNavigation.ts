import { ENVIRONMENT } from "@mds/common/constants/environment";
import { assignLocation } from "./windowLocation";

const toOrigin = (value?: string): string | null => {
  try {
    return new URL(value ?? "", window.location.origin).origin;
  } catch {
    return null;
  }
};

const getAllowedOrigins = (): Set<string> =>
  new Set(
    [window.location.origin, toOrigin(ENVIRONMENT.apiUrl), toOrigin(ENVIRONMENT.docManUrl)].filter(
      Boolean
    ) as string[]
  );

/**
 * Returns the resolved URL string if it is http(s) and points at the app, the core API,
 * or the document manager. Throws otherwise, so server-supplied values can never
 * redirect the user to an arbitrary origin or a javascript:/data: URL.
 */
export const getSafeNavigationUrl = (url: string): string => {
  let parsed: URL;
  try {
    parsed = new URL(url, window.location.origin);
  } catch {
    throw new Error("Invalid navigation URL");
  }
  if (!["http:", "https:"].includes(parsed.protocol) || !getAllowedOrigins().has(parsed.origin)) {
    throw new Error("Navigation to this URL is not permitted");
  }
  return parsed.toString();
};

/** Opens a validated URL in a new tab, or navigates the current window to it. */
export const navigateToSafeUrl = (url: string, newTab = false): void => {
  const safeUrl = getSafeNavigationUrl(url);
  if (newTab) {
    window.open(safeUrl, "_blank", "noopener,noreferrer");
  } else {
    assignLocation(safeUrl);
  }
};
