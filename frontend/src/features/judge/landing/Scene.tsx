import type { CSSProperties, ReactNode } from "react";
import { CLAIMS_ENGLISH } from "@/i18n/claims-english";
import { STAGE_IN } from "./chapter-classes";

/*
 * One slide of the landing's deck (redesign S9): a wrapper that is a section of the story, a stage that pins while the slide plays, and the
 * stage's content. Nested boxes, the same markup in every state; src/styles/landing-scenes.css is the whole effect:
 *
 *   <section id data-scene>        the wrapper: tall, with the scroll timeline (the id is the anchor the hero's actions land on)
 *     <i data-snap>                zero-size, aria-hidden rest points of the slide (scroll-snap, gated): one at the pinned start, more if the slide has rests
 *     <div data-stage>             the stage: `position: sticky`, one screen, opaque, slides over the slide before it
 *       <div data-stage-in>        what steps back in 3D when the next slide covers it: the slide header and the slide's own content
 *         <div data-slide-header>  "01 / 07" and its ticks
 *         <div data-scene-copy>    the left column: eyebrow, heading, words, link
 *         <div data-scene-picture> the FRAME on the right: one size on every slide; what is in it is centred and scaled to fit (data-fit)
 *
 * Outside the gate (a phone, a narrow window, reduced motion, an old browser) the wrapper and the stage are plain blocks and the stage's content is
 * the page's ordinary two-column chapter, so deleting the stylesheet and its import leaves today's page. The slide header is a picture of where
 * you are, `aria-hidden`, hidden until the gate turns it on; the rest points are `display: none` until then. Nothing here is a control.
 * A story slide is a `lang="en" dir="ltr"` claims block (decision D2: the chapters are Tier 2); the hero and the ways in are Tier 1 and are not.
 */

type Custom = CSSProperties & Record<`--${string}`, string | number>;

const two = (n: number): string => String(n).padStart(2, "0");

function SlideHeader({ n, total }: { readonly n: number; readonly total: number }) {
  return (
    <div data-slide-header="" aria-hidden="true" className="hidden">
      <b>{two(n)}</b>
      <span>/ {two(total)}</span>
      <span data-slide-ticks="">
        {Array.from({ length: total }, (_, i) => (
          <i key={i} {...(i + 1 === n ? { "data-current": "" } : {})} />
        ))}
      </span>
    </div>
  );
}

export interface SceneProps {
  /** The anchor and the slide's name: `hero`, `morning`, `plan`, ... */
  readonly id: string;
  /** The id of the heading inside (the section is labelled by it). */
  readonly titleId: string;
  /** Its place in the deck, 1 to `total`. */
  readonly n: number;
  readonly total: number;
  /** An English claims block (the four story slides): `lang="en" dir="ltr"`. */
  readonly claims?: boolean;
  /** Marks a story slide (`data-landing-story`); the hero and the ways in are not. */
  readonly story?: boolean;
  /** How many rest points the slide has in its pinned stretch: 1 for most, 4 for the morning. */
  readonly rests?: number;
  /** Extra classes on the content (the hero adds its own padding to the plain page). */
  readonly className?: string;
  /** Extra classes on the section (the hero's rule under it in the plain page). */
  readonly sectionClassName?: string;
  /** Extra data attributes on the section (the hero's `data-landing-hero`). */
  readonly attrs?: Readonly<Record<`data-${string}`, string>>;
  readonly children: ReactNode;
}

export function Scene({ id, titleId, n, total, claims = true, story = claims, rests = 1, className = "", sectionClassName = "", attrs = {}, children }: SceneProps) {
  return (
    <section
      id={id}
      aria-labelledby={titleId}
      data-scene={id}
      {...attrs}
      {...(story ? { "data-landing-story": "" } : {})}
      {...(claims ? { ...CLAIMS_ENGLISH, "data-claims-english": "" } : {})}
      className={`scene scroll-mt-4 ${sectionClassName}`}
    >
      {Array.from({ length: rests }, (_, k) => (
        <i key={k} data-snap="" aria-hidden="true" style={{ "--rest": k } as Custom} className="hidden" />
      ))}
      <div data-stage="" className="stage">
        <div data-stage-in="" className={`${STAGE_IN} ${className}`}>
          <SlideHeader n={n} total={total} />
          {children}
        </div>
      </div>
    </section>
  );
}
