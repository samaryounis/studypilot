import type { QueryClient, QueryKey } from "@tanstack/react-query";

/**
 * Changes cached data without moving the time it was read. Timers count down
 * from the server's clock as it was when the data was read (dataUpdatedAt);
 * a plain setQueryData would reset that time to now, and the timer would
 * jump back up after every answer.
 */
export function patchQueryData<T>(
  queryClient: QueryClient,
  key: QueryKey,
  update: (old: T | undefined) => T | undefined,
): void {
  queryClient.setQueryData<T>(key, update, {
    updatedAt: queryClient.getQueryState(key)?.dataUpdatedAt,
  });
}
