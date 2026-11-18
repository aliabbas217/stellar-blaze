import { useTranslations } from "next-intl";
import { ACTION_PRIMARY, ACTION_QUIET } from "@/components/states/actions";
import type { FieldGrid, FieldReading } from "./field-data";
import { FieldGate } from "./FieldGate";
import { FieldPoster, type FieldPanelProps } from "./FieldPoster";
import { Scene } from "./Scene";

/*
 * The hero, which is the first slide of the deck (redesign S9, brief v2): the promise on the left (the kicker, the h1, the lede and the two
 * actions, exactly one of them primary) and, in the frame every slide has, the LIVE 3D heat field with its hour scrubber, its Pause control and
 * its caption ("Where from"), unchanged (FieldGate, FieldIsland, FieldPoster). The phone that used to stand beside it is the next slide's picture
 * (DayPhone.tsx), so the map has the hero to itself (D7: the field stays in the hero, the readout stays gone).
 *
 * Plain page (no pinned scenes): the hero is the section it always was, the copy then the field, side by side from 900 px. With the pinned deck
 * the frame is the same size as every other slide's and the field fills it (landing-scenes.css gives the field box the room that is left over
 * the scrubber and the caption; the field's own code does not change).
 */

export interface LandingHeroProps {
  readonly panel: FieldPanelProps;
  readonly grid: FieldGrid;
  readonly reading: FieldReading;
  readonly total: number;
}

export function LandingHero({ panel, grid, reading, total }: LandingHeroProps) {
  const t = useTranslations("judge.landing");
  return (
    <Scene
      id="hero"
      titleId="landing-title"
      n={1}
      total={total}
      claims={false}
      attrs={{ "data-landing-hero": "" }}
      sectionClassName="border-b border-hair"
      className="py-8 min-[1100px]:py-14"
    >
      <div data-scene-copy="" className="grid content-start gap-5 min-[900px]:self-center">
        <p data-contrast="body" data-contrast-name="kicker" className="text-sm text-ink-3">{t("kicker")}</p>
        <h1
          id="landing-title"
          data-contrast="large"
          data-contrast-name="h1"
          className="font-display text-4xl leading-(--sign-leading-display) font-normal tracking-display min-[1100px]:text-5xl min-[1100px]:rtl:text-4xl"
        >
          {t("title")}
        </h1>
        <p data-contrast="body" data-contrast-name="lede" className="max-w-[44ch] text-lg text-ink-2">{t("lede")}</p>
        {/* Exactly one primary action here. Plain in-page anchors, no script and no smooth scrolling: the targets are the second slide and the ways in (WaysIn.tsx). */}
        <div data-hero-actions="" className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-2">
          <a href="#morning" className={ACTION_PRIMARY}>
            {t("hero.primary")}
          </a>
          <a href="#ways-in" className={ACTION_QUIET}>
            {t("hero.skip")}
          </a>
        </div>
      </div>
      <div data-scene-picture="" data-hero-frame="" className="grid min-w-0">
        <div data-field-column="" className="grid min-w-0 content-start gap-3">
          <FieldGate panel={panel}>
            <FieldPoster panel={panel} grid={grid} reading={reading} />
          </FieldGate>
        </div>
      </div>
    </Scene>
  );
}
