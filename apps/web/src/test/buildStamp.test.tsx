import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import BuildStamp, { buildLabel } from "../components/BuildStamp";

// vc204..vc238 all report versionName 0.15.0, so Android Settings cannot tell
// two installs apart. The footer stamp is the on-screen answer; the label
// builder is pure so the formatting is unit-tested without a device.
describe("buildLabel", () => {
  it("combines the Play versionCode with the short commit", () => {
    expect(buildLabel("9b3a70084145af7b210b7d83f84afeaaece79e9f", "239")).toBe(
      "build 239 · 9b3a700",
    );
  });

  it("prints whichever half is baked", () => {
    expect(buildLabel("9b3a70084145af7b210b7d83f84afeaaece79e9f")).toBe(
      "build 9b3a700",
    );
    expect(buildLabel("", "239")).toBe("build 239");
  });

  it("has no label when no identity is baked", () => {
    expect(buildLabel()).toBeNull();
    expect(buildLabel("   ", "  ")).toBeNull();
  });
});

describe("BuildStamp", () => {
  it("stays hidden outside a native shell", () => {
    // jsdom is a browser surface: Capacitor.isNativePlatform() is false, so
    // the web/PWA footer (and its visual snapshots) must not gain a line.
    const { container } = render(<BuildStamp />);
    expect(container.innerHTML).toBe("");
  });
});
