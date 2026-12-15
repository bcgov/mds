// jsdom does not allow window.location methods to be stubbed, so calls that tests need to observe
// go through this module, which can be mocked.
export const assignLocation = (url: string): void => window.location.assign(url);

export const reloadLocation = (): void => window.location.reload();
