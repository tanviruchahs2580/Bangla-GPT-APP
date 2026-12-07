/**
 * Khata pass (2026-12): the tutor history moved below the chat card, so on a
 * phone it sits under the first screen. `revealIfAbove` brings the card back
 * when a chat is opened from there; `scrollBehavior` is the reduced-motion
 * choice both tutor scrolls share.
 */
import { afterEach, describe, expect, it, vi } from "vitest";
import { revealIfAbove, scrollBehavior } from "../lib/motion";

function stubMotion(reduce: boolean) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn(() => ({ matches: reduce }) as unknown as MediaQueryList),
  );
}

function card(top: number) {
  const el = document.createElement("div");
  el.className = "chat-card";
  el.getBoundingClientRect = () => ({ top }) as DOMRect;
  const scroll = vi.fn();
  el.scrollIntoView = scroll;
  document.body.appendChild(el);
  return scroll;
}

afterEach(() => {
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

describe("scrollBehavior", () => {
  it("is smooth by default and instant under reduced motion", () => {
    stubMotion(false);
    expect(scrollBehavior()).toBe("smooth");
    stubMotion(true);
    expect(scrollBehavior()).toBe("auto");
  });
});

describe("revealIfAbove", () => {
  it("scrolls the card back when its top has gone above the viewport", () => {
    stubMotion(false);
    const scroll = card(-240);
    revealIfAbove(".chat-card");
    expect(scroll).toHaveBeenCalledWith({ block: "start", behavior: "smooth" });
  });

  it("jumps instead of gliding under reduced motion", () => {
    stubMotion(true);
    const scroll = card(-1);
    revealIfAbove(".chat-card");
    expect(scroll).toHaveBeenCalledWith({ block: "start", behavior: "auto" });
  });

  it("leaves a card that is already in view alone", () => {
    const scroll = card(0);
    revealIfAbove(".chat-card");
    expect(scroll).not.toHaveBeenCalled();
  });

  it("does nothing when the selector matches nothing", () => {
    expect(() => revealIfAbove(".chat-card")).not.toThrow();
  });
});
