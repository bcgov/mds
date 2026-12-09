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
    customExportConditions: [""],
    url: "http://localhost",
  },
  testEnvironment: "jest-environment-jsdom",
  setupFiles: ["./jest.polyfills.js", "jest-localstorage-mock", "jest-canvas-mock"],
  setupFilesAfterEnv: ["./src/setupTests.ts"],
  collectCoverageFrom: ["**/src/**/*.{js,ts,tsx}"],
  moduleNameMapper: {
    "@mds/common/(.*)": "<rootDir>/../common/src/$1",
    "@mds/common": "<rootDir>/../common/src/index",
    "@/(.*)": "<rootDir>/src/$1",
    "\\.(jpg|jpeg|png|gif|eot|otf|webp|svg|ttf|woff|woff2|mp4|webm|wav|mp3|m4a|aac|oga|pdf|xlsm)$":
      "<rootDir>/src/assetsTransformer.js",
    "\\.(css|less|scss)$": "<rootDir>/src/assetsTransformer.js",
    "^uuid$": "uuid",
    "^esm-browser$": "esm-browser",
  },

  transformIgnorePatterns: [
    // query-string v10, uuid v14 and their dependencies are ESM-only and must be transformed
    "/node_modules/(?!(query-string|filter-obj|split-on-first|uuid)/)",
    "vendor",
  ],
};
