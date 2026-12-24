import { existsSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { LOCATION_MEDIA } from "@/lib/location-media";
import { LOCATIONS } from "@/lib/locations";

describe("local church page media", () => {
  it.each(LOCATIONS)("has a welcome photo and valid gallery sources for $name", (church) => {
    const media = LOCATION_MEDIA[church.slug];
    expect(media.photos.length).toBeGreaterThan(0);
    const album = media.gallery ?? media.photos;
    expect(new Set(album.map(image => image.src)).size).toBe(album.length);
    for (const photo of album) {
      expect(photo.src).toMatch(/^\/media\//);
      expect(existsSync(join("public", photo.src))).toBe(true);
    }
    if (media.liveServiceLabel) expect(church.watchUrl).toMatch(/^https:\/\//);
  });

  it("separates the Port Harcourt album and live audio from the globe preview and recordings", () => {
    const media = LOCATION_MEDIA["port-harcourt"];
    expect(media.liveServiceLabel).toBe("Join a LIVE Service");
    expect(LOCATIONS.find(item => item.slug === "port-harcourt")?.watchUrl).toBe("https://mixlr.com/kingswordphservice");
    expect(media.gallery).toEqual(expect.arrayContaining(media.photos));
    expect(media.gallery?.filter(photo => photo.src.startsWith("/media/port-harcourt/"))).toHaveLength(6);
    expect(media.photos).toHaveLength(2);
  });

  it("sends Port Harcourt sermon listeners to the church podcast", () => {
    const media = LOCATION_MEDIA["port-harcourt"];
    expect(media.watchTitle).toBe("Listen to a Sermon");
    expect(media.watchIntro).toBe("Faith comes by hearing! - STAY FRESH");
    expect(media.audioSermon).toEqual({
      url: "https://open.spotify.com/show/2NKyEqU4kgu1RP9OCrphPG",
      reference: "Ecc. 9:8",
      verse: "Let your garment always be white, and let your head lack no oil",
    });
  });
});
