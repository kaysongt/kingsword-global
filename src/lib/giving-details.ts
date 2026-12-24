import { IKEJA_BANK } from "./ikeja-giving";

export type GivingEntry = { purpose: string; note?: string; value: string };

export type GivingContent = {
  ministry: string;
  title: string;
  payee?: { bank: string; name: string };
  instruction: string;
  sections: readonly { heading: string; entries: readonly GivingEntry[] }[];
};

export const IKEJA_GIVING = {
  ministry: "KingsWord Ikeja",
  title: "Bank details",
  payee: { bank: IKEJA_BANK.bank, name: IKEJA_BANK.payee },
  instruction: "Check that the account name matches before you transfer.",
  sections: [
    { heading: "Naira accounts", entries: IKEJA_BANK.local },
    { heading: "Domiciliary accounts", entries: IKEJA_BANK.international },
  ],
} as const satisfies GivingContent;

// The ministry's 24 December 2026 instructions list the same GTBank USD
// account for both purposes. Keep each set of instructions independently editable.
export const GLOBAL_MISSIONS = {
  ministry: "KingsWord Global",
  title: "Global Missions",
  instruction: "Check the recipient in your bank or payment app before sending your gift.",
  sections: [
    {
      heading: "Nigeria · GTBank",
      entries: [
        { purpose: "Naira (NGN)", value: "0247400903" },
        { purpose: "US dollars (USD)", value: "0009617503" },
      ],
    },
    {
      heading: "United Kingdom · Barclays Bank",
      entries: [
        { purpose: "Pounds (GBP)", value: "73633942" },
        { purpose: "Sort code", value: "20-62-69" },
      ],
    },
    {
      heading: "Canada · RBC Royal Bank",
      entries: [
        { purpose: "Canadian dollars (CAD)", value: "1014430" },
        { purpose: "Transit number", value: "02319" },
        { purpose: "Institution number", value: "003" },
        { purpose: "E-Transfer", value: "admin@kingsword.ca" },
      ],
    },
    {
      heading: "United States & other countries",
      entries: [
        { purpose: "PayPal", value: "onlinefunds@kingsword.org" },
        { purpose: "Zelle", value: "kingswordprp@gmail.com" },
      ],
    },
  ],
} as const satisfies GivingContent;
