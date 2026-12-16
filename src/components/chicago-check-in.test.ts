import { describe, expect, it } from "vitest";
import { isOutsideSunday } from "./chicago-check-in";

// Chicago is UTC-6 in December (CST) and UTC-5 in summer (CDT).
describe("isOutsideSunday", () => {
  it("is false for any moment that is Sunday in Chicago", () => {
    expect(isOutsideSunday(new Date("2026-12-20T06:00:00Z"))).toBe(false); // Sun 12:00 AM CST
    expect(isOutsideSunday(new Date("2026-12-20T16:00:00Z"))).toBe(false); // Sun 10:00 AM CST
    expect(isOutsideSunday(new Date("2026-12-21T05:59:00Z"))).toBe(false); // Sun 11:59 PM CST, already Monday in UTC
  });

  it("is true once Chicago's Sunday ends, whatever the device's zone", () => {
    expect(isOutsideSunday(new Date("2026-12-21T06:00:00Z"))).toBe(true); // Mon 12:00 AM CST
    expect(isOutsideSunday(new Date("2026-12-19T23:59:00Z"))).toBe(true); // Sat evening
    expect(isOutsideSunday(new Date("2026-12-16T18:00:00Z"))).toBe(true); // Wednesday
  });

  it("respects daylight saving time", () => {
    expect(isOutsideSunday(new Date("2026-07-05T04:59:00Z"))).toBe(true); // Sat 11:59 PM CDT
    expect(isOutsideSunday(new Date("2026-07-05T05:00:00Z"))).toBe(false); // Sun 12:00 AM CDT
  });
});
