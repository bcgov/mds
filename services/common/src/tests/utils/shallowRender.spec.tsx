import React from "react";
import { shallowRender, shallowRenderer } from "./shallowRender";

const Child = () => <span>child</span>;

class ParentTest extends React.Component<{ name: string }, { clicked: boolean }> {
  state = { clicked: false };

  render() {
    return (
      <div>
        <h1>Hello {this.props.name}</h1>
        <Child />
      </div>
    );
  }
}

describe("shallowRender", () => {
  it("returns the render output without rendering children", () => {
    const output = shallowRender(<ParentTest name="child1" />);

    expect(output.type).toBe("div");
    const [heading, child] = React.Children.toArray(output.props.children) as React.ReactElement[];
    expect(heading.type).toBe("h1");
    expect(child.type).toBe(Child);
  });

  it("renders function components", () => {
    const output = shallowRender(<Child />);

    expect(output.type).toBe("span");
    expect(output.props.children).toBe("child");
  });
});

describe("shallowRenderer", () => {
  it("returns a renderer exposing the output and the mounted class instance", () => {
    const renderer = shallowRenderer(<ParentTest name="child1" />);

    expect(renderer.getRenderOutput().type).toBe("div");
    const instance = renderer.getMountedInstance();
    expect(instance).toBeInstanceOf(ParentTest);
    expect(instance.props.name).toBe("child1");
    expect(instance.state.clicked).toBe(false);
  });

  it("re-renders with new props", () => {
    const renderer = shallowRenderer(<ParentTest name="child1" />);
    renderer.render(<ParentTest name="child2" />);

    expect(renderer.getMountedInstance().props.name).toBe("child2");
  });
});
