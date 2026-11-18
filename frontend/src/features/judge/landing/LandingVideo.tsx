import { useTranslations } from "next-intl";
import { LANDING_YOUTUBE_ID, parseYoutubeId } from "./video-config";
import { VideoEmbed } from "./VideoEmbed";

/*
 * The landing's video block, the server half (redesign S8). It reads the one config (landing-video.json, through video-config.ts) and picks:
 *   - no valid id (today): a 16:9 panel in our own tokens with one sentence, no button and nothing from a third party;
 *   - an id: the click-to-load player (VideoEmbed.tsx, the only client code of the slice).
 * `youtubeId` is a prop for the tests only (the page passes nothing); anything that is not a YouTube id counts as no video.
 */
export function LandingVideo({ youtubeId = LANDING_YOUTUBE_ID }: { readonly youtubeId?: string | null }) {
  const t = useTranslations("judge.landing.video");
  const id = parseYoutubeId(youtubeId);
  if (id !== null) return <VideoEmbed youtubeId={id} title={t("title")} playLabel={t("play")} notLoaded={t("notLoaded")} />;
  return (
    <div data-video-embed="" className="grid gap-3">
      <div data-video-panel="soon" className="grid aspect-[16/9] w-full place-content-center rounded-card bg-panel p-6 text-center inset-ring-[1.5px] inset-ring-edge">
        <p className="max-w-[28ch] text-lg text-balance text-ink-2">{t("soon")}</p>
      </div>
    </div>
  );
}
