import { ENVIRONMENT } from "@mds/common/constants/environment";
import { navigateToSafeUrl } from "@mds/common/utils/safeNavigation";
import CustomAxios from "../customAxios";
import {
  downloadFileFromDocumentManager,
  downloadNowDocument,
  downloadNrisDocument,
} from "./actionlessNetworkCalls";

jest.mock("@mds/common/utils/safeNavigation", () => ({ navigateToSafeUrl: jest.fn() }));
jest.mock("../customAxios", () => jest.fn());

describe("document downloads", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (CustomAxios as jest.Mock).mockReturnValue({
      get: jest.fn().mockResolvedValue({ data: { token_guid: "token-guid" } }),
    });
  });

  describe.each([
    [
      "downloadNrisDocument",
      (fileName: string) => downloadNrisDocument("external-id", "inspection-id", fileName),
      () => ENVIRONMENT.apiUrl,
    ],
    [
      "downloadNowDocument",
      (fileName: string) => downloadNowDocument("document-id", "application-guid", fileName),
      () => ENVIRONMENT.apiUrl,
    ],
    [
      "downloadFileFromDocumentManager",
      (fileName: string) =>
        downloadFileFromDocumentManager({
          document_manager_guid: "document-guid",
          document_name: fileName,
        }),
      () => ENVIRONMENT.docManUrl,
    ],
  ])("%s", (_name, download, baseUrl) => {
    it.each([
      ["report.PDF", true],
      ["report.csv", false],
    ])("navigates to the tokenized URL for %s (new tab: %s)", async (fileName, newTab) => {
      await download(fileName);

      expect(navigateToSafeUrl).toHaveBeenCalledWith(
        expect.stringContaining("token-guid"),
        newTab
      );
      expect((navigateToSafeUrl as jest.Mock).mock.calls[0][0].startsWith(baseUrl())).toBe(true);
    });
  });

  it("includes the document version when one is given", async () => {
    await downloadFileFromDocumentManager({
      document_manager_guid: "document-guid",
      document_manager_version_guid: "version-guid",
    });

    expect(navigateToSafeUrl).toHaveBeenCalledWith(
      expect.stringContaining("document_manager_version_guid=version-guid"),
      false
    );
  });
});
