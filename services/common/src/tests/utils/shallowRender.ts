import { createRenderer } from "react-test-renderer/shallow";

/**
 * Shallow-renders an element (one level deep, children are not rendered) and returns the
 * renderer. Use getRenderOutput() for the output tree and getMountedInstance() for class components.
 */
export const shallowRenderer = (element: React.ReactElement) => {
  const renderer = createRenderer();
  renderer.render(element);
  return renderer;
};

/** Shallow-renders an element and returns its render output, e.g. for snapshots. */
export const shallowRender = (element: React.ReactElement) =>
  shallowRenderer(element).getRenderOutput();
