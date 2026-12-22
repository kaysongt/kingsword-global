"use client";

import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Check, Copy, X } from "lucide-react";
import { IKEJA_BANK } from "@/lib/ikeja-giving";
import "./ikeja-bank-details.css";

type BankEntry = { purpose: string; note?: string; value: string };

function BankRow({ entry }: { entry: BankEntry }) {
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
        <span ref={number}>{status === "manual" ? value : value.replace(/^(\d{3})(\d{3})(\d{4})$/, "$1 $2 $3")}</span>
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

function BankDialog({ onClose }: { onClose: () => void }) {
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
          <p>KingsWord Ikeja</p>
          <h2 id={title}>Bank details</h2>
        </div>
        <button type="button" aria-label="Close bank details" onClick={() => modal.current?.close()}>
          <X size={22} />
        </button>
      </div>
      <div className="kw-bank-body">
        <div className="kw-bank-payee">
          <p>{IKEJA_BANK.bank} · Account name</p>
          <strong>{IKEJA_BANK.payee}</strong>
        </div>
        <p>Check that the account name matches before you transfer.</p>
        <h3>Naira accounts</h3>
        <ul>{IKEJA_BANK.local.map(entry => <BankRow key={entry.purpose} entry={entry} />)}</ul>
        <h3>Foreign currency accounts</h3>
        <ul>{IKEJA_BANK.international.map(entry => <BankRow key={entry.purpose} entry={entry} />)}</ul>
      </div>
    </dialog>
  );
}

export function IkejaBankDetails({ children, className }: { children: ReactNode; className?: string }) {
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
      {open && createPortal(<BankDialog onClose={() => setOpen(false)} />, document.body)}
    </>
  );
}
