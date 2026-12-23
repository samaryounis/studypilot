import { QueryClient } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { patchQueryData } from "@/lib/queryCache";

describe("patchQueryData", () => {
  it("changes the data but keeps the time it was read", async () => {
    const client = new QueryClient();
    await client.fetchQuery({
      queryKey: ["quiz"],
      queryFn: async () => ({ answered: 0 }),
    });
    const readAt = client.getQueryState(["quiz"])!.dataUpdatedAt;
    await new Promise((resolve) => setTimeout(resolve, 30));

    patchQueryData<{ answered: number }>(
      client,
      ["quiz"],
      (old) => old && { answered: 1 },
    );

    expect(client.getQueryData(["quiz"])).toEqual({ answered: 1 });
    expect(client.getQueryState(["quiz"])!.dataUpdatedAt).toBe(readAt);
  });
});
