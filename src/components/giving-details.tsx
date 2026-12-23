"use client";

import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Check, Copy, X } from "lucide-react";
import type { GivingContent, GivingEntry } from "@/lib/giving-details";
import "./giving-details.css";

function BankRow({ entry }: { entry: GivingEntry }) {
  const { purpose, note, value } = entry;
  const [status, setStatus] = useState<"idle" | "copied" | "manual">("idle");
  const number = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (status === "idle") return;
    const timer = setTimeout(() => setStatus("idle"), status === "copied" ? 2500 : 8000);
    return () => clearTimeout(timer);
  }, [status]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setStatus("copied");
    } catch {
      if (number.current) window.getSelection()?.selectAllChildren(number.current);
      setStatus("manual");
    }
  }

  return (
    <li>
      <div>
        <strong>{purpose}</strong>
        {note && <p>{note}</p>}
      </div>
      <div className="kw-bank-value">
        <span ref={number} dir="ltr">{status === "manual" ? value : value.replace(/^(\d{3})(\d{3})(\d{4})$/, "$1 $2 $3")}</span>
        <button type="button" aria-label={`Copy ${purpose}`} onClick={copy} data-copied={status === "copied"}>
          {status === "copied" ? <Check size={18} /> : <Copy size={17} />}
        </button>
      </div>
      <small role="status">
        {status === "copied" && "Copied"}
        {status === "manual" && "Select the text and copy it manually."}
      </small>
    </li>
  );
}

function BankDialog({ content, onClose }: { content: GivingContent; onClose: () => void }) {
  const modal = useRef<HTMLDialogElement>(null);
  const title = useId();
  useEffect(() => {
    modal.current?.showModal();
  }, []);
  return (
    <dialog ref={modal} aria-labelledby={title} className="kw-bank" onClose={onClose}
      onClick={event => {
        if (event.target === event.currentTarget) event.currentTarget.close();
      }}>
      <div className="kw-bank-heading">
        <div>
          <p>{content.ministry}</p>
          <h2 id={title}>{content.title}</h2>
        </div>
        <button type="button" aria-label={`Close ${content.title.toLowerCase()}`} onClick={() => modal.current?.close()}>
          <X size={22} />
        </button>
      </div>
      <div className="kw-bank-body">
        {content.payee && (
          <div className="kw-bank-payee">
            <p>{content.payee.bank} · Account name</p>
            <strong>{content.payee.name}</strong>
          </div>
        )}
        <p>{content.instruction}</p>
        {content.sections.map(({ heading, entries }) => (
          <section key={heading}>
            <h3>{heading}</h3>
            <ul>{entries.map(entry => <BankRow key={entry.purpose} entry={entry} />)}</ul>
          </section>
        ))}
      </div>
    </dialog>
  );
}

export function GivingDetails({ children, className, content }: {
  children: ReactNode;
  className?: string;
  content: GivingContent;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className={className} aria-haspopup="dialog"
        onClick={({ currentTarget }) => {
          // Restore focus to a visible control after a mobile menu is dismissed.
          const menu = currentTarget.closest("details");
          if (menu) {
            menu.open = false;
            menu.querySelector("summary")?.focus();
          } else {
            currentTarget.focus();
          }
          setOpen(true);
        }}>
        {children}
      </button>
      {open && createPortal(<BankDialog content={content} onClose={() => setOpen(false)} />, document.body)}
    </>
  );
}
