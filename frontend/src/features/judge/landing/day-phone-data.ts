/*
 * The made-up day of the phone in the morning slide (landing-scenes.css, redesign S9). The phone is a PICTURE of the product, labelled Demo like
 * the hero's used to be: the four levels, the clock and the cycles are constants of the picture, never a reading or a forecast. They are fixed
 * here, in one place, so the markup, the stylesheet and the tests agree on them (tests/unit/features/judge/landing/day-phone.test.ts).
 *
 * The scroll runs the clock linearly from SCRUB.from to SCRUB.to over the slide's pinned stretch, and the page comes to rest on four whole
 * pictures (the scroll-snap points of the slide): at RESTS, one minute each, equally spaced in the run, so the four rests are 0, 1/3, 2/3 and 3/3
 * of it. A level changes halfway between two rests (a layer fades OUT and then the next fades IN, never both at once, landing-scenes.css), so
 * each rest sits in the middle of its level. The sign's "until" is the time of the next change; the last level holds to the end of the strip.
 * The work and rest minutes are the demo prop of each level, equal to what the app's own parser of the action code makes of the mock day's
 * codes (the judge pages may not import worker code, ADR 0009 section 7; the test asserts the two agree).
 */

export type DemoLevel = "green" | "amber" | "orange" | "red";

/** What a level tells the worker to do, as the worker's Today parses it: nothing known (the site rules), a cycle, or a stop. */
export type DemoLead = { readonly kind: "siteRules" } | { readonly kind: "cycle"; readonly work: number; readonly rest: number } | { readonly kind: "stop" };

export interface DemoStep {
  readonly level: DemoLevel;
  /** The minute of the day (0 to 1439) this level starts. */
  readonly from: number;
  /** The clock time the sign says it holds until, "HH:MM". */
  readonly until: string;
  readonly lead: DemoLead;
  /** The action codes of the mock API's canned day for this level, which `actionPlan` parses (tests only). */
  readonly codes: readonly string[];
}

/** The strip of the day under the sign, in hours, and the clock's run while the slide is pinned, in minutes. */
export const STRIP = { from: 6, to: 18 } as const;
export const SCRUB = { from: 6 * 60, to: 14 * 60 } as const;

/** The four rests of the slide: 06:00, 08:40, 11:20 and 14:00, one level each (the scroll comes to rest only on these). */
export const RESTS: readonly { readonly level: DemoLevel; readonly minute: number }[] = [
  { level: "green", minute: 6 * 60 },
  { level: "amber", minute: 8 * 60 + 40 },
  { level: "orange", minute: 11 * 60 + 20 },
  { level: "red", minute: 14 * 60 },
] as const;

export const STEPS: readonly DemoStep[] = [
  { level: "green", from: 6 * 60, until: "07:20", lead: { kind: "siteRules" }, codes: [] },
  { level: "amber", from: 7 * 60 + 20, until: "10:00", lead: { kind: "cycle", work: 45, rest: 15 }, codes: ["cycle.medium.heavy.45-15"] },
  { level: "orange", from: 10 * 60, until: "12:40", lead: { kind: "cycle", work: 20, rest: 40 }, codes: ["cycle.high.heavy.20-40"] },
  { level: "red", from: 12 * 60 + 40, until: "17:00", lead: { kind: "stop" }, codes: ["stop-work"] },
] as const;

/** The picture at rest (no scroll animation: the plain page, small screens, reduced motion): ten fifteen, in the orange step. */
export const REST = { level: "orange", minute: 10 * 60 + 15 } as const;

/** Where in the scrub (0 to 1) a minute of the day falls. */
export function changeFraction(minute: number): number {
  return (minute - SCRUB.from) / (SCRUB.to - SCRUB.from);
}

export const clockText = (minute: number): string => `${String(Math.floor(minute / 60)).padStart(2, "0")}:${String(minute % 60).padStart(2, "0")}`;
