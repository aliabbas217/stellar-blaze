/* The class lists the landing's slides share (Scene.tsx, LandingChapters.tsx and WaysIn.tsx), in one place so the pages read as one. */

/*
 * The content of a slide in the plain page: the old chapter's grid, now inside a full-bleed slide, so it centres itself to the content width and
 * carries the page's gutters. The two-column chapter from 900 px (the words 4/12, the picture 8/12); every slide, the hero and the ways in
 * included, has the same skeleton, so the pinned layout (landing-scenes.css) can give every slide one size and shape.
 */
const GUTTERS = "mx-auto w-full max-w-(--content-max) px-4 sm:px-6 min-[900px]:px-10";
export const STAGE_IN = `${GUTTERS} grid gap-6 min-[900px]:grid-cols-[minmax(0,4fr)_minmax(0,8fr)] min-[900px]:gap-12`;

export const HEADING = "font-display text-3xl leading-(--sign-leading-display) font-normal tracking-display";
export const EYEBROW = "text-sm font-semibold tracking-wide text-ink-3 uppercase";
export const TAG = "rounded-ctl px-1.5 py-0.5 text-xs font-semibold tracking-wide text-ink-2 uppercase inset-ring-[1.5px] inset-ring-edge";
