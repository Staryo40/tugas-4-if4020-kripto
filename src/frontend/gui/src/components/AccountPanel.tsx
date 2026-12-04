import { useEffect, useRef } from "react";
import { api, type LocalAccount } from "../api";
import { CreateKeysForm, ImportKeysForm } from "./KeyForms";

interface AccountPanelProps {
  open: boolean;
  accounts: LocalAccount[];
  current: string | null;
  profiles: string[];
  onSelect: (userId: string) => void;
  onClose: () => void;
}

export function AccountPanel({ open, accounts, current, profiles, onSelect, onClose }: AccountPanelProps) {
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside
        className="drawer"
        role="dialog"
        aria-label="Accounts on this device"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="drawer-header">
          <h2>Accounts on this device</h2>
          <button ref={closeRef} className="btn btn-plain" onClick={onClose}>
            Close
          </button>
        </header>

        <ul className="account-list">
          {accounts.map((account) => (
            <li key={account.user_id}>
              <button
                className={`account-row${account.user_id === current ? " is-current" : ""}`}
                onClick={() => onSelect(account.user_id)}
                aria-current={account.user_id === current}
              >
                <span className="user-id">{account.user_id}</span>
                <span className="account-meta">
                  {account.profile_name}
                  {account.user_id === current ? " · in use" : ""}
                </span>
              </button>
            </li>
          ))}
        </ul>

        {current && (
          <section className="drawer-section">
            <h3>Back up {current}</h3>
            <p className="muted">
              Downloads the parameters, public, relinearization and secret keys as one zip. Anyone
              with this file can decrypt the account.
            </p>
            <a className="btn" href={api.exportUrl(current)} download>
              Export keys
            </a>
          </section>
        )}

        <details className="drawer-section">
          <summary>Create another account</summary>
          <CreateKeysForm profiles={profiles} onCreated={onSelect} primary={false} />
        </details>

        <details className="drawer-section">
          <summary>Import keys</summary>
          <ImportKeysForm onImported={onSelect} />
        </details>
      </aside>
    </div>
  );
}
