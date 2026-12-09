module.exports = {
  globalSetup: "<rootDir>/jest.globalSetup.js",
  transform: {
    "^.+\\.(t|j)sx?$": [
      "ts-jest",
      {
        tsconfig: "./tsconfig.json",
      },
    ],
  },
  maxWorkers: '50%',
  verbose: true,
  testEnvironmentOptions: {
    url: "http://localhost",
    customExportConditions: [""],
  },
  testEnvironment: "jest-environment-jsdom",
  setupFiles: ["./jest.polyfills.js", "jest-localstorage-mock", "jest-canvas-mock"],
  setupFilesAfterEnv: ["./src/setupTests.ts"],
  snapshotFormat: {
    escapeString: true,
    printBasicPrototype: true,
  },
  collectCoverageFrom: [
    "**/common/**/*.{js,ts,tsx}",
    "**/src/**/*.{js,ts,tsx}",
    "!src/index.{js,ts,tsx}",
    "!src/App.{js,ts,tsx}",
    "!src/fetchEnv.{js,ts,tsx}",
    "!src/assetsTransformer.{js,ts,tsx}",
    "!src/setupTests.{js,ts,tsx}",
    "!src/components/modalContent/config.{js,ts,tsx}",
    "!src/manualReporting/renderReport.{js,ts,tsx}",
  ],
  moduleNameMapper: {
    "@common/(.*)": "<rootDir>/common/$1",
    "@mds/common/(.*)": "<rootDir>/../common/src/$1",
    "@mds/common": "<rootDir>/../common/src/index",
    "@/(.*)": "<rootDir>/src/$1",
    "\\.(jpg|jpeg|png|gif|eot|otf|webp|svg|ttf|woff|woff2|mp4|webm|wav|mp3|m4a|aac|oga|pdf|xlsm)$":
      "<rootDir>/src/assetsTransformer.js",
    "\\.(css|less|scss)$": "<rootDir>/src/assetsTransformer.js",
    "^vendor/(.*)$": "<rootDir>/vendor/$1",
    "^uuid$": "uuid",
    "^esm-browser$": "esm-browser",
    "react-markdown": "<rootDir>/src/__mocks__/react-markdown.tsx",
    "remark-gfm": "<rootDir>/src/__mocks__/empty-mock.ts",
  },

  transformIgnorePatterns: [
    // query-string v10, uuid v14 and their dependencies are ESM-only and must be transformed
    "/node_modules/(?!(query-string|filter-obj|split-on-first|uuid)/)",
    "vendor",
  ],
  snapshotSerializers: ["enzyme-to-json/serializer"],
};
