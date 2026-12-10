import React from "react";
import { render } from "@testing-library/react";
import { AmazonS3Provider } from "./AmazonS3Provider";

const props = {
  path: "mock path",
};

describe("AmazonS3Provider", () => {
  it("renders properly", () => {
    const { container: component } = render(<AmazonS3Provider {...props} />);
    expect(component).toMatchSnapshot();
  });
});

describe("AmazonS3Provider download", () => {
  const originalXhr = window.XMLHttpRequest;
  let disposition: string | null;
  let status: number;
  let downloadedName: string;
  let click: jest.SpyInstance;

  class FakeXhr {
    status = status;
    response = "file contents";
    responseType = "";
    onload: () => void;
    open = jest.fn();
    setRequestHeader = jest.fn();
    getResponseHeader = (header: string) =>
      header === "Content-Disposition" ? disposition : "text/plain";
    send = () => this.onload();
  }

  const download = () => {
    const provider: any = new (AmazonS3Provider as any)({ ...props, mineNumber: "123" });
    provider.filemanager = {
      path: "/",
      selectedItems: ["report.csv"],
      getSelectedFiles: () => [{ name: "report.csv" }],
      ajaxSettings: { downloadUrl: "http://localhost/download" },
    };
    provider.customDownload([]);
  };

  beforeEach(() => {
    status = 200;
    disposition = null;
    downloadedName = "";
    window.XMLHttpRequest = FakeXhr as any;
    window.URL.createObjectURL = jest.fn(() => "blob:mock");
    window.URL.revokeObjectURL = jest.fn();
    click = jest
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(function (this: HTMLAnchorElement) {
        downloadedName = this.download;
      });
  });

  afterEach(() => {
    window.XMLHttpRequest = originalXhr;
    click.mockRestore();
  });

  it("saves the file under the name from the response header", () => {
    disposition = 'attachment; filename="report.csv"';
    download();
    expect(downloadedName).toBe("report.csv");
  });

  it("falls back to a default name when the response has none", () => {
    download();
    expect(downloadedName).toBe("download");
  });

  it("does not save anything when the request fails", () => {
    status = 500;
    download();
    expect(click).not.toHaveBeenCalled();
  });
});
