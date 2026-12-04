import type { ReactNode } from "react";
import type { Money } from "../api";
import { formatMoney } from "../format";
import { Ciphertext } from "./Ciphertext";

interface ReadoutProps {
  label: string;
  money: Money;
  size?: "large" | "normal";
  note?: ReactNode;
}

// The decrypted value and the ciphertext the server holds, side by side.
export function Readout({ label, money, size = "normal", note }: ReadoutProps) {
  return (
    <div className={`readout readout-${size}`}>
      <div className="readout-plain">
        <span className="side-label">{label} · on this device</span>
        <span className={`readout-value${money.negative ? " is-negative" : ""}`}>
          {formatMoney(money.display)}
        </span>
        <span className="readout-raw">
          decrypted <code>{money.raw}</code>
        </span>
        {note}
      </div>
      <div className="readout-cipher">
        <span className="side-label">What the server stores</span>
        <Ciphertext info={money.ciphertext} chars={size === "large" ? 140 : 72} />
      </div>
    </div>
  );
}
