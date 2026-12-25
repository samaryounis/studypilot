// Chart colors, from the theme's scales (globals.css). Checked with the
// dataviz palette validator against the white card: the coral mark clears
// 3:1, and the two heatmap steps read light to dark, the lighter at 2:1.
export const CHART = {
  mark: "#ff5a3c", // brand-500: bars, lines, meter fills, study days
  some: "#ff9a82", // a day with some study that was not a study day
  empty: "#eef0f6", // stone-100: nothing that day
  track: "#ffede8", // brand-100: a meter's unfilled part
  grid: "#e4e7f0", // stone-200: hairline gridlines
  axis: "#cdd2e0", // stone-300: the baseline
  text: "#5b6685", // stone-500: ticks, reference lines
  surface: "#ffffff", // the card
} as const;
