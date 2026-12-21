/**
 * Each course gets its own soft colour, by its place in the course list, so
 * the pills in the header and the cards on the home page match.
 */
export const COURSE_TONES = [
  { bg: "#E8F7F3", fg: "#0B6B58" }, // teal
  { bg: "#FFF1D6", fg: "#8A5A00" }, // sun
  { bg: "#FFEDE8", fg: "#B53A1C" }, // coral
  { bg: "#EFEBFF", fg: "#5B3FD1" }, // violet
  { bg: "#E6F0FF", fg: "#1D4FB8" }, // sky
] as const;

export type CourseTone = (typeof COURSE_TONES)[number];

export function courseTone(index: number): CourseTone {
  return COURSE_TONES[((index % COURSE_TONES.length) + COURSE_TONES.length) % COURSE_TONES.length];
}

/** The name on a pill: short names whole, long ones cut at a word. */
export function shortName(name: string, max = 22): string {
  if (name.length <= max) return name;
  const cut = name.slice(0, max);
  const space = cut.lastIndexOf(" ");
  return `${(space > 8 ? cut.slice(0, space) : cut).trimEnd()}…`;
}
