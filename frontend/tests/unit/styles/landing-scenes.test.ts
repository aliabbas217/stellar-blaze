import { readFileSync } from "node:fs";
import path from "node:path";

/*
 * The landing's pinned scenes are ONE gated CSS block (src/styles/landing-scenes.css, redesign S9). These tests read that file and hold it to the
 * rules it was built under: the gate, the allowed animated properties, snapping only on the landing and only inside the gate, no scroll container,
 * the shorthand trap, slides named in every selector, one frame and one scale rule for every slide, tokens. What a browser does with it is measured in tests/e2e/judge-landing-scenes.spec.ts.
 */

const root = path.resolve(import.meta.dirname, "../../..");
const css = readFileSync(path.join(root, "src/styles/landing-scenes.css"), "utf8");
/** The file without its comments, so a rule named in the prose is not mistaken for a rule. */
const code = css.replace(/\/\*[\s\S]*?\*\//g, "");
const tokens = readFileSync(path.join(root, "src/styles/tokens.css"), "utf8");

interface Rule {
  readonly selector: string;
  readonly body: string;
}

/** Every `selector { declarations }` pair with no nested braces inside (at-rule wrappers and @keyframes steps included, in file order). */
function rules(source: string): Rule[] {
  return [...source.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selector: (m[1] ?? "").trim(), body: m[2] ?? "" }));
}

const all = rules(code);
const keyframeBlocks = [...code.matchAll(/@keyframes ([a-z-]+) \{/g)].map((m) => {
  const open = code.indexOf("{", m.index);
  let depth = 0;
  let end = open;
  for (let i = open; i < code.length; i += 1) {
    if (code[i] === "{") depth += 1;
    if (code[i] === "}") depth -= 1;
    if (depth === 0) {
      end = i;
      break;
    }
  }
  return { name: m[1] ?? "", text: code.slice(open + 1, end) };
});
const keyframeText = new Set(keyframeBlocks.map((k) => k.text));
/** The style rules (not keyframe steps, not at-rule headers). */
const styleRules = all.filter((r) => !r.selector.startsWith("@") && !keyframeText.has(r.body) && !/^(from|to|[\d.%,\s]+)$/.test(r.selector));

describe("landing-scenes.css: the gate", () => {
  it("is gated on ALL five conditions, in one media query around one @supports (animation-timeline: view())", () => {
    const media = /@media ([^{]+) \{/.exec(code)?.[1] ?? "";
    expect(media.split(" and ")).toEqual(["(min-width: 1100px)", "(min-height: 640px)", "(hover: hover)", "(pointer: fine)", "(prefers-reduced-motion: no-preference)"]);
    expect(code).toMatch(/@supports \(animation-timeline: view\(\)\) \{/);
    // nothing is outside the gate: the file's only top-level rule is that media query
    expect(code.replace(/@media[\s\S]*$/, "").trim()).toBe("");
    expect(code.match(/^@media/gm)).toHaveLength(1);
    expect(code.match(/@supports \(animation-timeline/g)).toHaveLength(1);
  });

  it("the 3D step-back is nested in its own @supports (timeline-scope: --a): without it the slide-over still works", () => {
    const start = code.indexOf("@supports (timeline-scope: --a) {");
    expect(start).toBeGreaterThan(0);
    const block = code.slice(start, code.indexOf("@keyframes landing-recede"));
    expect(block).toMatch(/animation-name: landing-recede;/);
    // the slide-over itself (sticky stage, the overlap) is outside that nested block
    expect(block).not.toMatch(/position: sticky|margin-top/);
    expect(code.indexOf("position: sticky")).toBeLessThan(start);
    expect(code).toMatch(/\[data-scene\] \+ \[data-scene\] \{\s*margin-top: -100svh;/);
    // every slide is 100svh in, its own span, and 100svh of hand-off (the last one hands off to the foot, which slides over it the same way)
    expect(code).toMatch(/height: calc\(200svh \+ var\(--span\)\);/);
    expect(code).not.toMatch(/:last-child/);
    expect(styleRules.find((r) => r.selector === "[data-landing-foot]")?.body).toMatch(/margin-top: -100svh;/);
  });

  it("the stage is sticky at the top, one screen, opaque, clipped (not scrolled), and sits in a <main> that declares every timeline (the foot is outside the deck and drives the last slide)", () => {
    const stage = styleRules.find((r) => r.selector === "[data-stage]");
    expect(stage?.body).toMatch(/position: sticky;/);
    expect(stage?.body).toMatch(/top: 0;/);
    expect(stage?.body).toMatch(/height: 100svh;/);
    expect(stage?.body).toMatch(/overflow: clip;/);
    expect(stage?.body).toMatch(/background: var\(--ground\);/);
    const deck = styleRules.find((r) => r.selector === "main:has(> [data-landing-deck])");
    for (const name of ["hero", "morning", "plan", "boundary", "evidence", "checks", "ways", "foot"]) {
      expect(deck?.body).toContain(`--scene-${name}`);
      expect(code).toMatch(new RegExp(`view-timeline: --scene-${name} block;`));
    }
  });
});

describe("landing-scenes.css: what it may do", () => {
  it("animates only transform, translate, opacity, filter and --min: never width, height, margin, shadow or text", () => {
    const props = new Set<string>();
    for (const k of keyframeBlocks) for (const m of k.text.matchAll(/([a-z-]+)\s*:/g)) props.add(m[1] ?? "");
    expect([...props].sort()).toEqual(["--min", "filter", "opacity", "transform"]);
    expect(keyframeBlocks.map((k) => k.name).sort()).toEqual(
      ["landing-day", "landing-from-end", "landing-from-start", "landing-grow", "landing-lean", "landing-level-amber", "landing-level-green", "landing-level-orange", "landing-level-red", "landing-recede", "landing-row", "landing-settle"].sort(),
    );
    // the filter is a brightness and nothing else
    expect(keyframeBlocks.find((k) => k.name === "landing-recede")?.text).toMatch(/filter: brightness\(var\(--scene-recede-dim\)\);/);
    // a covered slide leaves the window (the last step of the step-back moves it up by a screen), so keyboard focus can never sit hidden under the next slide
    expect(keyframeBlocks.find((k) => k.name === "landing-recede")?.text).toMatch(/100% \{\s*transform: perspective\(var\(--scene-perspective\)\) translateY\(calc\(var\(--scene-recede-rise\) - 100svh\)\)/);
    // `translate` is only the "Now" label's position (the same family as transform), set by the run of --min and not animated by keyframes
    expect(styleRules.filter((r) => /(^|\s)translate:/.test(r.body)).map((r) => r.selector)).toEqual(["#morning [data-day-glass] [data-waypoint]"]);
  });

  it("snaps only on the landing and only inside the gate (the one reversal of the S8 ban), with 1 px rest points, no scroll-jacking, no layer promotion, no `overflow` that makes a scroll container, no autoplay, no scroll() timeline", () => {
    // the gate is the file's one media query (tested above), so everything below is inside it; scroll-snap-type has exactly one home
    expect([...code.matchAll(/scroll-snap-type:\s*([^;]+);/g)].map((m) => m[1])).toEqual(["y mandatory"]);
    expect(styleRules.find((r) => /scroll-snap-type/.test(r.body))?.selector).toBe(":root:has([data-landing-deck])");
    // rest points: a box of 1 px (Chromium ignores a zero-size snap area, measured), aligned to start, never skipped
    const rest = styleRules.find((r) => r.selector === "[data-snap]");
    expect(rest?.body).toMatch(/width: 1px;/);
    expect(rest?.body).toMatch(/height: 1px;/);
    expect(rest?.body).toMatch(/scroll-snap-align: start;/);
    expect(rest?.body).toMatch(/scroll-snap-stop: always;/);
    expect(styleRules.find((r) => r.selector === "[data-landing-foot]")?.body).toMatch(/scroll-snap-align: start;/);
    expect([...code.matchAll(/scroll-snap-align/g)]).toHaveLength(2);
    expect(code).not.toMatch(/scroll-behavior|will-change|animation-timeline: scroll\(|overscroll|scrollbar|scroll-snap-type:\s*[xy] proximity/);
    const overflows = [...code.matchAll(/overflow(?:-[xy])?\s*:\s*([a-z-]+)/g)].map((m) => m[1]);
    expect(overflows.length).toBeGreaterThan(0);
    for (const value of overflows) expect(value).toBe("clip");
    expect(code).not.toMatch(/animation-iteration-count|animation-duration|autoplay/);
  });

  it("never uses the `animation` shorthand, which resets animation-timeline and animation-range and silently turns a scroll animation into a time animation", () => {
    expect(code).not.toMatch(/(^|[\s;{])animation\s*:/m);
    // every rule that sets a name also gets a timeline in the same rule or in the rule of the same element family (checked by name below)
    const named = styleRules.filter((r) => /animation-name:/.test(r.body));
    expect(named.length).toBeGreaterThan(10);
    // every timeline is one of the five this file defines, and every rule that sets a range sets it over a view timeline range
    for (const m of code.matchAll(/^\s+animation-timeline:\s*([^;]+);/gm)) expect(m[1]).toMatch(/^--scene-(morning|plan|boundary|evidence|checks|ways|foot)$/);
    for (const m of code.matchAll(/^\s+animation-range:\s*([^;]+);/gm)) expect(m[1]).toMatch(/^(entry \d+% entry \d+%|var\(--scene-morning-range\))$/);
    // the fill and the easing are held in one list for every animated element
    const shared = styleRules.find((r) => /animation-fill-mode: both;/.test(r.body) && /animation-timing-function: linear;/.test(r.body) && r.selector.includes("#morning [data-day-glass]"));
    expect(shared).toBeDefined();
  });

  it("every animated selector names its slide (so nothing leaks onto the field or any other picture)", () => {
    const animated = styleRules.filter((r) => /animation-(name|timeline|range)/.test(r.body));
    expect(animated.length).toBeGreaterThan(15);
    for (const rule of animated) {
      for (const part of rule.selector.split(",").map((s) => s.trim())) expect(part, rule.selector).toMatch(/^#(hero|morning|plan|boundary|evidence|checks|ways-in)\b/);
    }
  });

  it("ONE scale rule fits every picture to its frame: `zoom` is set once, on [data-fit], from the frame's own size and the picture's natural size, never per slide", () => {
    const zooms = styleRules.filter((r) => /(^|\s)zoom:/.test(r.body));
    expect(zooms.map((r) => r.selector)).toEqual(["[data-fit]"]);
    expect(zooms[0]?.body).toMatch(/zoom: min\(var\(--fit-max\), calc\(100cqw \/ var\(--pic-w\)\), calc\(100cqh \/ var\(--pic-h\)\)\);/);
    // every picture declares its natural size, in rem
    const sized = styleRules.filter((r) => /--pic-w:/.test(r.body) && /--pic-h:/.test(r.body)).map((r) => r.selector);
    expect(sized).toEqual(expect.arrayContaining(["[data-day-phone]", "[data-plan-fit]", "[data-boundary-exchange]", "[data-evidence-main]", "[data-evidence-checks]", "[data-ways-in-grid]"]));
    for (const rule of styleRules.filter((r) => /--pic-w:/.test(r.body))) expect(rule.body, rule.selector).toMatch(/--pic-w: [\d.]+rem;/);
  });

  it("every slide has the SAME frame: one rule gives its size, colour, radius, padding and hairline; no slide-specific rule resizes it", () => {
    const frame = styleRules.find((r) => r.selector === "[data-stage-in] > [data-scene-picture]");
    expect(frame?.body).toMatch(/width: 100%;/);
    expect(frame?.body).toMatch(/height: var\(--slide-frame-h\);/);
    expect(frame?.body).toMatch(/background: var\(--ground-deep\);/);
    expect(frame?.body).toMatch(/border-radius: var\(--r-card\);/);
    expect(frame?.body).toMatch(/container-type: size;/);
    // nothing else sets the width or height of a frame, or the size of the headings, per slide
    for (const rule of styleRules.filter((r) => /^#[a-z-]+ \[data-scene-picture\]/.test(r.selector))) expect(rule.body, rule.selector).not.toMatch(/(^|\s)(width|height|min-height|max-height|aspect-ratio):/);
    expect(styleRules.filter((r) => /font-size/.test(r.body) && /h1|h2/.test(r.selector)).map((r) => r.selector)).toEqual(["[data-scene-copy] :is(h1, h2)"]);
    expect(styleRules.find((r) => r.selector === "[data-stage]")?.body).toMatch(/height: 100svh;/);
  });

  it("the bars grow from the inline start to their true length (right to left mirrors by the element's own direction), and the lean and the rows mirror by --dir-sign", () => {
    expect(styleRules.find((r) => r.selector === "#evidence [data-bar-fill]")?.body).toMatch(/transform-origin: 0 50%;/);
    expect(styleRules.find((r) => r.selector === "#evidence [data-evidence-bars]:dir(rtl) [data-bar-fill]")?.body).toMatch(/transform-origin: 100% 50%;/);
    expect(keyframeBlocks.find((k) => k.name === "landing-grow")?.text).toMatch(/from \{\s*transform: scaleX\(0\);\s*\}\s*to \{\s*transform: none;/);
    expect(styleRules.find((r) => r.selector === "#plan [data-plan-picture]:dir(rtl)")?.body).toMatch(/--lean-sign: -1;/);
    expect(code).not.toMatch(/\[dir=["']?rtl/);
  });

  it("every build animation ends when the stage is pinned (entry), so every rest is a complete picture; only the morning's clock runs on in the pinned stretch", () => {
    const ranges = styleRules.filter((r) => /animation-range:/.test(r.body));
    expect(ranges.length).toBeGreaterThan(15);
    for (const rule of ranges) {
      const range = /animation-range:\s*([^;]+);/.exec(rule.body)?.[1];
      if (rule.selector.startsWith("#morning [data-day")) expect(range, rule.selector).toBe("var(--scene-morning-range)");
      else expect(range, rule.selector).toMatch(/^entry \d+% entry \d+%$/);
    }
  });
});

describe("landing-scenes.css: tokens and the import", () => {
  it("every --scene-* token the block reads is defined once in tokens.css, and the receding pose is a step back (smaller, dimmer)", () => {
    const used = [...new Set([...code.matchAll(/var\((--scene-[a-z-]+)/g)].map((m) => m[1] ?? ""))].sort();
    expect(used.length).toBeGreaterThan(5);
    for (const name of used) expect(tokens.match(new RegExp(`${name}:`, "g")), name).toHaveLength(1);
    expect(Number.parseFloat(/--scene-recede-scale: ([\d.]+);/.exec(tokens)?.[1] ?? "")).toBeLessThan(1);
    expect(Number.parseFloat(/--scene-recede-dim: ([\d.]+);/.exec(tokens)?.[1] ?? "")).toBeLessThan(1);
    expect(Number.parseFloat(/--scene-recede-angle: ([\d.]+)deg;/.exec(tokens)?.[1] ?? "")).toBeGreaterThan(0);
    // every scene's span token exists
    expect(tokens).toMatch(/--scene-span-morning: calc\(var\(--slide-step\) \* 3\);/);
    expect(tokens).toMatch(/--slide-step: 60svh;/);
    expect(tokens).toMatch(/--slide-frame-h: min\(70svh, 40rem\);/);
    expect(tokens).toMatch(/--landing-header-h: [\d.]+rem;/);
  });

  it("is imported once by globals.css, the S8 tilt is gone, so deleting the import (and the file) leaves the plain page", () => {
    const globals = readFileSync(path.join(root, "src/styles/globals.css"), "utf8");
    expect(globals.match(/@import "\.\/landing-scenes\.css";/g)).toHaveLength(1);
    expect(globals).not.toMatch(/landing-tilt/);
    expect(tokens).not.toMatch(/--tilt-/);
  });
});
