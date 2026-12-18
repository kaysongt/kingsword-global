import { describe, expect, it } from "vitest";
import { DIRECTORY_LOCATIONS } from "@/lib/location-directory";
import { LOCATIONS, NETWORK, localHref, locationByHost, locationBySlug, locationHref, mapHref, phoneHref } from "@/lib/locations";

describe("location routing", () => {
  it("lists Ikeja and Lekki once each and keeps countries out of the city picker", () => {
    const cities = [...LOCATIONS, ...DIRECTORY_LOCATIONS];
    const slugs = cities.map(({ slug }) => slug);
    expect(new Set(slugs).size).toBe(slugs.length);
    expect(slugs).toEqual(expect.arrayContaining(["ikeja", "lekki", "port-harcourt", "abuja", "ibadan"]));
    for (const removed of ["vancouver", "lagos", "nigeria"]) {
      expect(slugs).not.toContain(removed);
      expect(cities.map(({ name }) => name.toLowerCase())).not.toContain(removed);
    }
    expect(locationBySlug("ikeja")?.congregations[0].address).toContain("Oregun");
    expect(DIRECTORY_LOCATIONS.find(({ slug }) => slug === "lekki")?.address).toContain("Oniru-Lekki");
  });

  it.each(LOCATIONS)("resolves $name by its exact host", (location) => {
    expect(locationByHost(location.domain)).toBe(location);
    expect(locationByHost(`WWW.${location.domain.toUpperCase()}:3000`)).toBe(location);
    expect(locationByHost(`${location.domain}.`)).toBe(location);
  });

  it.each(["localhost:3000", "kingsword.org", "preview.vercel.app", "chicago.kingsword.org.evil.test", "evilchicago.kingsword.org", "chicago.kingsword.org,calgary.kingsword.org", "https://chicago.kingsword.org", "chicago.kingsword.org@evil.test"])("does not select a location for %s", (host) => {
    expect(locationByHost(host)).toBeUndefined();
  });

  it("keeps a preview in the selected location and uses the requested domains in production", () => {
    const london = locationBySlug("london")!;
    expect(locationHref(london)).toBe("/locations/london");
    expect(locationHref(london, true)).toBe("https://londonkingsword.org");
    expect(localHref({ location: london, basePath: "/locations/london", customDomain: false }, "contact")).toBe("/locations/london/contact");
    expect(localHref({ location: london, basePath: "", customDomain: true }, "contact")).toBe("/contact");
    expect(locationBySlug("missing")).toBeUndefined();
  });

  it("keeps the worldwide fund and the six church giving destinations distinct", () => {
    expect(NETWORK.giveUrl).toBe("https://www.kingsword.org/give");
    const giving = Object.fromEntries(LOCATIONS.map(({ slug, giveUrl }) => [slug, giveUrl]));
    expect(giving).toMatchObject({
      chicago: expect.stringMatching(/^https:\/\/checkout\.square\.site\/merchant\/Y1YR8C3GQD9HJ\//),
      calgary: "https://kingswordcalgary.churchcenter.com/giving",
      dallas: "https://kingsworddallas.org/give/",
      ikeja: "https://www.kingswordikeja.org/give",
      london: "https://kingswordlondon.org/give/",
      "port-harcourt": "https://cuepay.link/kingswordph/",
    });
    const targets = [NETWORK.giveUrl, ...Object.values(giving).filter(Boolean)];
    expect(new Set(targets).size).toBe(targets.length);
  });

  it("does not send other congregations' donations to Chicago", () => {
    const chicagoGiving = locationBySlug("chicago")!.giveUrl;
    for (const location of LOCATIONS.filter((item) => item.slug !== "chicago")) {
      expect(location.giveUrl).not.toBe(chicagoGiving);
    }
  });

  it("preserves international calling codes and safely encodes map addresses", () => {
    expect(phoneHref("+44 20 3026 0745")).toBe("tel:+442030260745");
    expect(new URL(mapHref("107–115 Eastmoor Street & Charlton")).searchParams.get("query")).toBe("107–115 Eastmoor Street & Charlton");
  });
});
