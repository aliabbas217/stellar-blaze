import { useLocale, useTranslations } from "next-intl";
import { dayFormat } from "@/components/charts/day-format";
import { proofFromStaticFile } from "@/components/provenance/proof";
import { buildStory } from "@/components/provenance/proof-story";
import { FieldLink } from "@/components/shell/FieldLink";
import { MachineTranslationNotice } from "@/components/shell/MachineTranslationNotice";
import { StoryNav } from "@/components/shell/StoryNav";
import { makeFormat } from "@/features/judge/adapters";
import { banStateFor, SEASON_BAN } from "@/features/judge/ban";
import type { EvalData } from "@/features/judge/data";
import { readingAt } from "./field-data";
import type { FieldHeroData } from "./field-server";
import type { FieldPanelProps } from "./FieldPoster";
import { buildEvidence } from "./evidence";
import { Deck, Limits } from "./LandingChapters";
import { LandingHeader } from "./LandingHeader";

/*
 * The landing page: a story in the order of the build plan (redesign S2, A2), promise, person, product, then the evidence as the payoff, and
 * since S8 the way in (the role door and the video) AFTER the story, not before it (this supersedes ADR 0076 section 2's hero). Since S9 it is a
 * DECK of slides (LandingChapters.tsx, Scene.tsx, LandingHero.tsx, src/styles/landing-scenes.css), every one the same size and shape:
 *
 *   1. the hero: the promise (the h1 and its lede), its one primary action (See how it works, an in-page anchor to the second slide) and one
 *      quiet one (Skip to the demo, an anchor to the ways in), and in the frame the live 3D heat field with its caption (D7). The field is drawn
 *      from the recorded forecast grid after first paint (FieldGate), the poster is the server's loading state, and the old six-line readout and
 *      the statistic that led the page are gone. The phone sign that stood beside the field is the next slide's picture.
 *   2. a morning on site (a phone plays a day), tonight's plan, the boundary, last summer replayed, how its main checks came out, then the ways in
 *      (WaysIn.tsx: the video and the ROLE DOOR, four tiles, the way in for each kind of visitor). On a desktop each slide pins and the next slides
 *      over it, and the page comes to rest on a whole slide; elsewhere the deck is the plain stack. Then what this does not show yet, which
 *      stays LAST.
 *   3. the foot: the story footer (Back and Next) and the machine-translation notice.
 *
 * A server component over build-time files: nothing here fetches, and every number on it is read from a committed file by the code that is
 * imported here (never typed): the four bars and their sentences from the scored Warnings file (evidence.ts), the phone's day strip and the field
 * from the recorded forecast. Claim rules this page keeps: no win claim (the regulator's zones raise fewer false alarms, and the sentence under
 * the bars says so), no probability, "tested on summer 2026, every setting chosen on 2024 and 2025 data", and the limits stated last.
 * The unledgered season counts of the old chapter 1 are not on this page (they live behind a number's "Where from" chip only).
 */

export interface LandingViewProps {
  readonly field: FieldHeroData;
  /** What the scored-file loader found; null when it failed or there is none. */
  readonly data: EvalData | null;
  readonly dir: "ltr" | "rtl";
}

export function LandingView({ field, data, dir }: LandingViewProps) {
  const t = useTranslations("judge.landing");
  const ts = useTranslations("judge.scoreboard");
  const locale = useLocale();
  const format = makeFormat(locale);
  const f = dayFormat(locale);

  // ---- the field of the hero ----
  const day = field.grid.day;
  const dayLabel = `${f.withWeekday(day)} ${day.slice(0, 4)}`;
  const ban = banStateFor(SEASON_BAN, day, locale);
  const panel: FieldPanelProps = {
    day,
    dayLabel,
    omaa: field.omaa,
    peakHour: field.peakHour,
    ban,
    // The file's own words are the proof's protocol and script (it says plainly that this day is an illustration, not the scored day).
    proof: proofFromStaticFile(field.file, t("field.proofWhat", { day: dayLabel }), {
      story: buildStory("field", { day }),
      protocol: field.grid.why,
      script: field.grid.physics,
      label: "RECORDED",
    }),
    dir,
  };
  const reading = readingAt(field.grid, field.omaa, field.peakHour);
  const evidence = buildEvidence(data, format, ts);

  return (
    <>
      <FieldLink
        href="/replay"
        className="sr-only rounded-sign bg-ink px-4 py-3 text-base font-medium text-ground focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-50"
      >
        {t("skip")}
      </FieldLink>

      <LandingHeader />

      <main id="main-content" className="flex flex-col">
        {/* The deck is full-bleed (each slide centres its own content), so it is outside the padded page. Its first slide is the hero. */}
        <Deck hero={{ panel, grid: field.grid, reading }} evidence={evidence} omaa={field.omaa} ban={ban} />

        {/* The foot: the limits (LAST, by the page's claim rule), the story footer and the one quiet line of a machine-translated catalogue (architect ruling 2026-11-15). */}
        <div data-landing-foot="">
          <div className="mx-auto flex w-full max-w-(--content-max) flex-col gap-24 px-4 pt-24 pb-12 sm:px-6 min-[900px]:px-10">
            <Limits />

            <StoryNav current="problem" />

            <MachineTranslationNotice />
          </div>
        </div>
      </main>
    </>
  );
}
