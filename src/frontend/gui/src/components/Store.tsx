import { useState, type FormEvent } from "react";
import {
  api,
  type HistoryItem,
  type Money,
  type SentRequest,
  type TopupResult,
  type TransactResult,
  type Product,
} from "../api";
import { discountLabel, formatMoney, productLabel, productName } from "../format";
import { useAction } from "../useAction";
import { Ciphertext } from "./Ciphertext";
import { Readout } from "./Readout";

interface StoreProps {
  userId: string;
  balance: Money;
  products: Product[];
  discountCodes: string[];
  history: HistoryItem[] | null;
  historyError: string | null;
  lastRequest: SentRequest | null;
  onBalance: (balance: Money) => void;
  onRequest: (request: SentRequest) => void;
  onRefreshBalance: () => Promise<void>;
  onRefreshHistory: () => Promise<void>;
}

export function Store(props: StoreProps) {
  const refresh = useAction(props.onRefreshBalance);

  return (
    <div className="store">
      <section className="balance-section" aria-labelledby="balance-heading">
        <div className="section-head">
          <h1 id="balance-heading">Balance</h1>
          <button className="btn btn-plain" onClick={() => refresh.run()} disabled={refresh.pending}>
            {refresh.pending ? "Checking…" : "Check balance"}
          </button>
        </div>
        <Readout
          label="Balance"
          money={props.balance}
          size="large"
          note={
            props.balance.negative && (
              <p className="negative-note" role="status">
                Below zero. The server subtracts every bill without checking the balance, because
                it can't read it.
              </p>
            )
          }
        />
        {refresh.error && <p className="form-error" role="alert">{refresh.error}</p>}
      </section>

      <div className="actions">
        <PurchaseForm {...props} />
        <TopupForm {...props} />
      </div>

      <HistoryTable
        items={props.history}
        error={props.historyError}
        onRefresh={props.onRefreshHistory}
      />

      <details className="sent-request">
        <summary>Last request sent to the server</summary>
        {props.lastRequest ? (
          <pre>{JSON.stringify(props.lastRequest, null, 2)}</pre>
        ) : (
          <p className="muted">Nothing sent from this page yet.</p>
        )}
      </details>
    </div>
  );
}

function PurchaseForm({ userId, products, discountCodes, onBalance, onRequest, onRefreshHistory }: StoreProps) {
  const [product, setProduct] = useState(products[0]?.id ?? "");
  const [discount, setDiscount] = useState("none");
  const [quantity, setQuantity] = useState("1");
  const [result, setResult] = useState<TransactResult | null>(null);
  const transact = useAction(api.transact);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const outcome = await transact.run(
      userId,
      product,
      discount === "none" ? null : discount,
      Number(quantity),
    );
    if (outcome) {
      setResult(outcome);
      onBalance(outcome.balance);
      onRequest(outcome.request);
      void onRefreshHistory();
    }
  }

  return (
    <section className="action action-main" aria-labelledby="purchase-heading">
      <h2 id="purchase-heading">Purchase</h2>
      <p className="muted">
        The quantity is encrypted here. The server encrypts the price and discount with your public
        key and computes the bill on ciphertext.
      </p>
      <form className="form form-row" onSubmit={submit}>
        <label className="field field-wide">
          <span>Product</span>
          <select value={product} onChange={(e) => setProduct(e.target.value)}>
            {products.map((item) => (
              <option key={item.id} value={item.id}>{productLabel(item)}</option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Discount code</span>
          <select value={discount} onChange={(e) => setDiscount(e.target.value)}>
            {discountCodes.map((code) => (
              <option key={code} value={code}>{discountLabel(code)}</option>
            ))}
          </select>
        </label>
        <label className="field field-narrow">
          <span>Quantity</span>
          <input
            type="number"
            min="0.0001"
            step="any"
            required
            value={quantity}
            onChange={(e) => setQuantity(e.target.value)}
          />
        </label>
        <button className="btn btn-primary" disabled={transact.pending}>
          {transact.pending ? "Encrypting…" : "Buy"}
        </button>
      </form>
      {transact.error && <p className="form-error" role="alert">{transact.error}</p>}
      {result && !transact.pending && (
        <div className="action-result">
          <Readout label="Bill" money={result.bill} />
          <p className="muted">
            Transaction <code>{result.transaction_id}</code>
          </p>
        </div>
      )}
    </section>
  );
}

function TopupForm({ userId, onBalance, onRequest }: StoreProps) {
  const [amount, setAmount] = useState("");
  const [result, setResult] = useState<TopupResult | null>(null);
  const topup = useAction(api.topup);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const outcome = await topup.run(userId, Number(amount));
    if (outcome) {
      setResult(outcome);
      setAmount("");
      onBalance(outcome.balance);
      onRequest(outcome.request);
    }
  }

  return (
    <section className="action" aria-labelledby="topup-heading">
      <h2 id="topup-heading">Top up</h2>
      <form className="form form-row" onSubmit={submit}>
        <label className="field">
          <span>Amount (Rp)</span>
          <input
            type="number"
            min="0.01"
            step="any"
            required
            inputMode="decimal"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="150000"
          />
        </label>
        <button className="btn" disabled={topup.pending}>
          {topup.pending ? "Encrypting…" : "Top up"}
        </button>
      </form>
      {topup.error && <p className="form-error" role="alert">{topup.error}</p>}
      {result && !topup.pending && (
        <div className="action-result">
          <p>
            Added <strong>{formatMoney(result.amount)}</strong>, sent as
          </p>
          <Ciphertext info={result.amount_ciphertext} />
        </div>
      )}
    </section>
  );
}

function HistoryTable({
  items,
  error,
  onRefresh,
}: {
  items: HistoryItem[] | null;
  error: string | null;
  onRefresh: () => Promise<void>;
}) {
  const refresh = useAction(onRefresh);

  return (
    <section className="history" aria-labelledby="history-heading">
      <div className="section-head">
        <h2 id="history-heading">
          Purchases {items && items.length > 0 && <span className="count">{items.length}</span>}
        </h2>
        <button className="btn btn-plain" onClick={() => refresh.run()} disabled={refresh.pending}>
          {refresh.pending ? "Decrypting…" : "Reload"}
        </button>
      </div>
      {(error || refresh.error) && <p className="form-error" role="alert">{error ?? refresh.error}</p>}
      {items === null && !error && <p className="muted">Loading history…</p>}
      {items && items.length === 0 && (
        <p className="muted">No purchases yet. Each purchase is stored as encrypted details and an encrypted bill.</p>
      )}
      {items && items.length > 0 && (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Transaction</th>
                <th scope="col">Product</th>
                <th scope="col">Discount</th>
                <th scope="col" className="num">Qty</th>
                <th scope="col" className="num">Bill</th>
                <th scope="col">Bill as stored</th>
              </tr>
            </thead>
            <tbody>
              {[...items].reverse().map((item) => (
                <tr key={item.transaction_id}>
                  <td><code title={item.transaction_id}>{item.transaction_id.slice(0, 8)}</code></td>
                  <td>
                    <span title={item.product_id}>{productName(item.product_id)}</span>
                    {!item.ids_reliable && (
                      <span
                        className="uncertain"
                        title={`Decrypted IDs ${item.metadata_raw.map((v) => v.toFixed(3)).join(", ")} are not close to whole numbers`}
                      >
                        uncertain ID
                      </span>
                    )}
                  </td>
                  <td>{discountLabel(item.discount_code)}</td>
                  <td className="num">{item.quantity}</td>
                  <td className="num">
                    {formatMoney(item.bill.display)}
                    <code className="raw">{item.bill.raw}</code>
                  </td>
                  <td className="cipher-cell"><Ciphertext info={item.bill.ciphertext} chars={40} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
