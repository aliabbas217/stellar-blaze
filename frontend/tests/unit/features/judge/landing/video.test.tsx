import { readFileSync } from "node:fs";
import path from "node:path";
import { fireEvent, screen } from "@testing-library/react";
import { LandingVideo } from "@/features/judge/landing/LandingVideo";
import { LANDING_YOUTUBE_ID, parseYoutubeId, youtubeEmbedSrc } from "@/features/judge/landing/video-config";
import { VideoEmbed } from "@/features/judge/landing/VideoEmbed";
import urMessages from "../../../../../messages/ur.json";
import { renderWithIntl } from "../../../../utils/intl";

/*
 * The landing's video (redesign S8): one config, a placeholder while there is no video, a click-to-load player when there is. The id here is a
 * throwaway test id and is passed as a prop: the committed config is never changed by a test (and no id is committed by this slice).
 */

const ID = "jNQXAC9IVRw";
const root = path.resolve(import.meta.dirname, "../../../../..");

describe("video-config: the id is validated strictly", () => {
  it.each([ID, "abcdefghijk", "A_b-C_d-E_f", "00000000000"])("accepts %s", (id) => {
    expect(parseYoutubeId(id)).toBe(id);
  });

  it.each([
    ["null", null],
    ["undefined", undefined],
    ["a number", 12345678901],
    ["an empty string", ""],
    ["10 characters", "jNQXAC9IVR"],
    ["12 characters", "jNQXAC9IVRwX"],
    ["a space", "jNQXAC9 IVw"],
    ["a slash", "jNQXAC9/IVw"],
    ["a dot", "jNQXAC9.IVw"],
    ["a trailing newline", `${ID}\n`],
    ["a leading space", ` ${ID.slice(0, 10)}`],
    ["a URL", "https://youtu.be/jNQXAC9IVRw"],
    ["an injection", `${ID.slice(0, 5)}"onload=x`],
    ["a non-Latin letter", "jNQXAC9IVRé"],
  ])("rejects %s", (_name, value) => {
    expect(parseYoutubeId(value)).toBeNull();
  });

  it("the exported id is the validated value of the one config file, and the embed URL is the privacy-enhanced one with captions and no related videos", () => {
    const file = JSON.parse(readFileSync(path.join(root, "src/features/judge/landing/landing-video.json"), "utf8")) as { youtubeId: unknown };
    expect(Object.keys(file)).toEqual(["youtubeId"]);
    expect(LANDING_YOUTUBE_ID).toBe(parseYoutubeId(file.youtubeId));
    expect(youtubeEmbedSrc(ID)).toBe(`https://www.youtube-nocookie.com/embed/${ID}?autoplay=1&rel=0&cc_load_policy=1`);
  });
});

/** Every attribute of the markup that could make the browser fetch something: none may name YouTube before Play. */
function requestsOf(container: HTMLElement): string[] {
  return [...container.querySelectorAll("[src], [href], [srcset], [poster], [data]")].flatMap((el) => ["src", "href", "srcset", "poster", "data"].map((name) => el.getAttribute(name) ?? "")).filter((value) => value !== "");
}

describe("LandingVideo with no video", () => {
  it.each([
    ["null", null],
    ["the default (the committed config, no id)", undefined],
    ["a short id", "abc"],
    ["an id that is not an id", "not a youtube id"],
    ["an id with a character that is not allowed", "jNQXAC9IV!w"],
  ])("%s: a 16:9 panel with the sentence, no button, no iframe, nothing from a third party", (_name, id) => {
    const { container } = renderWithIntl(id === undefined ? <LandingVideo /> : <LandingVideo youtubeId={id} />);
    // `undefined` reads the committed config: this guard holds while it has no id, and a set id is covered by the tests below
    if (id === undefined && LANDING_YOUTUBE_ID !== null) return;
    expect(container.querySelector("iframe")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("link")).toBeNull();
    expect(container.querySelector("img, video, picture, object, embed")).toBeNull();
    expect(requestsOf(container)).toEqual([]);
    const panel = container.querySelector("[data-video-panel]") as HTMLElement;
    expect(panel).toHaveAttribute("data-video-panel", "soon");
    expect(panel.className).toMatch(/aspect-\[16\/9\]/);
    expect(panel).toHaveTextContent("Our 3-minute video arrives here on 19 November.");
  });

  it("says it in the page's language (Urdu), from the catalogue", () => {
    const { container } = renderWithIntl(<LandingVideo youtubeId={null} />, { locale: "ur", messages: urMessages });
    expect(container).toHaveTextContent(urMessages.judge.landing.video.soon);
  });
});

describe("LandingVideo with a video: the click-to-load player", () => {
  it("before Play: our own poster and a real button of 44 px or more, and NOTHING requested from YouTube (no iframe, no thumbnail)", () => {
    const { container } = renderWithIntl(<LandingVideo youtubeId={ID} />);
    const button = screen.getByRole("button", { name: "Play the video" });
    expect(button.tagName).toBe("BUTTON");
    expect(button).toHaveAttribute("type", "button");
    expect(button.className).toMatch(/min-h-\(--target-field\)/); // 52 px: never below the 44 px target
    expect(container.querySelector("iframe")).toBeNull();
    expect(container.querySelector("img, video, picture")).toBeNull();
    expect(requestsOf(container).filter((value) => /youtube|ytimg|google/i.test(value))).toEqual([]);
    expect(container.innerHTML).not.toMatch(/ytimg|youtube-nocookie|youtube\.com/);
    expect(container.querySelector("[data-video-panel]")).toHaveAttribute("data-video-panel", "poster");
    // the poster has its title as text and the line that says nothing is loaded yet
    expect(container).toHaveTextContent("The 3-minute video");
    expect(container).toHaveTextContent("Nothing is loaded from YouTube until you press Play.");
  });

  it("on Play: the panel becomes the nocookie iframe at the same 16:9 box, with the exact src, a title, captions on, and focus moves into it", () => {
    const { container } = renderWithIntl(<LandingVideo youtubeId={ID} />);
    const box = container.querySelector("[data-video-panel]") as HTMLElement;
    const before = box.className;
    fireEvent.click(screen.getByRole("button", { name: "Play the video" }));
    const frame = container.querySelector("iframe") as HTMLIFrameElement;
    expect(frame).not.toBeNull();
    expect(frame.getAttribute("src")).toBe(`https://www.youtube-nocookie.com/embed/${ID}?autoplay=1&rel=0&cc_load_policy=1`);
    expect(frame.getAttribute("src")).toContain("cc_load_policy=1");
    expect(frame).toHaveAttribute("title", "The 3-minute video");
    expect(frame).toHaveAttribute("allow", "autoplay; encrypted-media; picture-in-picture; fullscreen");
    expect(frame).toHaveAttribute("allowfullscreen");
    expect(frame).toHaveAttribute("referrerpolicy", "strict-origin-when-cross-origin");
    expect(document.activeElement).toBe(frame);
    // the same box: the container is the one element, its class list unchanged, so nothing around it moves
    expect((container.querySelector("[data-video-panel]") as HTMLElement).className).toBe(before);
    expect(box).toHaveAttribute("data-video-panel", "playing");
    expect(screen.queryByRole("button", { name: "Play the video" })).toBeNull();
    expect(container.querySelectorAll("iframe")).toHaveLength(1);
  });

  it("the press is the only thing that creates the frame: rendering and focusing the button do not", () => {
    const { container } = renderWithIntl(<LandingVideo youtubeId={ID} />);
    screen.getByRole("button", { name: "Play the video" }).focus();
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Play the video" }));
    expect(container.querySelector("iframe")).toBeNull();
  });

  it("VideoEmbed itself refuses an id that is not a YouTube id (renders nothing), whatever calls it", () => {
    const { container } = renderWithIntl(<VideoEmbed youtubeId="x&y=z" title="t" playLabel="p" notLoaded="n" />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("the video block carries no script of its own beyond the one press handler", () => {
  it("has no scroll listener, observer or timer, and no autoplay on load", () => {
    const source = ["VideoEmbed.tsx", "LandingVideo.tsx", "WaysIn.tsx", "LandingChapters.tsx", "LandingView.tsx"].map((file) => readFileSync(path.join(root, "src/features/judge/landing", file), "utf8")).join("\n");
    expect(source).not.toMatch(/addEventListener|onScroll|IntersectionObserver|ResizeObserver|setTimeout|setInterval|requestAnimationFrame|scrollIntoView|scrollTo\(/);
    // autoplay=1 appears in exactly one place, the URL built for the iframe that a press creates
    expect(readFileSync(path.join(root, "src/features/judge/landing/video-config.ts"), "utf8").match(/\?autoplay=1/g)).toHaveLength(1);
    expect(source).not.toMatch(/\?autoplay=1|\bautoPlay\b/);
  });
});
