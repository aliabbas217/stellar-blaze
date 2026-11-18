import { useTranslations } from "next-intl";
import { LevelMark } from "@/components/level/LevelSign";
import { Pictogram } from "@/components/level/Pictogram";
import { ProofChip } from "@/components/provenance/ProofChip";
import { FieldLink } from "@/components/shell/FieldLink";
import { ACTION_PRIMARY, ACTION_SECONDARY, ACTION_STOP } from "@/components/states/actions";
import { MissingProvenance } from "@/components/states/MissingProvenance";
import { policyClaim } from "@/features/judge/adapters";
import { CLAIMS_ENGLISH } from "@/i18n/claims-english";
import type { BanState } from "@/components/spine/TimeSpine";
import { EYEBROW, HEADING, TAG } from "./chapter-classes";
import { DayPhone } from "./DayPhone";
import type { Evidence } from "./evidence";
import { LandingHero, type LandingHeroProps } from "./LandingHero";
import { Scene } from "./Scene";
import { WaysIn } from "./WaysIn";

/*
 * The slides of the landing story (redesign S2, S8, S9): the hero (LandingHero.tsx: the promise and the live field), a morning on site, tonight's
 * plan, the boundary, last summer replayed, how its main checks came out and the ways in (the video and the role door, WaysIn.tsx) are the DECK,
 * full-bleed slides (Scene.tsx) that landing-scenes.css pins and plays on a desktop; what this does not show yet (`Limits`) comes after the deck,
 * in the padded page, and stays LAST (the page's claim rule is that the limits are stated last). Every slide has one skeleton: the words on the
 * left (`data-scene-copy`) and a picture in the frame on the right (`data-scene-picture`), whose content (`data-fit`) the stylesheet centres and
 * scales to fit the frame, so no slide is bigger than another. The copy of the story slides is Tier 2 (`judge.landing.story.*`, English by design,
 * decision D2): each is a `lang="en" dir="ltr"` block on its own, like the scoreboard it leads to, so a reader in Arabic or Urdu sees the page
 * chrome, the hero, the phone and the ways in in their language and the argument in English, with its numbers and the sentence that says what they
 * are. The ways in is Tier 1 and carries no such block. Server components with no script.
 *
 * The checks of the evidence ("How the main checks came out") are a slide of their own, after the bars: the bars, the sentence about the trade and
 * the two checks do not fit one screen at a readable size, and a slide that is not the same size as the others is what the owner rejected.
 * Remove landing-scenes.css and its import and the page is the plain stack.
 *
 * The pictures of the phone, the crew screen and the refusal are static demo pictures (`aria-hidden`, `inert`, labelled as made up); the numbers
 * are not: the four bars and their sentences come from `evidence.ts`, which reads the scored file, and nothing here types one. The three "Where
 * from" chips of the page are the field's caption, the bars and the two checks.
 */

export interface DeckProps {
  readonly hero: Omit<LandingHeroProps, "total">;
  readonly evidence: Evidence | null;
  /** The recorded forecast of the field's day (the colours of the phone's day strip) and the midday break's state on it. */
  readonly omaa: readonly number[];
  readonly ban: BanState;
}

/** Whether the checks have a slide of their own (they need the scored file's two verdicts and their proof). */
export const hasChecks = (evidence: Evidence | null): boolean => evidence !== null && evidence.barsProof !== null && evidence.verdicts.length > 0 && evidence.verdictProof !== null;

export function Deck({ hero, evidence, omaa, ban }: DeckProps) {
  const checks = hasChecks(evidence);
  const total = checks ? 7 : 6;
  return (
    <div data-landing-deck="" className="grid gap-24">
      <LandingHero {...hero} total={total} />
      <Morning omaa={omaa} ban={ban} total={total} />
      <Plan total={total} />
      <Boundary total={total} />
      <EvidenceChapter evidence={evidence} total={total} checks={checks} />
      {checks && evidence !== null ? <Checks evidence={evidence} total={total} /> : null}
      <WaysIn n={total} total={total} />
    </div>
  );
}

function Morning({ omaa, ban, total }: Pick<DeckProps, "omaa" | "ban"> & { readonly total: number }) {
  const t = useTranslations("judge.landing.story.morning");
  return (
    <Scene id="morning" titleId="morning-title" n={2} total={total} rests={4}>
      <div data-scene-copy="" className="grid max-w-[52ch] content-start gap-4">
        <p className={EYEBROW}>{t("eyebrow")}</p>
        <h2 id="morning-title" className={HEADING}>
          {t("heading")}
        </h2>
        <p className="text-lg text-ink-2">{t("body1")}</p>
        <p className="text-lg text-ink-2">{t("body2")}</p>
        <FieldLink href="/worker" className={`${ACTION_SECONDARY} justify-self-start`}>
          {t("link")}
        </FieldLink>
      </div>
      <div data-scene-picture="" className="grid min-w-0 justify-items-center">
        <DayPhone omaa={omaa} ban={ban} />
      </div>
    </Scene>
  );
}

const PLAN_CREWS = ["crewA", "crewC", "crewD"] as const;

function Plan({ total }: { readonly total: number }) {
  const t = useTranslations("judge.landing.story.plan");
  return (
    <Scene id="plan" titleId="plan-title" n={3} total={total}>
      <div data-scene-copy="" className="grid content-start gap-4">
        <p className={EYEBROW}>{t("eyebrow")}</p>
        <h2 id="plan-title" className={HEADING}>
          {t("heading")}
        </h2>
        <p className="max-w-[46ch] text-lg text-ink-2">{t("body")}</p>
        <FieldLink href="/supervisor" className={`${ACTION_SECONDARY} justify-self-start`}>
          {t("link")}
        </FieldLink>
      </div>
      <div data-scene-picture="" className="grid min-w-0 justify-items-center">
        <figure data-fit="" data-plan-fit="" className="grid gap-3">
        {/* A picture of the crews screen, not the screen: nothing in it can be pressed. The crews and the times are made up, and it says so. */}
        <div aria-hidden="true" inert data-plan-picture="" className="grid gap-4 rounded-card bg-panel p-4 min-[640px]:p-5">
          <ul className="grid">
            {PLAN_CREWS.map((crew) => (
              <li key={crew} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 border-b border-hair py-4 first:pt-0 last:border-b-0 min-[640px]:grid-cols-[10rem_minmax(0,1fr)_auto]">
                <span className="grid">
                  <span className="text-base font-semibold text-ink">{t(`${crew}.name`)}</span>
                  <span className="text-sm text-ink-3">{t(`${crew}.task`)}</span>
                </span>
                <span className="col-span-2 flex items-center gap-2 text-lg font-semibold text-ink min-[640px]:order-none min-[640px]:col-span-1">
                  <LevelMark level="orange" />
                  {t("level")}
                </span>
                <span className="row-start-1 col-start-2 justify-self-end min-[640px]:row-start-auto min-[640px]:col-start-auto">
                  <span className={TAG}>{t("unsigned")}</span>
                </span>
              </li>
            ))}
          </ul>
          <div data-stop-slab="" className={ACTION_STOP}>
            <Pictogram name="cross" className="size-5" />
            <span>{t("stop")}</span>
          </div>
        </div>
        <figcaption className="flex items-center gap-2 text-sm text-ink-3">
          <span className={TAG}>{t("tag")}</span>
          <span>{t("demo")}</span>
        </figcaption>
        </figure>
      </div>
    </Scene>
  );
}

function Boundary({ total }: { readonly total: number }) {
  const t = useTranslations("judge.landing.story.boundary");
  return (
    <Scene id="boundary" titleId="boundary-title" n={4} total={total}>
      <div data-scene-copy="" className="grid content-start gap-4">
        <p className={EYEBROW}>{t("eyebrow")}</p>
        <h2 id="boundary-title" className={HEADING}>
          {t("heading")}
        </h2>
        <p className="max-w-[46ch] text-lg text-ink-2">{t("body")}</p>
        <FieldLink href="/replay/governance" className={`${ACTION_SECONDARY} justify-self-start`}>
          {t("link")}
        </FieldLink>
      </div>
      <div data-scene-picture="" className="grid min-w-0 justify-items-center">
        <div className="grid gap-5" data-fit="" data-boundary-exchange="">
          <p className="rounded-card bg-panel px-6 py-5 text-xl text-ink">
            <b className="font-semibold">{t("request")}</b> {t("requestDetail")}
          </p>
          <p className="rounded-card bg-panel px-6 py-5 text-xl text-ink">
            <b className="font-semibold">{t("refused")}</b> {t("refusedDetail")}
          </p>
        </div>
      </div>
    </Scene>
  );
}

function EvidenceChapter({ evidence, total, checks }: { readonly evidence: Evidence | null; readonly total: number; readonly checks: boolean }) {
  const t = useTranslations("judge.landing.story.evidence");
  return (
    <Scene id="evidence" titleId="evidence-title" n={5} total={total}>
      <div data-scene-copy="" className="grid content-start gap-4">
        <p className={EYEBROW}>{t("eyebrow")}</p>
        <h2 id="evidence-title" className={HEADING}>
          {t("heading")}
        </h2>
        <p className="max-w-[46ch] text-lg text-ink-2">{t("body")}</p>
        {checks ? null : (
          <FieldLink href="/replay" className={`${ACTION_SECONDARY} justify-self-start`}>
            {t("scoreboard")}
          </FieldLink>
        )}
      </div>
      <div data-scene-picture="" className="grid min-w-0 justify-items-center">
        {evidence?.barsProof == null ? (
          <MissingProvenance what={t("unavailable")} />
        ) : (
          <div data-fit="" data-evidence-main="" className="grid content-start gap-6">
            <p className="text-sm text-ink-2">{t("caption")}</p>
            <ul className="grid gap-5" data-evidence-bars="">
              {evidence.bars.map((bar) => (
                <li key={bar.id} data-policy={bar.id} data-ours={bar.ours ? "" : undefined} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 min-[640px]:grid-cols-[11rem_minmax(0,1fr)_4.5rem]">
                  <span className={`col-span-2 text-base text-ink min-[640px]:col-span-1 ${bar.ours ? "font-semibold" : ""}`}>{bar.label}</span>
                  <span aria-hidden="true" className="h-4 min-w-0 overflow-hidden rounded-sign bg-panel">
                    <span data-bar-fill="" className={`block h-full rounded-sign ${bar.ours ? "bg-signal" : "bg-ink-3"}`} style={{ width: `${String(Math.max(bar.share * 100, bar.missedValue > 0 ? 1 : 0))}%` }} />
                  </span>
                  <span data-bar-missed="" className="text-end text-xl font-semibold text-ink tabular-nums">{bar.missed}</span>
                  <span data-bar-false-alarms="" className="col-span-2 text-sm text-ink-3 tabular-nums min-[640px]:col-start-2 min-[640px]:col-span-2">
                    {t("falseAlarms", { n: bar.falseAlarms })}
                  </span>
                </li>
              ))}
            </ul>
            {evidence.tradeoff === null ? null : (
              <p className="max-w-(--measure) text-base text-ink" data-warnings-tradeoff="">
                {evidence.tradeoff}
              </p>
            )}
            <p>
              <ProofChip proof={evidence.barsProof} />
            </p>
          </div>
        )}
      </div>
    </Scene>
  );
}

/** The two main checks, as plain sentences, with their "Where from": the slide after the bars. */
function Checks({ evidence, total }: { readonly evidence: Evidence; readonly total: number }) {
  const t = useTranslations("judge.landing.story.evidence");
  return (
    <Scene id="checks" titleId="checks-title" n={6} total={total}>
      <div data-scene-copy="" className="grid content-start gap-4">
        <p className={EYEBROW}>{t("eyebrow")}</p>
        <h2 id="checks-title" className={HEADING}>
          {t("verdicts")}
        </h2>
        <FieldLink href="/replay" className={`${ACTION_SECONDARY} justify-self-start`}>
          {t("scoreboard")}
        </FieldLink>
      </div>
      <div data-scene-picture="" className="grid min-w-0 justify-items-center">
        <div data-fit="" data-verdict-list="" data-evidence-checks="" className="grid content-start gap-4">
          <ul className="grid gap-5">
            {evidence.verdicts.map((verdict) => (
              <li key={verdict.id} data-verdict-id={verdict.id} {...(verdict.result === null ? {} : { "data-verdict-outcome": verdict.result })} className="max-w-(--measure) text-base text-ink">
                {verdict.text}
              </li>
            ))}
          </ul>
          <p>
            <ProofChip proof={evidence.verdictProof} />
          </p>
        </div>
      </div>
    </Scene>
  );
}

const LIMITS = ["one", "two", "three", "four"] as const;

/** The auditors' door: the proof sheet of the headline number, opened at its "For auditors" record (the sheet's `#audit`). */
export const AUDITORS_HREF = `/replay/proof/${policyClaim("P3_protect", "missed_danger_hours")}#audit`;

export function Limits() {
  const t = useTranslations("judge.landing.story.limits");
  return (
    <section id="limits" aria-labelledby="limits-title" {...CLAIMS_ENGLISH} data-claims-english="" className="grid gap-6">
      <h2 id="limits-title" className={EYEBROW}>
        {t("eyebrow")}
      </h2>
      <ul className="grid max-w-5xl gap-x-12 gap-y-0 min-[900px]:grid-cols-2">
        {LIMITS.map((item) => (
          <li key={item} className="border-t border-edge py-4 text-lg text-ink-2">
            {t(item)}
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-3">
        <FieldLink href="/replay" className={ACTION_PRIMARY}>
          {t("tested")}
        </FieldLink>
        <FieldLink href={AUDITORS_HREF} className={ACTION_SECONDARY}>
          {t("auditors")}
        </FieldLink>
      </div>
    </section>
  );
}
