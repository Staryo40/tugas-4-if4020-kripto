import type { CiphertextInfo } from "../api";
import { formatBytes } from "../format";

export function Ciphertext({ info, chars = 72 }: { info: CiphertextInfo; chars?: number }) {
  return (
    <div className="ciphertext">
      <code className="ciphertext-text">…{info.preview.slice(-chars)}</code>
      <span className="ciphertext-size">
        {formatBytes(info.base64_chars)} Base64 · {formatBytes(info.binary_bytes)} binary
      </span>
    </div>
  );
}
