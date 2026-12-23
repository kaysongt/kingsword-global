import type { ReactNode } from "react";
import type { ChurchLocation } from "@/lib/locations";
import { IKEJA_GIVING } from "@/lib/giving-details";
import { GivingDetails } from "./giving-details";

export function ChurchGiving({ location, className, children, newTab }: {
  location: ChurchLocation;
  className?: string;
  children: ReactNode;
  newTab?: boolean;
}) {
  if (location.bankTransfer === "ikeja") {
    return <GivingDetails content={IKEJA_GIVING} className={className}>{children}</GivingDetails>;
  }
  if (!location.giveUrl) return null;
  return (
    <a className={className} href={location.giveUrl}
      target={newTab ? "_blank" : undefined} rel={newTab ? "noopener noreferrer" : undefined}>
      {children}
    </a>
  );
}
