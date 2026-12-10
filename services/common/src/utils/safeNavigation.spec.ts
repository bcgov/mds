import { ENVIRONMENT } from "@mds/common/constants/environment";
import { getSafeNavigationUrl, navigateToSafeUrl } from "./safeNavigation";

describe("safeNavigation", () => {
  it("allows URLs on the API and document manager origins", () => {
    expect(getSafeNavigationUrl(`${ENVIRONMENT.apiUrl}/documents?token=abc`)).toContain(
      "token=abc"
    );
    expect(getSafeNavigationUrl(`${ENVIRONMENT.docManUrl}/documents?token=abc`)).toContain(
      "token=abc"
    );
  });

  it("allows same-origin relative URLs", () => {
    expect(getSafeNavigationUrl("/documents/1")).toBe(`${window.location.origin}/documents/1`);
  });

  it.each(["javascript:alert(1)", "data:text/html,hi", "https://evil.example.com/file"])(
    "rejects %s",
    (url) => {
      expect(() => getSafeNavigationUrl(url)).toThrow();
    }
  );

  it("opens validated URLs in a new tab without an opener", () => {
    const open = jest.spyOn(window, "open").mockImplementation(() => null);
    navigateToSafeUrl(`${ENVIRONMENT.apiUrl}/file.pdf`, true);
    expect(open).toHaveBeenCalledWith(
      expect.stringContaining("/file.pdf"),
      "_blank",
      "noopener,noreferrer"
    );
    open.mockRestore();
  });

  it("navigates the current window when a new tab is not requested", () => {
    // setupTests replaces window.location with a plain object, which has no assign()
    const assign = jest.fn();
    window.location.assign = assign;

    navigateToSafeUrl("/file.csv");

    expect(assign).toHaveBeenCalledWith(`${window.location.origin}/file.csv`);
    delete (window.location as any).assign;
  });

  it("rejects URLs that cannot be parsed", () => {
    expect(() => getSafeNavigationUrl("http://[")).toThrow("Invalid navigation URL");
  });

  it("ignores a configured origin that cannot be parsed", () => {
    const { apiUrl } = ENVIRONMENT;
    ENVIRONMENT.apiUrl = "http://[";

    expect(getSafeNavigationUrl("/documents/1")).toBe(`${window.location.origin}/documents/1`);

    ENVIRONMENT.apiUrl = apiUrl;
  });
});
