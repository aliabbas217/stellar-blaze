import { useLocale, useTranslations } from "next-intl";
import type { CSSProperties } from "react";
import { LevelSign } from "@/components/level/LevelSign";
import { Pictogram } from "@/components/level/Pictogram";
import { TimeSpine, type BanState } from "@/components/spine/TimeSpine";
import { percentAt } from "@/components/spine/geometry";
import { ACTION_STOP } from "@/components/states/actions";
import { dirFor } from "@/i18n/direction";
import { REST, STEPS, STRIP, clockText, type DemoStep } from "./day-phone-data";

/*
 * The phone of the morning slide, "a morning on site" (redesign S9; it used to stand in the hero, where the live field is now): drawn once for each of the four levels, stacked in one grid
 * cell. Built from the same presentational parts as HeroPhone.tsx (the level sign, the time spine, the pictograms, the Stop-tier slab) with static
 * demo props, so it is a PICTURE of the product, never a reading: `aria-hidden` and `inert`, labelled Demo on the glass, and its words are the
 * caption's. Each of the four layers is hidden from assistive tech and inert on its own, so no level's words are ever exposed twice.
 *
 * Plain page (no scroll animation: a phone, a narrow window, reduced motion, an old browser): only the ORANGE layer is shown, the clock reads the
 * resting time (10:15) and the "Now" marker stands there. With landing-scenes.css the scroll plays the day: the clock, the marker and the
 * four layers' opacity follow the scroll (the hooks are the data-day-* attributes below; the constants are day-phone-data.ts).
 *
 *   - the colours of the day strip are the recorded forecast of the field's own day (`omaa`), as in the hero: data, not decoration;
 *   - the words are the app's own: levels.name.*, worker.today.kicker.site, worker.today.until, worker.today.lead.*, in the page's language. The
 *     scene around the phone is an English claims block, so the glass restores the page's `lang` and `dir`;
 *   - `--day-now0` and `--day-sign` give the stylesheet the resting position of the marker (percent of the strip) and the strip's direction.
 */

type Custom = CSSProperties & Record<`--${string}`, string>;

export interface DayPhoneProps {
  /** The field day's 24 hourly values (recorded forecast): the colours of the strip. */
  readonly omaa: readonly number[];
  readonly ban: BanState;
}

function Layer({ step, live }: { readonly step: DemoStep; readonly live: boolean }) {
  const today = useTranslations("worker.today");
  const lead =
    step.lead.kind === "cycle"
      ? today("lead.cycle", { work: String(step.lead.work), rest: String(step.lead.rest) })
      : today(step.lead.kind === "stop" ? "lead.stop" : "lead.siteRules");
  return (
    <div data-day-level={step.level} aria-hidden="true" inert className={`grid content-start gap-4 ${live ? "" : "hidden"}`}>
      <LevelSign
        level={step.level}
        kind="live"
        size="hero"
        kicker={today("kicker.site")}
        until={today.rich("until", { time: step.until, bdi: (chunks) => <bdi>{chunks}</bdi> })}
      />
      <p className="grid grid-cols-[2.5rem_1fr] items-center gap-3 text-lg leading-(--sign-leading-text) font-medium text-ink">
        <Pictogram name="shade" className="size-10" />
        <span>{lead}</span>
      </p>
    </div>
  );
}

export function DayPhone({ omaa, ban }: DayPhoneProps) {
  const t = useTranslations("judge.landing.phone");
  const nav = useTranslations("worker.nav");
  const spine = useTranslations("worker.today.spine");
  const locale = useLocale();
  const dir = dirFor(locale);
  const restHour = REST.minute / 60;
  const cells = omaa.map((wbgtC, hour) => ({ hour, wbgtC })).filter((cell) => cell.hour >= STRIP.from && cell.hour < STRIP.to);
  const vars: Custom = { "--day-now0": String(percentAt(restHour, STRIP.from, STRIP.to)), "--day-sign": dir === "rtl" ? "-1" : "1", "--day-strip-min": String(STRIP.from * 60), "--day-strip-len": String((STRIP.to - STRIP.from) * 60) };

  return (
    <figure data-day-phone="" data-fit="" lang={locale} dir={dir} style={vars} className="grid justify-items-center gap-3">
      <div aria-hidden="true" inert data-day-glass="" className="grid w-full max-w-72 gap-4 rounded-card bg-panel p-4 inset-ring-[1.5px] inset-ring-edge">
        <div className="flex items-center justify-between gap-2 text-sm text-ink-3">
          <span className="flex min-w-0 items-center gap-2">
            <span className="min-w-0 truncate">{t("site")}</span>
            <span className="flex-none rounded-ctl px-1.5 py-0.5 text-xs font-semibold tracking-wide text-ink-2 uppercase inset-ring-[1.5px] inset-ring-edge">{t("demo")}</span>
          </span>
          <span data-day-clock="" dir="ltr" className="flex-none font-semibold text-ink tabular-nums">
            <span data-day-clock-text="">{clockText(REST.minute)}</span>
          </span>
        </div>
        <div data-day-levels="" className="grid">
          {STEPS.map((step) => (
            <Layer key={step.level} step={step} live={step.level === REST.level} />
          ))}
        </div>
        <TimeSpine
          orientation="h"
          from={STRIP.from}
          to={STRIP.to}
          cells={cells}
          now={restHour}
          ban={ban}
          surface="field"
          dir={dir}
          aria={t("caption")}
          waypoints={[{ at: restHour, title: spine("now") }]}
          slotLabel={false}
          // a picture that is scaled and faded by the scroll is no partner for the shared view-transition of the worker's spine
          transitionName={null}
        />
        <div className={`${ACTION_STOP} pointer-events-none`}>
          <Pictogram name="cross" className="size-5" />
          <span>{nav("unwell")}</span>
        </div>
      </div>
      <figcaption data-contrast="body" data-contrast-name="day-phone-caption" className="max-w-72 text-center text-sm text-ink-2">
        {t("caption")}
      </figcaption>
    </figure>
  );
}
