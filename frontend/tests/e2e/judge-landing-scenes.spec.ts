import { expect, test, type Page } from "@playwright/test";

/*
 * The landing as a deck of same-size slides that pin, slide over each other and come to rest on a whole slide (redesign S9, brief v2). The
 * effect is desktop-only and lives in one gated block (src/styles/landing-scenes.css); the static rules are in
 * tests/unit/styles/landing-scenes.test.ts, this file measures what a browser makes of them: the consistency of the slides, the rest states
 * (scroll-snap) under the keyboard and the wheel, the four rests of the morning, the real numbers of the bars, a screen that is never dead, the
 * anchors, the keyboard focus never hidden under a later slide, right to left, and the plain page everywhere the gate is closed.
 *
 * The browser is Chromium, headless: what a real GPU, a real wheel or trackpad, Safari and Firefox do with it is not measured here.
 */

const SIZES = [
  { width: 1440, height: 900 },
  { width: 1280, height: 720 },
  { width: 1100, height: 640 },
] as const;

const SLIDES = ["hero", "morning", "plan", "boundary", "evidence", "checks", "ways-in"] as const;

async function open(page: Page, size: { width: number; height: number }, url = "/en"): Promise<void> {
  await page.setViewportSize(size);
  await page.goto(url);
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(400);
}

/** Scroll to an exact offset, with snapping off while we do it (a measurement of a pose between two rests must not be pulled to a rest). */
async function at(page: Page, y: number): Promise<void> {
  await page.evaluate((top) => {
    document.documentElement.style.scrollSnapType = "none";
    window.scrollTo({ top, behavior: "instant" });
  }, y);
  await page.waitForTimeout(120);
}

/** Back to the page's own snapping. */
async function snapOn(page: Page): Promise<void> {
  await page.evaluate(() => {
    document.documentElement.style.scrollSnapType = "";
  });
}

/** The scroll offsets of every rest, in order: the pinned start of each slide, the morning's four, and the foot. */
async function rests(page: Page): Promise<number[]> {
  return page.evaluate(() => {
    const top = (el: Element): number => Math.round(el.getBoundingClientRect().top + window.scrollY);
    return [...document.querySelectorAll("[data-snap]")].map(top).concat([top(document.querySelector("[data-landing-foot]") as Element)]);
  });
}

/** The offset of a slide's wrapper top (where its stage is pinned). */
async function sceneTop(page: Page, id: string): Promise<number> {
  return page.evaluate((sceneId) => Math.round((document.getElementById(sceneId) as HTMLElement).getBoundingClientRect().top + window.scrollY), id);
}

async function settle(page: Page): Promise<number> {
  let last = -1;
  let stable = 0;
  for (let i = 0; i < 80; i += 1) {
    await page.waitForTimeout(60);
    const y = await page.evaluate(() => window.scrollY);
    stable = y === last ? stable + 1 : 0;
    if (stable >= 3) return y;
    last = y;
  }
  return last;
}

/** `none`, or the identity matrix a finished (held) animation reports for "no transform". */
const FLAT = /^(none|matrix\(1, 0, 0, 1, 0, 0\))$/;

const nearest = (list: number[], y: number): number => list.reduce((a, r) => (Math.abs(r - y) < Math.abs(a - y) ? r : a));

test.describe("the pinned deck (desktop)", () => {
  test.beforeEach(({ isMobile }) => {
    test.skip(isMobile, "the effect is desktop-only: the phone's plain page is checked in the last describe");
  });

  for (const size of SIZES) {
    test.describe(`${String(size.width)}x${String(size.height)}`, () => {
      test("consistency: every slide has a stage of one screen and a frame of the same size, the same heading size, and its picture fits the frame (English and Urdu)", async ({ page }) => {
        for (const url of ["/en", "/ur"]) {
          await open(page, size, url);
          const measured = await page.evaluate(() =>
            [...document.querySelectorAll<HTMLElement>("[data-scene]")].map((scene) => {
              const frame = scene.querySelector("[data-scene-picture]") as HTMLElement;
              const box = frame.getBoundingClientRect();
              const pad = Number.parseFloat(getComputedStyle(frame).paddingLeft);
              const fit = scene.querySelector<HTMLElement>("[data-fit]");
              const fitBox = fit?.getBoundingClientRect();
              return {
                id: scene.id,
                stage: (scene.querySelector("[data-stage]") as HTMLElement).getBoundingClientRect().height,
                frame: [box.width, box.height],
                heading: getComputedStyle(scene.querySelector("h1, h2") as Element).fontSize,
                // how far the fitted picture sticks out of the frame's content box (negative: it fits)
                overflow: fitBox === undefined ? [0, 0] : [fitBox.width - (box.width - 2 * pad), fitBox.height - (box.height - 2 * pad)],
                look: [getComputedStyle(frame).backgroundColor, getComputedStyle(frame).borderRadius],
              };
            }),
          );
          expect(measured.map((m) => m.id)).toEqual([...SLIDES]);
          const first = measured[0];
          if (first === undefined) throw new Error("no slides");
          for (const m of measured) {
            expect(Math.abs(m.stage - size.height), `${url} ${m.id}: the stage is one screen`).toBeLessThanOrEqual(1);
            expect(Math.abs((m.frame[0] ?? 0) - (first.frame[0] ?? 0)), `${url} ${m.id}: frame width`).toBeLessThanOrEqual(1);
            expect(Math.abs((m.frame[1] ?? 0) - (first.frame[1] ?? 0)), `${url} ${m.id}: frame height`).toBeLessThanOrEqual(1);
            expect(m.heading, `${url} ${m.id}: heading size`).toBe(first.heading);
            expect(m.look, `${url} ${m.id}: frame look`).toEqual(first.look);
            expect(Math.max(...m.overflow), `${url} ${m.id}: the picture fits its frame`).toBeLessThanOrEqual(1);
          }
          // the frame is 70svh or 40rem, whichever is less, and the same on every slide
          expect(first.frame[1]).toBeCloseTo(Math.min(size.height * 0.7, 640), 0);
        }
      });

      test("rest states: at every rest one stage covers the viewport and the next one starts at or below its bottom; every rest is a complete picture", async ({ page }) => {
        await open(page, size);
        const list = await rests(page);
        expect(list).toHaveLength(SLIDES.length + 3 + 1);
        for (const y of list) {
          await at(page, y);
          const state = await page.evaluate(() => {
            const vh = window.innerHeight;
            const stages = [...document.querySelectorAll<HTMLElement>("[data-stage]")].map((el) => ({ id: (el.closest("[data-scene]") as HTMLElement).id, rect: el.getBoundingClientRect() }));
            const foot = (document.querySelector("[data-landing-foot]") as HTMLElement).getBoundingClientRect();
            const covering = stages.filter((s) => s.rect.top <= 1 && s.rect.bottom >= vh - 1);
            const lastCovering = covering.at(-1);
            // what starts below the covering stage: the next stages and the foot
            const below = [...stages.filter((s) => s.rect.top > 1).map((s) => s.rect.top), ...(foot.top > 1 ? [foot.top] : [])];
            const pieces = [...document.querySelectorAll<HTMLElement>("[data-bar-fill], #plan [data-plan-picture] li, #plan [data-stop-slab], #boundary [data-boundary-exchange] p, #checks li, #ways-in [data-role-door] li, #ways-in [data-video-embed]")].filter(
              (el) => lastCovering !== undefined && el.closest("[data-scene]")?.id === lastCovering.id,
            );
            return { covering: covering.map((s) => s.id), below: Math.min(...below), pieces: pieces.map((el) => `${el.tagName}:${getComputedStyle(el).transform}:${getComputedStyle(el).opacity}`) };
          });
          expect(state.covering.length, `rest ${String(y)}`).toBeGreaterThanOrEqual(1);
          expect(state.below, `rest ${String(y)}: nothing of the next slide shows`).toBeGreaterThanOrEqual(size.height - 1);
          for (const p of state.pieces) expect(p, `rest ${String(y)}`).toMatch(/^[A-Z]+:(none|matrix\(1, 0, 0, 1, 0, 0\)):1$/);
        }
      });

      test("no dead screen: at 40 evenly spaced offsets through the deck the viewport always shows real content (and the same measure fails on a variant whose stages do not pin)", async ({ page }) => {
        await open(page, size);
        const list = await rests(page);
        const end = list[list.length - 1] ?? 0;
        const measure = async (): Promise<number> => {
          let worst = 1;
          for (let i = 0; i < 40; i += 1) {
            await at(page, Math.round((end * i) / 39));
            const share = await page.evaluate(() => {
              // the share of the window, in a 24 x 14 grid, where what is on top is a slide's words, a frame or the foot's content (not a bare stage)
              let hits = 0;
              const cols = 24;
              const rows = 14;
              for (let r = 0; r < rows; r += 1) {
                for (let c = 0; c < cols; c += 1) {
                  const el = document.elementFromPoint(((c + 0.5) / cols) * window.innerWidth, ((r + 0.5) / rows) * window.innerHeight);
                  if (el?.closest("[data-scene-copy], [data-scene-picture], [data-landing-foot] > div") != null) hits += 1;
                }
              }
              return hits / (cols * rows);
            });
            worst = Math.min(worst, share);
          }
          return worst;
        };
        expect(await measure(), "the emptiest of 40 positions").toBeGreaterThanOrEqual(0.12);
        await page.addStyleTag({ content: "[data-stage] { position: static !important; }" });
        expect(await measure(), "a variant whose stages do not pin").toBeLessThan(0.12);
      });

      test("the page never rests between two rests: the keys and the wheel go from rest to rest, End reaches the foot and Home the top", async ({ page }) => {
        test.setTimeout(240_000);
        await open(page, size);
        const list = await rests(page);
        const max = await page.evaluate(() => document.documentElement.scrollHeight - window.innerHeight);
        // the foot is the last rest; where it is taller than the window (a short window) the rest of it is reached by free scrolling inside its snap area, down to the very bottom
        const footRest = list.at(-1) ?? 0;
        expect(max - footRest, "the foot starts at or above the last full screen").toBeGreaterThanOrEqual(0);
        expect(max - footRest, "the foot is at most a little taller than a window").toBeLessThan(size.height * 0.2);
        await page.mouse.move(size.width / 2, size.height / 2);
        const log: string[] = [];
        const expectRest = async (label: string, want?: number): Promise<number> => {
          const y = await settle(page);
          const rest = nearest(list, y);
          log.push(`${label}=${String(y)}`);
          // inside the foot (a snap area taller than the window) every offset down to the very bottom is a valid rest
          const inFoot = y >= footRest - 1 && y <= max + 1;
          expect(inFoot || Math.abs(rest - y) <= 1, `${label}: scrollY ${String(y)} is a rest (${String(rest)})`).toBe(true);
          if (inFoot && want === undefined) return footRest;
          if (want !== undefined) expect(rest, `${label}: the expected rest`).toBe(want);
          return rest;
        };
        await expectRest("start", 0);
        for (const [down, up] of [
          ["ArrowDown", "ArrowUp"],
          ["PageDown", "PageUp"],
          ["Space", "Shift+Space"],
        ] as const) {
          await page.keyboard.press("Home");
          await expectRest("Home", 0);
          for (let i = 1; i < list.length; i += 1) {
            await page.keyboard.press(down);
            await expectRest(`${down} #${String(i)}`, list[i]);
          }
          await page.keyboard.press(down);
          await expectRest(`${down} at the end`, list.at(-1));
          // from inside a foot taller than the window the first step up lands on the foot's top or, for a page step, the rest before it
          let from = list.length - 2;
          if ((await page.evaluate(() => window.scrollY)) > footRest + 1) {
            await page.keyboard.press(up);
            const y = await settle(page);
            expect(list.slice(-2), `${up} out of the foot: ${String(y)}`).toContain(nearest(list, y));
            from = nearest(list, y) === footRest ? list.length - 2 : list.length - 3;
          }
          for (let i = from; i >= 0; i -= 1) {
            await page.keyboard.press(up);
            await expectRest(`${up} #${String(i)}`, list[i]);
          }
        }
        await page.keyboard.press("End");
        await settle(page);
        expect(await page.evaluate(() => window.scrollY), "End reaches the very bottom").toBe(max);
        await page.keyboard.press("Home");
        expect(await expectRest("Home"), "Home reaches the very top").toBe(0);
        // the wheel: a flick of 60 % of a screen per step moves one rest at a time, down and up (a smaller synthetic delta, such as one 100 px tick, is
        // pulled back to the rest it started from: reported in the slice's notes)
        const flick = Math.round(size.height * 0.6);
        for (let i = 1; i < list.length; i += 1) {
          await page.mouse.wheel(0, flick);
          await expectRest(`wheel +${String(flick)} #${String(i)}`, i === list.length - 1 ? footRest : list[i]);
        }
        await page.mouse.wheel(0, -flick);
        await expectRest(`wheel -${String(flick)}`, list[list.length - 2]);
        await snapOn(page);
        console.log(`rest states ${String(size.width)}x${String(size.height)}: ${log.slice(0, 10).join(" ")} ...`);
      });

      test("the morning slide has four rests, 06:00 Green, 08:40 Amber, 11:20 Orange and 14:00 Red: that layer at opacity 1, the other three at 0, and the clock says the time", async ({ page }) => {
        await open(page, size);
        const top = await sceneTop(page, "morning");
        const step = size.height * 0.6;
        const want = [
          ["green", "06:00"],
          ["amber", "08:40"],
          ["orange", "11:20"],
          ["red", "14:00"],
        ] as const;
        // the clock's text is a counter of --min (hours and minutes); the computed style does not resolve a counter, so the test reads --min and does the arithmetic the stylesheet does
        const clock = (): Promise<string> =>
          page.evaluate(() => {
            const min = Number(getComputedStyle(document.querySelector("#morning [data-day-glass]") as Element).getPropertyValue("--min"));
            const hh = Math.floor(min / 60);
            return `${String(hh).padStart(2, "0")}:${String(min - 60 * hh).padStart(2, "0")}`;
          });
        for (const [k, [level, time]] of want.entries()) {
          await at(page, Math.round(top + k * step));
          const opacities = await page.evaluate((): Record<string, number> => Object.fromEntries([...document.querySelectorAll<HTMLElement>("#morning [data-day-level]")].map((el): [string, number] => [el.dataset["dayLevel"] ?? "", Number(getComputedStyle(el).opacity)])));
          for (const [name, opacity] of Object.entries(opacities)) expect(opacity, `${time}: ${name}`).toBeCloseTo(name === level ? 1 : 0, 2);
          expect(await clock()).toBe(time);
        }
        // the rest points are where the scrub says: the first at the stage's pin, then one step apart
        const points = (await rests(page)).slice(1, 5);
        expect(points).toEqual([0, 1, 2, 3].map((k) => Math.round(top + k * step)));
        // between two rests a layer fades OUT before the next fades IN: never two visible at once, at 60 offsets through the run
        for (let i = 0; i <= 60; i += 1) {
          await at(page, Math.round(top + (3 * step * i) / 60));
          const visible = await page.evaluate(() => [...document.querySelectorAll<HTMLElement>("#morning [data-day-level]")].filter((el) => Number(getComputedStyle(el).opacity) > 0.03).length);
          expect(visible, `offset ${String(i)}/60`).toBeLessThanOrEqual(1);
        }
        // the clock runs later at the end than at the start
        await at(page, top + 1);
        const early = await clock();
        await at(page, Math.round(top + 3 * step - 1));
        const late = await clock();
        expect(late > early, `${early} then ${late}`).toBe(true);
      });

      test("the bars are the real numbers at rest: their lengths equal the shares the markup states, their fills have no transform (fully grown), and they grow on the way in", async ({ page }) => {
        await open(page, size);
        const top = await sceneTop(page, "evidence");
        await at(page, top);
        const rest = await page.evaluate(() =>
          [...document.querySelectorAll<HTMLElement>("#evidence [data-bar-fill]")].map((fill) => ({
            transform: getComputedStyle(fill).transform,
            inline: fill.style.width,
            rendered: fill.getBoundingClientRect().width / (fill.parentElement as HTMLElement).getBoundingClientRect().width,
          })),
        );
        expect(rest).toHaveLength(4);
        for (const bar of rest) {
          expect(bar.transform).toMatch(FLAT);
          expect(bar.rendered).toBeCloseTo(Number.parseFloat(bar.inline) / 100, 2);
        }
        expect(Math.max(...rest.map((b) => b.rendered))).toBeCloseTo(1, 2);
        await at(page, Math.round(top - size.height * 0.5));
        const early = await page.evaluate(() => [...document.querySelectorAll<HTMLElement>("#evidence [data-bar-fill]")].map((fill) => fill.getBoundingClientRect().width / (fill.parentElement as HTMLElement).getBoundingClientRect().width));
        expect(
          early.some((w, i) => w < (rest[i]?.rendered ?? 0) * 0.9),
          "a bar is shorter before the stage is pinned",
        ).toBe(true);
      });

      test("the previous slide steps back in 3D (a transform, dimmed) while the next one is half over it, and has none at its own rest", async ({ page }) => {
        await open(page, size);
        for (const [from, to] of [
          ["hero", "morning"],
          ["plan", "boundary"],
          ["evidence", "checks"],
        ] as const) {
          await at(page, Math.round((await sceneTop(page, to)) - size.height * 0.5));
          const half = await page.evaluate((id) => {
            const el = document.querySelector(`#${id} [data-stage-in]`) as Element;
            return { transform: getComputedStyle(el).transform, filter: getComputedStyle(el).filter };
          }, from);
          expect(half.transform, `${from} under ${to}`).not.toBe("none");
          expect(half.filter).toMatch(/brightness/);
          await at(page, await sceneTop(page, from));
          expect(await page.evaluate((id) => getComputedStyle(document.querySelector(`#${id} [data-stage-in]`) as Element).transform, from), `${from} at its own rest`).toMatch(FLAT);
        }
      });

      test("anchors: See how it works and Skip to the demo land on a rest, the stage pinned and the heading readable", async ({ page }) => {
        await open(page, size);
        for (const [name, id] of [
          ["See how it works", "morning"],
          ["Skip to the demo", "ways-in"],
        ] as const) {
          await page.getByRole("link", { name }).first().click();
          const y = await settle(page);
          expect(y, name).toBe(await sceneTop(page, id));
          expect(nearest(await rests(page), y)).toBe(y);
          const heading = await page.locator(`#${id} [data-scene-copy] h2`).boundingBox();
          expect(heading?.y ?? -1, `${id}: heading below the fixed header`).toBeGreaterThanOrEqual(53);
          expect((heading?.y ?? 0) + (heading?.height ?? 0), `${id}: heading inside the window`).toBeLessThanOrEqual(size.height);
          expect(await page.locator(`#${id} [data-stage]`).evaluate((el) => Math.round(el.getBoundingClientRect().top))).toBe(0);
          await page.keyboard.press("Home");
          await settle(page);
        }
      });

      test("nothing runs off the side at any offset, and the fixed header is as tall as its token says", async ({ page }) => {
        await open(page, size);
        const list = await rests(page);
        for (const y of [...list, ...list.map((r) => r + Math.round(size.height * 0.5))]) {
          await at(page, y);
          const widths = await page.evaluate(() => ({ scroll: document.scrollingElement?.scrollWidth ?? 0, client: document.scrollingElement?.clientWidth ?? 0 }));
          expect(widths.scroll, `offset ${String(y)}`).toBeLessThanOrEqual(widths.client);
        }
        const header = await page.locator("[data-landing-header]").boundingBox();
        const token = await page.evaluate(() => {
          const probe = document.createElement("div");
          probe.style.height = "var(--landing-header-h)";
          document.body.append(probe);
          const h = probe.getBoundingClientRect().height;
          probe.remove();
          return h;
        });
        expect(Math.abs((header?.height ?? 0) - token), "--landing-header-h is the header's measured height").toBeLessThanOrEqual(1);
        expect(header?.y).toBe(0);
      });

      test("the whole landing is at most ten viewport heights tall (the real number is logged)", async ({ page }) => {
        await open(page, size);
        const heights = await page.evaluate(() => document.documentElement.scrollHeight / window.innerHeight);
        console.log(`page length ${String(size.width)}x${String(size.height)}: ${heights.toFixed(2)} viewport heights`);
        expect(heights).toBeLessThanOrEqual(10);
      });
    });
  }

  test("keyboard: tabbing through the whole page, every focused element is inside the window and not covered by a later slide or the header (WCAG 2.4.11)", async ({ page }) => {
    test.setTimeout(180_000);
    await open(page, SIZES[1]);
    const seen: string[] = [];
    for (let i = 0; i < 70; i += 1) {
      await page.keyboard.press("Tab");
      await settle(page);
      const state = await page.evaluate(() => {
        const el = document.activeElement as HTMLElement | null;
        if (el === null || el === document.body) return null;
        const r = el.getBoundingClientRect();
        const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return {
          name: `${el.tagName.toLowerCase()}:${(el.textContent || "").trim().slice(0, 24)}`,
          inside: r.top >= 0 && r.bottom <= window.innerHeight && r.left >= 0 && r.right <= window.innerWidth,
          reachable: top !== null && (top === el || el.contains(top)),
          top: `${top?.tagName ?? "none"}.${(top?.getAttribute("class") ?? "").slice(0, 50)} in ${top?.closest("[data-scene], [data-landing-foot], header")?.id ?? "?"}`,
          at: `y=${String(Math.round(window.scrollY))} rect=${[r.left, r.top, r.width, r.height].map(Math.round).join(",")}`,
        };
      });
      if (state === null) continue;
      seen.push(state.name);
      expect(state.inside, `${state.name}: inside the window`).toBe(true);
      expect(state.reachable, `${state.name}: not covered (${state.at}; on top: ${state.top})`).toBe(true);
    }
    expect(seen.length).toBeGreaterThan(20);
    expect(seen.join(" ")).toContain("See how it works");
    expect(seen.join(" ")).toContain("For auditors");
  });

  test("keyboard backwards: Shift+Tab from the foot back to the top, every focused element is inside the window and not covered (a covered slide must not keep focus)", async ({ page }) => {
    test.setTimeout(180_000);
    await open(page, SIZES[1]);
    await page.keyboard.press("End");
    await settle(page);
    const seen: string[] = [];
    for (let i = 0; i < 60; i += 1) {
      await page.keyboard.press("Shift+Tab");
      await settle(page);
      const state = await page.evaluate(() => {
        const el = document.activeElement as HTMLElement | null;
        if (el === null || el === document.body) return null;
        const r = el.getBoundingClientRect();
        const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return {
          name: `${el.tagName.toLowerCase()}:${(el.textContent || "").trim().slice(0, 24)}`,
          inside: r.top >= 0 && r.bottom <= window.innerHeight && r.left >= 0 && r.right <= window.innerWidth,
          reachable: top !== null && (top === el || el.contains(top)),
          at: `y=${String(Math.round(window.scrollY))} rect=${[r.left, r.top, r.width, r.height].map(Math.round).join(",")} on top: ${top?.tagName ?? "none"} in ${top?.closest("[data-scene], [data-landing-foot], header")?.id ?? "?"}`,
        };
      });
      if (state === null) continue;
      seen.push(state.name);
      expect(state.inside, `${state.name}: inside the window (${state.at})`).toBe(true);
      expect(state.reachable, `${state.name}: not covered (${state.at})`).toBe(true);
    }
    expect(seen.length).toBeGreaterThan(20);
    expect(seen.join(" ")).toContain("Open the worker screen");
  });

  test("no request goes to a youtube host while the landing loads and the deck is scrolled through", async ({ page }) => {
    const hosts: string[] = [];
    page.on("request", (request) => {
      hosts.push(new URL(request.url()).host);
    });
    await open(page, SIZES[0]);
    for (const y of await rests(page)) await at(page, y);
    expect(hosts.filter((h) => /youtube|ytimg|googlevideo/.test(h))).toEqual([]);
  });

  test("right to left (Urdu): the hero's frame and the ways in mirror and the phone's marker mirrors; the English story slides stay left to right by design (D2); the mirroring rules themselves work", async ({ page }) => {
    await open(page, SIZES[0], "/ur");
    const x = async (selector: string): Promise<number> => (await page.locator(selector).boundingBox())?.x ?? NaN;
    expect(await x("#hero [data-scene-picture]"), "the hero's frame is left of its words in right to left").toBeLessThan(await x("#hero [data-scene-copy]"));
    expect(await x("#ways-in [data-scene-picture]"), "the ways in mirror too").toBeLessThan(await x("#ways-in [data-scene-copy]"));
    // the story slides are English blocks (lang=en dir=ltr): they keep their layout in Urdu, and so do their lean and their bars
    for (const id of ["plan", "boundary", "evidence", "checks"]) {
      await expect(page.locator(`#${id}`)).toHaveAttribute("dir", "ltr");
      expect(await x(`#${id} [data-scene-picture]`), `${id}: the frame is right of its words`).toBeGreaterThan(await x(`#${id} [data-scene-copy]`));
    }
    const lean = async (url: string, rtl = false): Promise<number> => {
      await open(page, SIZES[0], url);
      // (the stylesheet's :dir(rtl) is compiled by the build to the right-to-left languages' :lang() list, so a forced right to left sets both)
      if (rtl)
        await page.evaluate(() =>
          {
            for (const el of document.querySelectorAll("#plan, #evidence")) {
              el.setAttribute("dir", "rtl");
              el.setAttribute("lang", "ur");
            }
          },
        );
      await at(page, Math.round((await sceneTop(page, "plan")) - SIZES[0].height * 0.6));
      return page.evaluate(() => new DOMMatrixReadOnly(getComputedStyle(document.querySelector("#plan [data-plan-picture]") as Element).transform).m13);
    };
    const ltr = await lean("/en");
    expect(Math.abs(ltr), "the lean is a real rotation").toBeGreaterThan(0);
    expect(Math.sign(await lean("/ur")), "an English slide leans the same way in Urdu").toBe(Math.sign(ltr));
    expect(Math.sign(await lean("/en", true)), "forced right to left: the lean mirrors").toBe(-Math.sign(ltr));
    // the bars grow from the inline start: the left edge in left to right, the right edge when the slide is right to left
    const origin = async (): Promise<number> =>
      page.evaluate(() => {
        const fill = document.querySelector("#evidence [data-bar-fill]") as HTMLElement;
        return Number.parseFloat(getComputedStyle(fill).transformOrigin) / fill.offsetWidth;
      });
    await open(page, SIZES[0], "/en");
    expect(await origin(), "left to right: from the left edge").toBeCloseTo(0, 2);
    await page.evaluate(() => {
      document.getElementById("evidence")?.setAttribute("dir", "rtl");
      document.getElementById("evidence")?.setAttribute("lang", "ur");
    });
    expect(await origin(), "right to left: from the right edge").toBeCloseTo(1, 2);
    // the phone's marker (the phone restores the page's direction): at the 14:00 rest it is right of the strip's middle in English and left of it in Urdu
    const side = async (url: string): Promise<number> => {
      await open(page, SIZES[0], url);
      await at(page, Math.round((await sceneTop(page, "morning")) + 3 * SIZES[0].height * 0.6));
      return page.evaluate(() => {
        const now = (document.querySelector("#morning [data-now]") as Element).getBoundingClientRect();
        const strip = (document.querySelector("#morning [data-spine] svg") as Element).getBoundingClientRect();
        return (now.left + now.width / 2 - strip.left) / strip.width;
      });
    };
    expect(await side("/en")).toBeGreaterThan(0.5);
    expect(await side("/ur")).toBeLessThan(0.5);
  });
});

test.describe("everywhere the gate is closed the page is the plain stack", () => {
  const closed = async (page: Page): Promise<void> => {
    const state = await page.evaluate(() => ({
      positions: [...document.querySelectorAll("[data-stage]")].map((el) => getComputedStyle(el).position),
      snap: getComputedStyle(document.documentElement).scrollSnapType,
      rests: [...document.querySelectorAll("[data-snap]")].map((el) => getComputedStyle(el).display),
      header: getComputedStyle(document.querySelector("[data-landing-header]") as Element).position,
      slideHeaders: [...document.querySelectorAll("[data-slide-header]")].map((el) => getComputedStyle(el).display),
      transforms: [...document.querySelectorAll("[data-bar-fill], [data-stage-in]")].map((el) => getComputedStyle(el).transform),
      clock: getComputedStyle(document.querySelector("#morning [data-day-clock]") as Element, "::after").content,
      orange: getComputedStyle(document.querySelector('#morning [data-day-level="orange"]') as Element).display,
      green: getComputedStyle(document.querySelector('#morning [data-day-level="green"]') as Element).display,
      overflow: (document.scrollingElement?.scrollWidth ?? 0) - (document.scrollingElement?.clientWidth ?? 0),
    }));
    expect(new Set(state.positions)).toEqual(new Set(["static"]));
    expect(state.snap).toBe("none");
    expect(new Set(state.rests)).toEqual(new Set(["none"]));
    expect(state.header).not.toBe("fixed");
    expect(new Set(state.slideHeaders)).toEqual(new Set(["none"]));
    expect(new Set(state.transforms)).toEqual(new Set(["none"]));
    expect(["none", "normal"]).toContain(state.clock);
    expect(state.orange).not.toBe("none");
    expect(state.green).toBe("none");
    expect(state.overflow).toBeLessThanOrEqual(0);
  };

  const desktop = (name: string, size: { width: number; height: number }, reduced = false): void => {
    test(name, async ({ page, isMobile }) => {
      test.skip(isMobile, "the desktop project");
      if (reduced) await page.emulateMedia({ reducedMotion: "reduce" });
      await open(page, size);
      await closed(page);
    });
  };
  desktop("under reduced motion", SIZES[0], true);
  desktop("at 1099 px wide", { width: 1099, height: 800 });
  desktop("at 1280 x 639 (too short)", { width: 1280, height: 639 });
  desktop("at 400 percent zoom of a desktop window (about 320 CSS px wide)", { width: 320, height: 240 });

  test("other routes never snap: the worker, the replay and the crews keep scroll-snap-type none", async ({ page, isMobile }) => {
    test.skip(isMobile, "the desktop project");
    for (const url of ["/en/worker", "/en/replay", "/en/supervisor"]) {
      await page.setViewportSize(SIZES[0]);
      await page.goto(url);
      await page.waitForLoadState("networkidle");
      expect(await page.evaluate(() => getComputedStyle(document.documentElement).scrollSnapType), url).toBe("none");
    }
  });

  test("on a phone the page is the plain stack too", async ({ page, isMobile }) => {
    test.skip(!isMobile, "the phone project");
    await page.goto("/en");
    await page.waitForLoadState("networkidle");
    await closed(page);
  });
});
