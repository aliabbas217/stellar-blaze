import { mkdirSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page, type TestInfo } from "@playwright/test";
import en from "../../messages/en.json";
import { watchConsole } from "./gate.ts";

/*
 * The landing's native-scroll tilt and its "ways in" (redesign S8), measured in a production build. The whole effect is one gated CSS block
 * (src/styles/landing-tilt.css); these tests hold what a browser really does with it:
 *   - ON at a desktop size with a fine hovering pointer and no reduced-motion request (the pictures are on a view timeline), and OFF at 390 wide,
 *     under reduced motion, below 1100 x 640, and on a touch device (the fallback, the plain page, is the tested state);
 *   - every picture is FLAT (computed transform `none`) when centred and tilted while entering, so the pose never sits on something being read;
 *   - the page never gains a horizontal scroll, at three widths and at scroll positions that include every picture mid-entry, left to right
 *     and right to left;
 *   - nothing is requested from a YouTube host on load (the video is a click-to-load facade, and today there is no id);
 *   - both hero anchors land on their sections; the role door's four destinations are in the ways in and reachable.
 * A title that says "(desktop)" runs in the desktop project only: the touch project cannot have the effect, by design, and says so in its own
 * "off" test. Every title contains "landing", so `pnpm e2e -g landing` selects them.
 *
 * SB_S8_SHOTS names a directory for the review screenshots (the last test); without it that test is skipped and nothing is written.
 */

const TILT = "[data-tilt]";
const VIEW = { width: 1280, height: 800 };

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
});

function desktopOnly(testInfo: TestInfo): void {
  test.skip(testInfo.project.name !== "desktop-chromium", "the effect needs a fine hovering pointer: the touch project has none, and its own test asserts it is off");
}

async function open(page: Page, size = VIEW, url = "/en"): Promise<string[]> {
  const errors = watchConsole(page);
  await page.setViewportSize(size);
  await page.goto(url);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  return errors;
}

/** Two animation frames: a scroll-driven animation is evaluated by the compositor on the frame after a scroll. */
async function frames(page: Page): Promise<void> {
  await page.evaluate(() => new Promise<void>((resolve) => {
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          resolve();
        });
      });
    }),
  );
}

/** Scrolls so that `selector` is centred in the viewport (a picture taller than the viewport is aligned to its top). */
async function centre(page: Page, selector: string): Promise<void> {
  await page.evaluate((sel) => {
    const el = document.querySelector(sel) as HTMLElement;
    const r = el.getBoundingClientRect();
    const top = r.height >= window.innerHeight ? r.top : r.top - (window.innerHeight - r.height) / 2;
    window.scrollTo({ top: window.scrollY + top, behavior: "instant" });
  }, selector);
  await frames(page);
}

/** Scrolls so that the top `fraction` of the picture's height (at most the viewport's) has entered at the bottom edge of the viewport. */
async function entering(page: Page, selector: string, fraction: number): Promise<void> {
  await page.evaluate(
    ([sel, f]) => {
      const el = document.querySelector(sel as string) as HTMLElement;
      const r = el.getBoundingClientRect();
      const visible = Math.min(r.height, window.innerHeight) * (f as number);
      window.scrollTo({ top: window.scrollY + r.top - (window.innerHeight - visible), behavior: "instant" });
    },
    [selector, fraction],
  );
  await frames(page);
}

const style = <K extends string>(page: Page, selector: string, props: readonly K[]): Promise<Record<K, string>> =>
  page.evaluate(
    ([sel, names]) => {
      const cs = getComputedStyle(document.querySelector(sel) as Element);
      return Object.fromEntries((names as unknown as string[]).map((name) => [name, name.startsWith("--") ? cs.getPropertyValue(name) : (cs as unknown as Record<string, string>)[name] ?? ""]));
    },
    [selector, props] as const,
  ) as Promise<Record<K, string>>;

/** The marked pictures, in page order, each as a selector that finds exactly it. */
const PICTURES: readonly { readonly id: "plan" | "boundary" | "evidence" | "ways-in"; readonly selector: string }[] = [
  { id: "plan", selector: "#plan [data-tilt]" },
  { id: "boundary", selector: "#boundary [data-tilt]" },
  { id: "evidence", selector: "#evidence [data-tilt]" },
  { id: "ways-in", selector: "#ways-in [data-tilt]" },
];

test("landing tilt (desktop): at 1280 x 800 the four pictures are on a view timeline, the sections are screens, and the hero is untouched", async ({ page }, testInfo) => {
  desktopOnly(testInfo);
  await open(page);
  await expect(page.locator(TILT)).toHaveCount(4);
  for (const { id, selector } of PICTURES) {
    const css = await style(page, selector, ["animationName", "animationTimeline", "animationRange", "animationFillMode", "animationTimingFunction", "willChange", "opacity"]);
    expect(css.animationName, id).toBe("landing-tilt-settle");
    expect(css.animationTimeline, id).toMatch(/^view\(/);
    expect(css.animationFillMode, id).toBe("backwards");
    expect(css.animationTimingFunction, id).toBe("linear");
    expect(css.willChange, id).toBe("auto");
    expect(css.opacity, id).toBe("1");
  }
  // five sections read as a screen by `min-height` (88svh, at most 52rem): 704 px of an 800 px viewport; never a `height`
  for (const id of ["morning", "plan", "boundary", "evidence", "ways-in"]) {
    const css = await style(page, `#${id}`, ["minHeight", "alignContent"]);
    expect(css.minHeight, id).toBe("704px");
    expect(css.alignContent, id).toBe("center");
    expect(await page.locator(`#${id}`).evaluate((el) => (el as HTMLElement).style.height), id).toBe("");
  }
  // the limits are a list and stay content-sized; the hero has no picture marked, and its phone and field are not animated
  expect((await style(page, "#limits", ["minHeight"])).minHeight).not.toBe("704px");
  expect(await page.locator("[data-landing-hero] [data-tilt]").count()).toBe(0);
  expect((await style(page, "[data-hero-phone]", ["animationName"])).animationName).toBe("none");
  expect((await style(page, "[data-field-stage]", ["animationName"])).animationName).toBe("none");
  // no picture holds the 3D scene
  expect(await page.locator("[data-tilt] canvas").count()).toBe(0);
});

const OFF: readonly { readonly name: string; readonly size: { width: number; height: number }; readonly reduced: boolean }[] = [
  { name: "390 wide (a phone)", size: { width: 390, height: 844 }, reduced: false },
  { name: "reduced motion at 1280 x 800", size: VIEW, reduced: true },
  { name: "1099 wide", size: { width: 1099, height: 800 }, reduced: false },
  { name: "639 high", size: { width: 1280, height: 639 }, reduced: false },
  { name: "320 wide (400 % zoom)", size: { width: 320, height: 640 }, reduced: false },
];

for (const { name, size, reduced } of OFF) {
  test(`landing tilt is off at ${name}: nothing is animated, the sections are not min-height screens and no picture has a transform`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: reduced ? "reduce" : "no-preference" });
    await open(page, size);
    for (const { id, selector } of PICTURES) {
      const css = await style(page, selector, ["animationName", "animationTimeline", "transform"]);
      expect(css.animationName, id).toBe("none");
      expect(css.animationTimeline, id).toBe("auto");
      expect(css.transform, id).toBe("none");
      await entering(page, selector, 0.3);
      expect((await style(page, selector, ["transform"])).transform, `${id} mid-entry`).toBe("none");
    }
    for (const id of ["morning", "plan", "boundary", "evidence", "ways-in"]) {
      expect((await style(page, `#${id}`, ["minHeight"])).minHeight, id).toMatch(/^(auto|0px)$/);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
  });
}

test("landing tilt is off on a touch device even at a desktop size (the mobile project: no hover, a coarse pointer)", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "mobile-chromium", "this asserts the touch emulation of the mobile project");
  await open(page, VIEW);
  expect(await page.evaluate(() => matchMedia("(hover: hover) and (pointer: fine)").matches)).toBe(false);
  for (const { id, selector } of PICTURES) expect((await style(page, selector, ["animationName"])).animationName, id).toBe("none");
});

test("landing tilt (desktop): every picture is flat when centred, tilted while it enters, and flat again for good once it has", async ({ page }, testInfo) => {
  desktopOnly(testInfo);
  await open(page);
  for (const { id, selector } of PICTURES) {
    await centre(page, selector);
    expect((await style(page, selector, ["transform"])).transform, `${id}: centred, flat`).toBe("none");
    // 30 % in at the bottom edge: the pose is on (a perspective matrix, not the identity)
    await entering(page, selector, 0.3);
    const mid = (await style(page, selector, ["transform"])).transform;
    expect(mid, `${id}: 30 % in, tilted`).toMatch(/^matrix3d\(/);
    // 100 % in (the whole picture, or a viewport of it, is inside): flat
    await entering(page, selector, 1);
    expect((await style(page, selector, ["transform"])).transform, `${id}: fully entered, flat`).toBe("none");
    // read past it (it is above the viewport): still flat
    await page.evaluate((sel) => {
      const el = document.querySelector(sel) as HTMLElement;
      window.scrollTo({ top: window.scrollY + el.getBoundingClientRect().bottom + 40, behavior: "instant" });
    }, selector);
    await frames(page);
    expect((await style(page, selector, ["transform"])).transform, `${id}: scrolled past, flat`).toBe("none");
  }
});

test("landing tilt (desktop): the pose is a small settle, never a swing, and a link in the ways in works on a tilted block", async ({ page }, testInfo) => {
  desktopOnly(testInfo);
  await open(page);
  await entering(page, "#ways-in [data-tilt]", 0.3);
  const matrix = (await style(page, "#ways-in [data-tilt]", ["transform"])).transform;
  const values = /^matrix3d\((.+)\)$/.exec(matrix)?.[1]?.split(",").map(Number) ?? [];
  expect(values).toHaveLength(16);
  // the scale on the diagonal is within 12 % of 1 even at the start of the entry: it recedes a little
  expect(values[0], "x scale").toBeGreaterThan(0.85);
  expect(values[0], "x scale").toBeLessThan(1.001);
  // the door is a real link in the tilted block: the pointer reaches it while it is settling
  const tile = page.locator('#ways-in [data-role-door] a[data-role="worker"]');
  await expect(tile).toBeVisible();
  await tile.click();
  await expect(page).toHaveURL(/\/en\/worker$/);
});

for (const [label, url] of [
  ["English", "/en"],
  ["Urdu", "/ur"],
] as const) {
  for (const width of [1100, 1280, 1440] as const) {
    test(`landing tilt: no horizontal overflow in ${label} at ${String(width)} wide, at the top, with each picture entering, and at the foot`, async ({ page }) => {
      await open(page, { width, height: 800 }, url);
      const overflow = (): Promise<number> => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      const bodyOverflow = (): Promise<number> => page.evaluate(() => document.body.scrollWidth - document.body.clientWidth);
      expect(await overflow(), "top").toBeLessThanOrEqual(0);
      for (const { id, selector } of PICTURES) {
        for (const fraction of [0.05, 0.3, 0.7, 1]) {
          await entering(page, selector, fraction);
          expect(await overflow(), `${id} ${String(fraction)} in`).toBeLessThanOrEqual(0);
          expect(await bodyOverflow(), `${id} ${String(fraction)} in (body)`).toBeLessThanOrEqual(0);
        }
      }
      await page.evaluate(() => {
    window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "instant" });
  });
      await frames(page);
      expect(await overflow(), "foot").toBeLessThanOrEqual(0);
    });
  }
}

test("landing tilt (desktop): right to left mirrors the pose of the ways in (Urdu), and the English story pictures of an Urdu page do not mirror", async ({ page }, testInfo) => {
  desktopOnly(testInfo);
  await open(page, VIEW, "/ur");
  const ways = await style(page, "#ways-in [data-tilt]", ["--tilt-sign", "transformOrigin"]);
  expect(ways["--tilt-sign"].trim(), "the translated section mirrors").toBe("-1");
  // the origin is the right edge: its x is the whole width of the box
  const box = await page.locator("#ways-in [data-tilt]").evaluate((el) => (el as HTMLElement).offsetWidth);
  expect(Number.parseFloat(ways.transformOrigin.split(" ")[0] ?? "")).toBeCloseTo(box, 0);
  // the plan picture is inside a lang=en dir=ltr block: its own direction is left to right, so it keeps the English pose
  const plan = await style(page, "#plan [data-tilt]", ["--tilt-sign", "transformOrigin"]);
  expect(plan["--tilt-sign"].trim()).toBe("1");
  expect(Number.parseFloat(plan.transformOrigin.split(" ")[0] ?? "")).toBe(0);
  // non-vacuous: English has the left-to-right pose on the ways in
  await page.goto("/en");
  expect((await style(page, "#ways-in [data-tilt]", ["--tilt-sign"]))["--tilt-sign"].trim()).toBe("1");
  // and mid-entry the Urdu block is tilted the other way: the two matrices differ in the sign of the Y rotation term
  await page.goto("/ur");
  await entering(page, "#ways-in [data-tilt]", 0.3);
  const rtl = Number((/^matrix3d\((.+)\)$/.exec((await style(page, "#ways-in [data-tilt]", ["transform"])).transform)?.[1] ?? "").split(",")[2]);
  await page.goto("/en");
  await entering(page, "#ways-in [data-tilt]", 0.3);
  const ltr = Number((/^matrix3d\((.+)\)$/.exec((await style(page, "#ways-in [data-tilt]", ["transform"])).transform)?.[1] ?? "").split(",")[2]);
  expect(Math.sign(rtl)).toBe(-Math.sign(ltr));
  expect(Math.abs(ltr)).toBeGreaterThan(0.05);
});

test("landing makes no request to a YouTube host on load or while reading the whole page, and the video block holds no player", async ({ page }) => {
  const hosts: string[] = [];
  page.on("request", (request) => {
    const host = new URL(request.url()).hostname;
    if (/youtube|youtu\.be|ytimg|googlevideo|ggpht|doubleclick/i.test(host)) hosts.push(request.url());
  });
  await open(page, VIEW);
  await page.waitForLoadState("networkidle");
  for (const { selector } of PICTURES) await centre(page, selector);
  await page.evaluate(() => {
    window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "instant" });
  });
  await frames(page);
  expect(hosts).toEqual([]);
  await expect(page.locator("iframe")).toHaveCount(0);
  await expect(page.locator("#ways-in [data-video-embed]")).toBeVisible();
  // today no video is set: the panel says so, with no button and no third-party content
  await expect(page.locator("#ways-in [data-video-panel]")).toContainText(en.judge.landing.video.soon);
  await expect(page.locator("#ways-in [data-video-panel] button, #ways-in [data-video-panel] a")).toHaveCount(0);
});

for (const [anchor, id, label] of [
  ["#morning", "morning", en.judge.landing.hero.primary],
  ["#ways-in", "ways-in", en.judge.landing.hero.skip],
] as const) {
  test(`landing hero anchor "${label}" lands on ${anchor}, a section with a heading, with no script and no smooth scroll`, async ({ page }) => {
    await open(page, { width: page.viewportSize()?.width ?? 1280, height: page.viewportSize()?.height ?? 800 });
    expect(await page.evaluate(() => getComputedStyle(document.documentElement).scrollBehavior)).toBe("auto");
    const link = page.getByRole("link", { name: label });
    await expect(link).toHaveAttribute("href", anchor);
    await link.click();
    await expect(page).toHaveURL(new RegExp(`/en${anchor}$`));
    await frames(page);
    const landed = await page.evaluate((sectionId) => {
      const section = document.getElementById(sectionId) as HTMLElement;
      const r = section.getBoundingClientRect();
      const h2 = section.querySelector("h2") as HTMLElement;
      const hr = h2.getBoundingClientRect();
      return { top: r.top, headingTop: hr.top, headingBottom: hr.bottom, viewport: window.innerHeight, scrolled: window.scrollY };
    }, id);
    expect(landed.scrolled, "the page scrolled").toBeGreaterThan(200);
    expect(landed.top, "the section starts near the top of the viewport").toBeGreaterThanOrEqual(-1);
    expect(landed.top).toBeLessThan(120);
    expect(landed.headingBottom, "its heading is in view").toBeLessThan(landed.viewport);
    await expect(page.locator(`#${id} h2`)).toBeVisible();
  });
}

test("landing ways in: the video block and the role door, exactly the four destinations, 44 px tiles, video left and door right from 900 px", async ({ page }) => {
  const errors = await open(page, { width: 1366, height: 768 });
  const ways = page.locator("#ways-in");
  await expect(ways.getByRole("heading", { level: 2 })).toHaveText("Choose your way in");
  const door = ways.getByRole("navigation", { name: "Who is this for?" }).getByRole("link");
  await expect(door).toHaveText([/^I work on a site/, /^I run a crew/, /^I look after safety/, /^I am reviewing this/]);
  expect(await door.evaluateAll((els) => els.map((el) => el.getAttribute("href")))).toEqual(["/en/worker", "/en/supervisor/enter", "/en/hse/enter", "/en/tour"]);
  for (const height of await door.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().height))) expect(height).toBeGreaterThanOrEqual(44);
  // the demo tag and its sentence came with the door
  await expect(ways).toContainText("This is a demo. The crews and people are made up. Workers never need an account.");
  // two columns: the video panel is left of the door, 16:9
  await centre(page, "#ways-in [data-tilt]");
  const panel = await page.locator("#ways-in [data-video-panel]").boundingBox();
  const nav = await page.locator("#ways-in [data-role-door]").boundingBox();
  expect(panel?.x ?? 0).toBeLessThan(nav?.x ?? 0);
  expect((panel?.width ?? 0) / (panel?.height ?? 1)).toBeCloseTo(16 / 9, 1);
  // stacked below 900: the video is above the door
  await page.setViewportSize({ width: 800, height: 900 });
  const stackedPanel = await page.locator("#ways-in [data-video-panel]").boundingBox();
  const stackedDoor = await page.locator("#ways-in [data-role-door]").boundingBox();
  expect((stackedPanel?.y ?? 0) + (stackedPanel?.height ?? 0)).toBeLessThanOrEqual((stackedDoor?.y ?? 0) + 1);
  // the page is still clean
  expect(errors).toEqual([]);
});

/**
 * The four tiles are reachable (the element under the pointer is the tile, or something inside it, once it is centred) at the sizes where
 * the ways in changes its layout, in English and in Urdu: a tilted or clipped block must never cover them.
 */
for (const [url, width, height] of [
  ["/en", 900, 800],
  ["/en", 1100, 800],
  ["/en", 1366, 768],
  ["/ur", 1024, 768],
  ["/ur", 1440, 900],
] as const) {
  test(`landing ways in keeps the four door tiles reachable at ${url} ${String(width)}x${String(height)}`, async ({ page }) => {
    await open(page, { width, height }, `${url}?static`);
    const result = await page.evaluate(async () => {
      const verdicts: string[] = [];
      for (const el of document.querySelectorAll("#ways-in [data-role-door] a")) {
        el.scrollIntoView({ block: "center", behavior: "instant" });
        await new Promise<void>((resolve) => {
          requestAnimationFrame(() => {
            requestAnimationFrame(() => {
              resolve();
            });
          });
        });
        const box = el.getBoundingClientRect();
        const top = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
        verdicts.push(top !== null && (el === top || el.contains(top)) ? "reachable" : `covered by ${top?.tagName ?? "nothing"}`);
      }
      return verdicts;
    });
    expect(result).toEqual(["reachable", "reachable", "reachable", "reachable"]);
  });
}

test("landing tilt screenshots for review (only when SB_S8_SHOTS names a directory)", async ({ page }, testInfo) => {
  const dir = process.env.SB_S8_SHOTS;
  test.skip(dir === undefined || dir === "", "set SB_S8_SHOTS to write the review screenshots");
  test.skip(testInfo.project.name !== "desktop-chromium", "one project is enough for the pictures");
  test.setTimeout(240_000);
  mkdirSync(dir as string, { recursive: true });
  const shot = async (name: string): Promise<void> => {
    await frames(page);
    await page.screenshot({ path: path.join(dir as string, `${name}.png`) });
  };
  for (const size of [
    { width: 1440, height: 900 },
    { width: 1280, height: 800 },
    { width: 390, height: 844 },
  ]) {
    const tag = String(size.width);
    await open(page, size);
    await page.waitForTimeout(1500);
    await shot(`hero-${tag}`);
    for (const { id, selector } of PICTURES) {
      await entering(page, selector, 0.3);
      await shot(`${id}-mid-${tag}`);
      await entering(page, selector, 0.55);
      await shot(`${id}-mid55-${tag}`);
      await centre(page, selector);
      await shot(`${id}-rest-${tag}`);
    }
    await page.evaluate(() => {
    window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "instant" });
  });
    await shot(`limits-foot-${tag}`);
  }
  await open(page, VIEW, "/ur");
  await page.waitForTimeout(1500);
  await entering(page, "#ways-in [data-tilt]", 0.3);
  await shot("ur-ways-in-mid-1280");
  await centre(page, "#ways-in [data-tilt]");
  await shot("ur-ways-in-rest-1280");
  await page.evaluate(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
  });
  await frames(page);
  await page.screenshot({ path: path.join(dir as string, "ur-full-1280.png"), fullPage: true });
});
