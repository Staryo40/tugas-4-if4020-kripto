import type { LocalAccount } from "../api";

export function TopBar({
  serverUrl,
  account,
  onOpenAccounts,
}: {
  serverUrl: string | null;
  account: LocalAccount | null;
  onOpenAccounts: () => void;
}) {
  return (
    <header className="topbar">
      <div className="brand">
        <span className="brand-name">FHE Store</span>
        <span className="brand-server">
          server <code>{serverUrl ?? "…"}</code>
        </span>
      </div>
      {account && (
        <button className="account-switch" onClick={onOpenAccounts} aria-haspopup="dialog">
          <span className="user-id">{account.user_id}</span>
          <span className="account-meta">{account.profile_name} · keys</span>
        </button>
      )}
    </header>
  );
}
