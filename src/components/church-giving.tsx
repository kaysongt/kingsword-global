import type { ReactNode } from "react";
import type { ChurchLocation } from "@/lib/locations";
import { IkejaBankDetails } from "./ikeja-bank-details";

export function ChurchGiving({ location, className, children, newTab }: {
  location: ChurchLocation;
  className?: string;
  children: ReactNode;
  newTab?: boolean;
}) {
  if (location.bankTransfer === "ikeja") {
    return <IkejaBankDetails className={className}>{children}</IkejaBankDetails>;
  }
  if (!location.giveUrl) return null;
  return (
    <a className={className} href={location.giveUrl}
      target={newTab ? "_blank" : undefined} rel={newTab ? "noopener noreferrer" : undefined}>
      {children}
    </a>
  );
}
