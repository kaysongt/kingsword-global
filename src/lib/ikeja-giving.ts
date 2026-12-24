// Naira accounts from the Ikeja giving page. Domiciliary currencies corrected
// by the ministry on 24 December 2026. Keep account numbers as strings.
export const IKEJA_BANK = {
  bank: "GTBank (GTCO)",
  payee: "KINGSWORD MINISTRIES INTERNATIONAL",
  local: [
    { purpose: "Tithes & Offerings", value: "0009617383" },
    {
      purpose: "Ongoing / Recurring / Weekly Projects & Campaigns",
      note: "Outdoor Publicity Campaign, School Fees",
      value: "0009617390",
    },
    {
      purpose: "Benevolence / Community Rescue Mission (CRM)",
      note: "CRM Food Programme, CRM Medical Programme",
      value: "0009617431",
    },
    {
      purpose: "Special Projects",
      note: "General Church Projects, End Year/New Year Asset Seed, Homecoming Festival, Crossover Service",
      value: "0009617390",
    },
    {
      purpose: "Missions / Crusades / DOP Tours",
      note: "Ikorodu Outreach, DoP Office Tour, Crusades and Outreaches",
      value: "0009617462",
    },
  ],
  international: [
    { purpose: "US dollars (USD)", value: "0009617503" },
    { purpose: "British pounds (GBP)", value: "0009617510" },
    { purpose: "Euros (EUR)", value: "0009617527" },
    { purpose: "SWIFT code", value: "GTBINGLA" },
  ],
} as const;
