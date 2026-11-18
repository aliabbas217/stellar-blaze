import { useTranslations } from "next-intl";
import { EYEBROW, HEADING, TAG } from "./chapter-classes";
import { LandingVideo } from "./LandingVideo";
import { RoleDoor } from "./RoleDoor";
import { Scene } from "./Scene";

/*
 * "Choose your way in" (redesign S8): the role door, moved down from the hero so the page tells its story first, and the 3-minute video.
 * Tier 1, in the visitor's own language, and NOT an English claims block (the copy of the chapters around it is: LandingChapters.tsx). It
 * sits after the evidence and before the limits, which stay last.
 *
 * It is the last slide of the deck (Scene.tsx; src/styles/landing-scenes.css): its video panel and four tiles settle as the slide slides in. The video is left and the door right from 900 px, stacked below. The door is the same component with the same four
 * destinations (role-door-destinations.ts); in the half column its four tiles stack in one column (two would be about 190 px wide at 900 px).
 * The demo tag and note that used to sit under the door in the hero come with it, with their contrast marks (measured here by
 * tests/e2e/judge-landing-contrast.spec.ts, as the hero's own copy is).
 */
export function WaysIn({ n, total }: { readonly n: number; readonly total: number }) {
  const t = useTranslations("judge.landing");
  return (
    <Scene id="ways-in" titleId="ways-in-title" n={n} total={total} claims={false} story>
      <div data-scene-copy="" className="grid content-start gap-4">
        <p className={EYEBROW}>{t("ways.eyebrow")}</p>
        <h2 id="ways-in-title" className={HEADING}>
          {t("ways.heading")}
        </h2>
      </div>
      <div data-scene-picture="" className="grid min-w-0 justify-items-center">
        <div data-fit="" data-ways-in-grid="" className="grid w-full min-w-0 grid-cols-1 gap-8 min-[900px]:grid-cols-2 min-[900px]:items-start min-[900px]:gap-12">
        <LandingVideo />
        <div className="grid min-w-0 content-start gap-4">
          <RoleDoor className="min-[900px]:[&_ul]:grid-cols-1" />
          {/* The contrast check reads the pixels of every marked element's boxes: a box that holds the tag's ring reads the ring (a border, not text), so the tag and the sentence are marked separately, the tag as a label (only its glyph pixels count). */}
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-3">
            <span data-contrast="label" data-contrast-name="demo-tag" className={TAG}>{t("phone.demo")}</span>
            <span data-contrast="body" data-contrast-name="door-note" className="min-w-0 flex-1 basis-56">{t("door.note")}</span>
          </p>
        </div>
        </div>
      </div>
    </Scene>
  );
}
