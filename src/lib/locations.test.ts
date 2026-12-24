import { describe, expect, it } from "vitest";
import { DIRECTORY_LOCATIONS } from "@/lib/location-directory";
import { GLOBAL_MISSIONS, IKEJA_GIVING } from "@/lib/giving-details";
import { IKEJA_BANK } from "@/lib/ikeja-giving";
import { LOCATIONS, NETWORK, hasGiving, localHref, locationByHost, locationBySlug, locationHref, mapHref, phoneHref } from "@/lib/locations";

describe("location routing", () => {
  it("lists Ikeja and Lekki once each and keeps countries out of the city picker", () => {
    const cities = [...LOCATIONS, ...DIRECTORY_LOCATIONS];
    const slugs = cities.map(({ slug }) => slug);
    expect(new Set(slugs).size).toBe(slugs.length);
    expect(slugs).toEqual(expect.arrayContaining(["ikeja", "lekki", "port-harcourt", "abuja", "agodi", "apete"]));
    for (const removed of ["vancouver", "lagos", "nigeria", "moro", "ibadan"]) {
      expect(slugs).not.toContain(removed);
      expect(cities.map(({ name }) => name.toLowerCase())).not.toContain(removed);
    }
    expect(locationBySlug("ikeja")?.congregations[0].address).toContain("Oregun");
    expect(DIRECTORY_LOCATIONS.find(({ slug }) => slug === "lekki")?.address).toContain("Oniru-Lekki");
  });

  it("lists the two Ibadan churches under their own names and preserves the old Agodi route", () => {
    const ibadan = DIRECTORY_LOCATIONS.filter(item => item.area.includes("Ibadan"));
    expect(ibadan.map(item => item.name).sort()).toEqual(["Agodi", "Apete"]);
    expect(ibadan.find(item => item.slug === "agodi")).toMatchObject({
      church: "KingsWord Agodi", legacySlug: "ibadan", address: expect.stringContaining("Alice Place"),
    });
    expect(ibadan.find(item => item.slug === "apete")?.address).toContain("Trapezium Building");
  });

  it("lists only KingsWord churches in the directory and the globe", () => {
    const churches = DIRECTORY_LOCATIONS.map(item => item.church);
    expect(new Set(churches).size).toBe(churches.length);
    for (const church of churches) expect(church).toMatch(/^KingsWord /);
    expect(locationBySlug("london")?.congregations[0].address).toContain("Eastmoor Street");
  });

  it("routes Awoyaya visitors to the Treasure Mall address", () => {
    const awoyaya = DIRECTORY_LOCATIONS.find(item => item.slug === "awoyaya")!;
    const address = "Treasure Mall, Km 33, Lekki–Epe Expressway, Close to Nipco, Abijo, Ibeju-Lekki, Lagos, Nigeria.";
    expect(awoyaya.address).toBe(address);
    expect(new URL(mapHref(awoyaya.address!)).searchParams.get("query")).toBe(address);
  });

  it.each(LOCATIONS)("resolves $name by its exact host", (location) => {
    expect(locationByHost(location.domain)).toBe(location);
    expect(locationByHost(`WWW.${location.domain.toUpperCase()}:3000`)).toBe(location);
    expect(locationByHost(`${location.domain}.`)).toBe(location);
  });

  it.each(["localhost:3000", "kingsword.org", "preview.vercel.app", "chicago.kingsword.org.evil.test", "evilchicago.kingsword.org", "chicago.kingsword.org,calgary.kingsword.org", "https://chicago.kingsword.org", "chicago.kingsword.org@evil.test"])("does not select a location for %s", (host) => {
    expect(locationByHost(host)).toBeUndefined();
  });

  it("uses internal city paths and resolves local navigation from the current context", () => {
    const london = locationBySlug("london")!;
    expect(locationHref(london)).toBe("/locations/london");
    for (const item of [...LOCATIONS, ...DIRECTORY_LOCATIONS]) {
      expect(locationHref(item)).toBe(`/locations/${item.slug}`);
    }
    expect(localHref({ location: london, basePath: "/locations/london", customDomain: false }, "contact")).toBe("/locations/london/contact");
    expect(localHref({ location: london, basePath: "", customDomain: true }, "contact")).toBe("/contact");
    expect(locationBySlug("missing")).toBeUndefined();
  });

  it("shows only active local giving methods and keeps external destinations distinct", () => {
    expect(NETWORK).not.toHaveProperty("giveUrl");
    const giving = Object.fromEntries(LOCATIONS.map(({ slug, giveUrl }) => [slug, giveUrl]));
    expect(giving).toMatchObject({
      chicago: expect.stringMatching(/^https:\/\/checkout\.square\.site\/merchant\/Y1YR8C3GQD9HJ\//),
      calgary: "https://kingswordcalgary.churchcenter.com/giving",
      dallas: "https://subsplash.com/u/kingsworddallas/give",
      ikeja: undefined,
      london: "https://donate.stripe.com/8x2aEW89dbSM0z18RX7kc00",
      "port-harcourt": undefined,
    });
    expect(LOCATIONS.filter(hasGiving).map(item => item.slug).sort()).toEqual(["calgary", "chicago", "dallas", "ikeja", "london"]);
    expect(locationBySlug("ikeja")?.bankTransfer).toBe("ikeja");
    expect(locationBySlug("port-harcourt")?.watchUrl).toContain("mixlr.com/kingswordphservice");
    const targets = Object.values(giving).filter(Boolean);
    expect(new Set(targets).size).toBe(targets.length);
  });

  it("groups the Global Missions instructions by country and keeps leading zeros", () => {
    const missions = Object.fromEntries(GLOBAL_MISSIONS.sections.map(({ heading, entries }) => [
      heading, Object.fromEntries(entries.map(({ purpose, value }) => [purpose, value])),
    ]));
    expect(missions).toEqual({
      "Nigeria · GTBank": { "Naira (NGN)": "0247400903", "US dollars (USD)": "0009617503" },
      "United Kingdom · Barclays Bank": { "Pounds (GBP)": "73633942", "Sort code": "20-62-69" },
      "Canada · RBC Royal Bank": {
        "Canadian dollars (CAD)": "1014430",
        "Transit number": "02319",
        "Institution number": "003",
        "E-Transfer": "admin@kingsword.ca",
      },
      "United States & other countries": { PayPal: "onlinefunds@kingsword.org", Zelle: "kingswordprp@gmail.com" },
    });
  });

  it("shares only the designated USD account between Ikeja and Global Missions", () => {
    const ikeja = IKEJA_GIVING.sections.flatMap(section => [...section.entries]);
    const global = GLOBAL_MISSIONS.sections.flatMap(section => [...section.entries]);
    const shared = global.flatMap(entry => ikeja
      .filter(local => local.value === entry.value)
      .map(local => [entry.purpose, local.purpose, entry.value]));
    expect(shared).toEqual([["US dollars (USD)", "US dollars (USD)", "0009617503"]]);
  });

  it("preserves Ikeja’s published transfers, including leading zeros and the shared projects account", () => {
    expect(IKEJA_BANK.payee).toBe("KINGSWORD MINISTRIES INTERNATIONAL");
    const entries = [...IKEJA_BANK.local, ...IKEJA_BANK.international];
    expect(Object.fromEntries(entries.map(({ purpose, value }) => [purpose, value]))).toEqual({
      "Tithes & Offerings": "0009617383",
      "Ongoing / Recurring / Weekly Projects & Campaigns": "0009617390",
      "Benevolence / Community Rescue Mission (CRM)": "0009617431",
      "Special Projects": "0009617390",
      "Missions / Crusades / DOP Tours": "0009617462",
      "US dollars (USD)": "0009617503",
      "British pounds (GBP)": "0009617510",
      "Euros (EUR)": "0009617527",
      "SWIFT code": "GTBINGLA",
    });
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
