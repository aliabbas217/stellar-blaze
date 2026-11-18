import { readFileSync } from "node:fs";
import path from "node:path";
import { REST, RESTS, SCRUB, STEPS, STRIP, changeFraction, clockText } from "@/features/judge/landing/day-phone-data";
import { actionPlan } from "@/features/today/action-codes";

/*
 * The made-up day of the phone in the morning slide (redesign S9) is a set of constants of a PICTURE, never a reading. These tests keep the
 * picture consistent with itself (the four rests, the level changes between them, the labels the signs carry and the keyframes of the
 * stylesheet), and the demo cycles equal to what the app's own parser of the action code makes of the mock day's codes.
 */

const root = path.resolve(import.meta.dirname, "../../../../..");
const css = readFileSync(path.join(root, "src/styles/landing-scenes.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const tokens = readFileSync(path.join(root, "src/styles/tokens.css"), "utf8");

/** The opacity keyframes of a level layer: [percent, opacity] stops in order. */
function stops(name: string): [number, number][] {
  const start = css.indexOf(`@keyframes landing-level-${name} {`);
  if (start < 0) throw new Error(`no keyframes for ${name}`);
  let depth = 0;
  let end = start;
  for (let i = css.indexOf("{", start); i < css.length; i += 1) {
    if (css[i] === "{") depth += 1;
    if (css[i] === "}") depth -= 1;
    if (depth === 0) {
      end = i;
      break;
    }
  }
  const out: [number, number][] = [];
  for (const m of css.slice(start, end).matchAll(/([\d.%,\s]+)\{\s*opacity:\s*([\d.]+);/g)) {
    for (const p of (m[1] ?? "").split(",")) if (p.trim() !== "") out.push([Number.parseFloat(p), Number(m[2])]);
  }
  return out.sort((a, b) => a[0] - b[0]);
}

function opacityAt(points: [number, number][], percent: number): number {
  const first = points[0];
  const last = points.at(-1);
  if (first === undefined || last === undefined) return 0;
  if (percent <= first[0]) return first[1];
  if (percent >= last[0]) return last[1];
  for (let i = 0; i < points.length - 1; i += 1) {
    const a = points[i];
    const b = points[i + 1];
    if (a === undefined || b === undefined) continue;
    if (percent >= a[0] && percent <= b[0]) return b[0] === a[0] ? b[1] : a[1] + ((b[1] - a[1]) * (percent - a[0])) / (b[0] - a[0]);
  }
  return 0;
}

const untilMinute = (until: string): number => Number(until.slice(0, 2)) * 60 + Number(until.slice(3, 5));

describe("the demo day of the phone: the constants", () => {
  it("has the four levels in order, each starting where the previous one's `until` says, the clock running 06:00 to 14:00 over the strip 06:00 to 18:00", () => {
    expect(STEPS.map((s) => s.level)).toEqual(["green", "amber", "orange", "red"]);
    for (let i = 0; i < STEPS.length - 1; i += 1) {
      const step = STEPS[i];
      const next = STEPS[i + 1];
      if (step === undefined || next === undefined) throw new Error("step");
      expect(step.until, step.level).toBe(clockText(next.from));
    }
    expect(STEPS[0]?.from).toBe(SCRUB.from);
    expect(SCRUB).toEqual({ from: 360, to: 840 });
    expect(STRIP).toEqual({ from: 6, to: 18 });
    // the run stays inside the strip, and the last level holds past the end of the run
    expect(SCRUB.from).toBeGreaterThanOrEqual(STRIP.from * 60);
    expect(SCRUB.to).toBeLessThanOrEqual(STRIP.to * 60);
    const red = STEPS.at(-1);
    expect(red === undefined ? 0 : untilMinute(red.until)).toBeGreaterThan(SCRUB.to);
  });

  it("has four rests, equally spaced, 06:00, 08:40, 11:20 and 14:00 (0, 1/3, 2/3 and 3/3 of the run), one level each, each in the middle of its level", () => {
    expect(RESTS.map((r) => clockText(r.minute))).toEqual(["06:00", "08:40", "11:20", "14:00"]);
    expect(RESTS.map((r) => r.level)).toEqual(["green", "amber", "orange", "red"]);
    RESTS.forEach((rest, i) => {
      expect(changeFraction(rest.minute)).toBeCloseTo(i / 3, 9);
    });
    expect(RESTS[0]?.minute).toBe(SCRUB.from);
    expect(RESTS.at(-1)?.minute).toBe(SCRUB.to);
    RESTS.forEach((rest, i) => {
      const step = STEPS[i];
      expect(step?.level).toBe(rest.level);
      // the sign says what the picture at that rest says: its level has started and holds past the clock
      expect(rest.minute, rest.level).toBeGreaterThanOrEqual(step?.from ?? Infinity);
      expect(rest.minute, rest.level).toBeLessThan(untilMinute(step?.until ?? "00:00"));
    });
    // the level changes are halfway between two rests
    for (let i = 1; i < STEPS.length; i += 1) {
      const a = RESTS[i - 1]?.minute ?? 0;
      const b = RESTS[i]?.minute ?? 0;
      expect(STEPS[i]?.from, STEPS[i]?.level).toBe((a + b) / 2);
    }
  });

  it("the run is three equal steps, and the stylesheet gives it three steps of its own length (the rests are the snap points)", () => {
    expect(Number(/--slide-step: ([\d.]+)svh;/.exec(tokens)?.[1])).toBe(60);
    expect(tokens).toMatch(/--scene-span-morning: calc\(var\(--slide-step\) \* 3\);/);
    expect(RESTS).toHaveLength(4);
    // the run is the share of the `contain` range (100svh + the span) that the three steps make: the rests are then at 0, 1/3, 2/3 and 3/3 of the run in every window
    const share = Number(/--scene-morning-range: contain 0% contain ([\d.]+)%;/.exec(tokens)?.[1]);
    expect(share).toBeCloseTo(((3 * 60) / (100 + 3 * 60)) * 100, 3);
  });

  it("the picture at rest (the plain page, small screens, reduced motion) is ten fifteen in the orange step, with the clock it says", () => {
    const orange = STEPS.find((s) => s.level === REST.level);
    expect(orange).toBeDefined();
    expect(REST.minute).toBeGreaterThanOrEqual(orange?.from ?? Infinity);
    expect(clockText(REST.minute)).toBe("10:15");
    expect(REST.minute).toBeLessThan(untilMinute(orange?.until ?? "00:00"));
  });

  it("the work and rest minutes (and the stop and the site rules) are what the app's own parser makes of the mock day's codes", () => {
    for (const step of STEPS) {
      const plan = actionPlan(step.codes);
      if (step.lead.kind === "cycle") {
        expect(plan.lead, step.level).toEqual({ kind: "cycle", workMinutes: step.lead.work, restMinutes: step.lead.rest });
      } else {
        expect(plan.lead.kind, step.level).toBe(step.lead.kind);
      }
    }
  });

  it("clockText is HH:MM with Western digits", () => {
    expect(clockText(360)).toBe("06:00");
    expect(clockText(520)).toBe("08:40");
    expect(clockText(840)).toBe("14:00");
  });
});

describe("the demo day of the phone: the stylesheet agrees with the constants", () => {
  it("the clock keyframes run from the scrub's start to its end, in minutes", () => {
    const day = /@keyframes landing-day \{\s*from \{\s*--min: (\d+);\s*\}\s*to \{\s*--min: (\d+);\s*\}\s*\}/.exec(css);
    expect(day).not.toBeNull();
    expect([Number(day?.[1]), Number(day?.[2])]).toEqual([SCRUB.from, SCRUB.to]);
    expect(css).toMatch(/@property --min \{\s*syntax: "<integer>";\s*inherits: true;\s*initial-value: 360;/);
  });

  it("at each of the four rests exactly the intended layer has opacity 1 and the other three have opacity 0", () => {
    for (const rest of RESTS) {
      const at = changeFraction(rest.minute) * 100;
      for (const step of STEPS) expect(opacityAt(stops(step.level), at), `${step.level} at ${clockText(rest.minute)}`).toBe(step.level === rest.level ? 1 : 0);
    }
  });

  it("each level change is the meeting point of one layer fading OUT and the next fading IN, at the fraction of the run its clock time falls at, never both at once", () => {
    const names = STEPS.map((s) => s.level);
    for (let i = 0; i < names.length - 1; i += 1) {
      const out = stops(names[i] ?? "");
      const inn = stops(names[i + 1] ?? "");
      const at = changeFraction(STEPS[i + 1]?.from ?? 0) * 100;
      // at the change both are fully out; just before it the outgoing one is going out, just after it the incoming one is coming in
      expect(opacityAt(out, at), `${names[i] ?? ""} out at the change`).toBeCloseTo(0, 2);
      expect(opacityAt(inn, at), `${names[i + 1] ?? ""} still out at the change`).toBeCloseTo(0, 2);
      expect(opacityAt(out, at - 1.5)).toBeGreaterThan(0);
      expect(opacityAt(inn, at + 1.5)).toBeGreaterThan(0);
      for (let p = 0; p <= 100; p += 0.25) expect(Math.min(opacityAt(out, p), opacityAt(inn, p)), `${names[i] ?? ""}/${names[i + 1] ?? ""} at ${String(p)} %`).toBeLessThan(0.02);
    }
    expect(opacityAt(stops("green"), 0)).toBe(1);
    expect(opacityAt(stops("red"), 100)).toBe(1);
  });

  it("at every point of the run at most one layer has any opacity at all beyond rounding (a garbled cross-fade is two layers at once)", () => {
    for (let p = 0; p <= 100; p += 0.25) {
      const values = STEPS.map((s) => opacityAt(stops(s.level), p));
      expect(values.filter((v) => v > 0.02).length, `${String(p)} %`).toBeLessThanOrEqual(1);
    }
  });
});
