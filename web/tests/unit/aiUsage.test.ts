import { describe, expect, it } from "vitest";
import {
  featureBreakdown,
  featureLabel,
  periodText,
  personLabel,
  tokenCount,
  usd,
} from "@/lib/aiUsage";

describe("AI usage on the Admin page", () => {
  it("names each feature in the site's words, and keeps the server's order", () => {
    expect(featureLabel("quiz_gen")).toBe("Writing questions");
    expect(featureLabel("something_new")).toBe("something_new");
    expect(featureBreakdown({ embed: 30, chat: 12 })).toBe(
      "Search & indexing 30 · Tutor chat 12",
    );
    expect(featureBreakdown({})).toBe("");
  });

  it("shortens token counts", () => {
    expect(tokenCount(215)).toBe("215");
    expect(tokenCount(2492)).toBe("2.5K");
    expect(tokenCount(1_250_000)).toBe("1.3M");
  });

  it("shows a cost only when a price is set", () => {
    expect(usd(null)).toBe("—");
    expect(usd(0)).toBe("$0");
    expect(usd(0.0004)).toBe("<$0.01");
    expect(usd(0.4234)).toBe("$0.42");
  });

  it("says who a row is", () => {
    expect(
      personLabel({ user_id: "u1", name: "sara", email: "sara@uni.edu" }),
    ).toBe("sara");
    expect(
      personLabel({ user_id: "u1", name: null, email: "sara@uni.edu" }),
    ).toBe("sara@uni.edu");
    expect(personLabel({ user_id: null, name: null, email: null })).toBe(
      "Background work",
    );
  });

  it("words the period", () => {
    expect(periodText(1)).toBe("today");
    expect(periodText(30)).toBe("in the last 30 days");
  });
});
