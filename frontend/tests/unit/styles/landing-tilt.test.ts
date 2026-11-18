import { readFileSync } from "node:fs";
import path from "node:path";

/*
 * The landing's entry tilt is ONE gated CSS block (src/styles/landing-tilt.css, redesign S8). These tests read that file and hold it to the
 * rules it was built under: the gate, transform only, flat at the end, no scroll snapping or pinning, mirrored in right to left, tokens.
 * What the browser does with it is measured in tests/e2e/judge-landing-tilt.spec.ts.
 */

const root = path.resolve(import.meta.dirname, "../../..");
const css = readFileSync(path.join(root, "src/styles/landing-tilt.css"), "utf8");
/** The file without its comments, so a rule named in the prose is not mistaken for a rule. */
const code = css.replace(/\/\*[\s\S]*?\*\//g, "");
const tokens = readFileSync(path.join(root, "src/styles/tokens.css"), "utf8");

/** The body of the first rule whose selector is `selector` (the files here have no nested braces inside a declaration block). */
function body(source: string, selector: string): string {
  const start = source.indexOf(`${selector} {`);
  if (start < 0) throw new Error(`no rule ${selector}`);
  const open = source.indexOf("{", start);
  return source.slice(open + 1, source.indexOf("}", open));
}

describe("landing-tilt.css: the gate", () => {
  it("is gated on ALL five conditions, in one media query around one @supports", () => {
    const media = /@media ([^{]+) \{/.exec(code)?.[1] ?? "";
    expect(media.split(" and ")).toEqual(["(min-width: 1100px)", "(min-height: 640px)", "(hover: hover)", "(pointer: fine)", "(prefers-reduced-motion: no-preference)"]);
    expect(code).toMatch(/@supports \(animation-timeline: view\(\)\) \{/);
    // nothing is outside the gate: the file's only top-level at-rule is that media query
    const outside = code.replace(/@media[\s\S]*$/, "").trim();
    expect(outside).toBe("");
    expect(code.match(/@media/g)).toHaveLength(1);
    expect(code.match(/@supports/g)).toHaveLength(1);
  });

  it("a section is a screen by min-height only, never height, and its content is centred", () => {
    const rule = body(code, "[data-landing-story]");
    expect(rule).toMatch(/min-height: var\(--tilt-section-height\)/);
    expect(rule).toMatch(/align-content: center/);
    expect(code).not.toMatch(/(^|[^-\w])(max-)?height\s*:/m);
    expect(tokens).toMatch(/--tilt-section-height: min\(88svh, 52rem\);/);
  });
});

describe("landing-tilt.css: the animation", () => {
  const rule = body(code, "[data-tilt]");
  const keyframes = (() => {
    const start = code.indexOf("@keyframes landing-tilt-settle");
    const end = code.indexOf("[data-tilt] {", start);
    return code.slice(start, end);
  })();

  it("is a native view timeline over the entry only, linear, filled backwards (before the range: the pose; after it: no effect at all)", () => {
    expect(rule).toMatch(/animation: landing-tilt-settle linear backwards;/);
    expect(rule).toMatch(/animation-timeline: view\(\);/);
    expect(rule).toMatch(/animation-range: entry 0% entry 70%;/);
    // the timeline is declared AFTER the shorthand (the shorthand resets it)
    expect(rule.indexOf("animation-timeline")).toBeGreaterThan(rule.indexOf("animation: "));
  });

  it("moves transform and nothing else, from a tilted pose to `none` (flat, no containing block at rest)", () => {
    const props = [...keyframes.matchAll(/^\s*([a-z-]+)\s*:/gm)].map((m) => m[1]);
    expect(new Set(props)).toEqual(new Set(["transform"]));
    expect(keyframes).toMatch(/from \{\s*transform: perspective\(var\(--tilt-perspective\)\) rotateY\(calc\(var\(--tilt-angle\) \* var\(--tilt-sign, 1\)\)\) rotateX\(var\(--tilt-angle-x\)\)\s*translate3d\(0, var\(--tilt-rise\), 0\) scale\(var\(--tilt-scale\)\);\s*\}/);
    expect(keyframes).toMatch(/to \{\s*transform: none;\s*\}/);
  });

  it("declares only these properties: never opacity, text, size, margin or shadow, no layer promotion, no snapping, pinning or smooth scrolling", () => {
    const declared = new Set([...code.matchAll(/^\s*(-{0,2}[a-z][a-z0-9-]*)\s*:/gm)].map((m) => m[1]));
    expect(declared).toEqual(new Set(["transform", "transform-origin", "animation", "animation-timeline", "animation-range", "min-height", "align-content", "gap", "--tilt-sign"]));
    expect(code).not.toMatch(/will-change|scroll-snap|scroll-behavior|position\s*:\s*(sticky|fixed)|animation-timeline: scroll\(/);
  });

  it("mirrors in right to left by the element's OWN direction (:dir), so the English story blocks of an Urdu page do not mirror", () => {
    const rtl = body(code, "[data-tilt]:dir(rtl)");
    expect(rtl).toMatch(/--tilt-sign: -1;/);
    expect(rtl).toMatch(/transform-origin: 100% 50%;/);
    expect(rule).toMatch(/--tilt-sign: 1;/);
    expect(rule).toMatch(/transform-origin: 0% 50%;/);
    expect(code).not.toMatch(/\[dir=["']?rtl/);
  });

  it("hinges on the edge nearest the text and recedes, so no part of a box moves outward (the page cannot gain a horizontal scroll)", () => {
    // a positive rotateY pushes everything right of the origin away from the viewer; the origin is the left edge (the right edge in rtl)
    expect(rule).toMatch(/transform-origin: 0% 50%/);
    expect(Number.parseFloat(/--tilt-scale: ([\d.]+);/.exec(tokens)?.[1] ?? "")).toBeLessThan(1);
    expect(Number.parseFloat(/--tilt-angle: ([\d.]+)deg;/.exec(tokens)?.[1] ?? "")).toBeGreaterThan(0);
  });
});

describe("landing-tilt.css: tokens", () => {
  it("every --tilt-* the block reads is defined once in tokens.css, as a small settle (a few degrees, a few percent)", () => {
    const used = [...new Set([...code.matchAll(/var\((--tilt-[a-z-]+)/g)].map((m) => m[1] ?? ""))].filter((name) => name !== "--tilt-sign");
    expect(used.sort()).toEqual(["--tilt-angle", "--tilt-angle-x", "--tilt-perspective", "--tilt-rise", "--tilt-scale", "--tilt-section-height"]);
    for (const name of used) expect(tokens.match(new RegExp(`${name}:`, "g")), name).toHaveLength(1);
    const deg = Number.parseFloat(/--tilt-angle: ([\d.]+)deg;/.exec(tokens)?.[1] ?? "");
    expect(deg).toBeGreaterThanOrEqual(6);
    expect(deg).toBeLessThanOrEqual(12);
    const scale = Number.parseFloat(/--tilt-scale: ([\d.]+);/.exec(tokens)?.[1] ?? "");
    expect(scale).toBeGreaterThanOrEqual(0.94);
    expect(scale).toBeLessThan(1);
  });

  it("is imported once by globals.css, so deleting the import (and the file) leaves today's page", () => {
    const globals = readFileSync(path.join(root, "src/styles/globals.css"), "utf8");
    expect(globals.match(/@import "\.\/landing-tilt\.css";/g)).toHaveLength(1);
  });
});
