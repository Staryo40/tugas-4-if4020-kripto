import { useCallback, useEffect, useState } from "react";
import { api, ApiError, type HistoryItem, type Info, type Money, type SentRequest } from "./api";
import { AccountPanel } from "./components/AccountPanel";
import { ActivateView } from "./components/ActivateView";
import { Onboarding } from "./components/Onboarding";
import { Store } from "./components/Store";
import { TopBar } from "./components/TopBar";

type AccountState =
  | { kind: "checking" }
  | { kind: "inactive" }
  | { kind: "active"; balance: Money }
  | { kind: "error"; message: string };

const SELECTED_KEY = "fhe-store:selected-user";

function rememberedUser(): string | null {
  try {
    return localStorage.getItem(SELECTED_KEY);
  } catch {
    return null;
  }
}

function rememberUser(userId: string) {
  try {
    localStorage.setItem(SELECTED_KEY, userId);
  } catch {
    // storage blocked; the choice just won't survive a reload
  }
}

export function App() {
  const [info, setInfo] = useState<Info | null>(null);
  const [infoError, setInfoError] = useState<string | null>(null);
  const [userId, setUserId] = useState<string | null>(null);
  const [state, setState] = useState<AccountState>({ kind: "checking" });
  const [history, setHistory] = useState<HistoryItem[] | null>(null);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [lastRequest, setLastRequest] = useState<SentRequest | null>(null);
  const [panelOpen, setPanelOpen] = useState(false);

  const loadInfo = useCallback(async (select?: string) => {
    try {
      const next = await api.info();
      setInfo(next);
      setInfoError(null);
      const ids = next.accounts.map((a) => a.user_id);
      const wanted = select ?? rememberedUser();
      setUserId(wanted && ids.includes(wanted) ? wanted : (ids[0] ?? null));
    } catch (err) {
      setInfoError(err instanceof Error ? err.message : String(err));
    }
  }, []);

  useEffect(() => {
    void loadInfo();
  }, [loadInfo]);

  const loadHistory = useCallback(async () => {
    if (!userId) return;
    try {
      const result = await api.history(userId);
      setHistory(result.transactions);
      setHistoryError(null);
    } catch (err) {
      setHistoryError(err instanceof Error ? err.message : String(err));
      throw err;
    }
  }, [userId]);

  const checkAccount = useCallback(async () => {
    if (!userId) return;
    try {
      const result = await api.balance(userId);
      setState({ kind: "active", balance: result.balance });
      void loadHistory().catch(() => undefined);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) setState({ kind: "inactive" });
      else setState({ kind: "error", message: err instanceof Error ? err.message : String(err) });
    }
  }, [userId, loadHistory]);

  useEffect(() => {
    if (!userId) return;
    rememberUser(userId);
    setState({ kind: "checking" });
    setHistory(null);
    setHistoryError(null);
    setLastRequest(null);
    void checkAccount();
  }, [userId, checkAccount]);

  const refreshBalance = useCallback(async () => {
    if (!userId) return;
    const result = await api.balance(userId);
    setState({ kind: "active", balance: result.balance });
  }, [userId]);

  const selectAccount = useCallback(
    (id: string) => {
      setPanelOpen(false);
      void loadInfo(id);
    },
    [loadInfo],
  );

  const account = info?.accounts.find((a) => a.user_id === userId) ?? null;

  let body;
  if (infoError) {
    body = (
      <section className="notice">
        <h1>Can't reach the client service</h1>
        <p>{infoError}</p>
        <p className="muted">
          Start it with <code>python -m frontend.main</code> from <code>src/</code>, then reload.
        </p>
      </section>
    );
  } else if (!info) {
    body = <p className="muted page-loading">Loading…</p>;
  } else if (!userId || !account) {
    body = <Onboarding profiles={info.profiles} onReady={selectAccount} />;
  } else if (state.kind === "checking") {
    body = <p className="muted page-loading">Asking the server for {userId}'s encrypted balance…</p>;
  } else if (state.kind === "inactive") {
    body = (
      <ActivateView
        userId={userId}
        profile={account.profile_name}
        onActivated={(result) => {
          setState({ kind: "active", balance: result.balance });
          setHistory([]);
          setLastRequest(result.request);
        }}
      />
    );
  } else if (state.kind === "error") {
    body = (
      <section className="notice">
        <h1>Couldn't load {userId}</h1>
        <p>{state.message}</p>
        <button className="btn" onClick={() => void checkAccount()}>
          Try again
        </button>
      </section>
    );
  } else {
    body = (
      <Store
        userId={userId}
        balance={state.balance}
        products={info.products}
        discountCodes={info.discount_codes}
        history={history}
        historyError={historyError}
        lastRequest={lastRequest}
        onBalance={(balance) => setState({ kind: "active", balance })}
        onRequest={setLastRequest}
        onRefreshBalance={refreshBalance}
        onRefreshHistory={loadHistory}
      />
    );
  }

  return (
    <>
      <TopBar
        serverUrl={info?.server_url ?? null}
        account={account}
        onOpenAccounts={() => setPanelOpen(true)}
      />
      <main className="page">{body}</main>
      {info && (
        <AccountPanel
          open={panelOpen}
          accounts={info.accounts}
          current={userId}
          profiles={info.profiles}
          onSelect={selectAccount}
          onClose={() => setPanelOpen(false)}
        />
      )}
    </>
  );
}
