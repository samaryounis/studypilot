// Active study time on a page (spec §5.6): time counts while the page is
// visible and the student did something (moved, scrolled, typed, tapped) in
// the last 2 minutes. Pure, so it can be tested with made-up times.

export const BEAT_MS = 30_000;
export const IDLE_MS = 120_000;
export const MAX_BEAT_SECONDS = 60;

export class ActiveTime {
  private lastInput: number;
  private lastTick: number;
  private pendingMs = 0;

  constructor(now: number) {
    // Opening the page counts as doing something.
    this.lastInput = now;
    this.lastTick = now;
  }

  /**
   * The student did something. Input only reaches a visible page, so the
   * time up to now is counted first: after a pause, only up to 2 minutes of it.
   */
  input(now: number): void {
    this.tick(now, true);
    this.lastInput = now;
  }

  /**
   * Counts the time since the last tick. `visible`: the page was visible all
   * that time (call it as the page hides, and with false as it shows again).
   */
  tick(now: number, visible: boolean): void {
    const from = this.lastTick;
    this.lastTick = now;
    if (!visible) return;
    const until = Math.min(now, this.lastInput + IDLE_MS);
    if (until > from) this.pendingMs += until - from;
  }

  /** Whole seconds counted since the last take, at most a heartbeat's worth. */
  take(): number {
    const seconds = Math.min(
      Math.floor(this.pendingMs / 1000),
      MAX_BEAT_SECONDS,
    );
    this.pendingMs =
      seconds === MAX_BEAT_SECONDS ? 0 : this.pendingMs - seconds * 1000;
    return seconds;
  }
}
