import { beforeEach, describe, expect, it } from "vitest";
import { rememberSetPassword, takeNextAfterSignIn } from "@/lib/auth";

describe("after sign-in destination", () => {
  beforeEach(() => localStorage.clear());

  it("goes home by default", () => {
    expect(takeNextAfterSignIn()).toBe("/");
  });

  it("goes to set-password once after asking for a link", () => {
    rememberSetPassword();
    expect(takeNextAfterSignIn()).toBe("/set-password");
    expect(takeNextAfterSignIn()).toBe("/");
  });

  it("ignores anything else stored under the key", () => {
    localStorage.setItem("studypilot:after-sign-in", "https://evil.example");
    expect(takeNextAfterSignIn()).toBe("/");
  });
});
