"use client";

import { Menu } from "lucide-react";
import type { ReactNode } from "react";

export function MobileNavigation({ children }: { children: ReactNode }) {
  return (
    <details
      className="kw-nav-mobile"
      onClick={(event) => {
        if (event.target instanceof Element && event.target.closest("a")) {
          event.currentTarget.open = false;
        }
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          event.currentTarget.open = false;
          event.currentTarget.querySelector("summary")?.focus();
        }
      }}
    >
      <summary aria-label="Navigation menu">
        <Menu size={20} />
      </summary>
      {children}
    </details>
  );
}
