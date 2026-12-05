export interface CiphertextInfo {
  preview: string;
  base64_chars: number;
  binary_bytes: number;
}

export interface Money {
  raw: number;
  display: number;
  negative: boolean;
  ciphertext: CiphertextInfo;
}

export interface LocalAccount {
  user_id: string;
  profile_name: string;
  format_version: number;
}

export interface Product {
  id: string;
  price: number | null;
}

export interface Info {
  server_url: string;
  accounts: LocalAccount[];
  profiles: string[];
  products: Product[];
  discount_codes: string[];
}

export type SentRequest = Record<string, unknown>;

export interface ActivateResult {
  user_id: string;
  status: string;
  balance: Money;
  request: SentRequest;
}

export interface BalanceResult {
  user_id: string;
  balance: Money;
}

export interface TopupResult {
  user_id: string;
  amount: number;
  amount_ciphertext: CiphertextInfo;
  balance: Money;
  request: SentRequest;
}

export interface TransactResult {
  user_id: string;
  transaction_id: string;
  bill: Money;
  balance: Money;
  request: SentRequest;
}

export interface HistoryItem {
  transaction_id: string;
  product_id: string;
  discount_code: string;
  ids_reliable: boolean;
  metadata_raw: number[];
  quantity: number;
  metadata_ciphertext: CiphertextInfo;
  bill: Money;
}

export interface HistoryResult {
  user_id: string;
  transactions: HistoryItem[];
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const init: RequestInit = { method };
  if (body instanceof FormData) {
    init.body = body;
  } else if (body !== undefined) {
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(body);
  }
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError("The local client service is not running.", 0);
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new ApiError(data?.error?.message ?? `Request failed (${response.status})`, response.status);
  }
  return data as T;
}

const user = (id: string) => encodeURIComponent(id);

export const api = {
  info: () => call<Info>("GET", "/local/info"),
  generateKeys: (user_id: string, profile_name: string) =>
    call<{ user_id: string; profile_name: string; slots: number }>("POST", "/local/keys", {
      user_id,
      profile_name,
    }),
  importKeys: (file: File) => {
    const form = new FormData();
    form.append("bundle", file);
    return call<{ user_id: string }>("POST", "/local/keys/import", form);
  },
  exportUrl: (userId: string) => `/local/keys/${user(userId)}/export`,
  activate: (user_id: string) => call<ActivateResult>("POST", "/local/activate", { user_id }),
  balance: (userId: string) => call<BalanceResult>("GET", `/local/balance/${user(userId)}`),
  topup: (user_id: string, amount: number) =>
    call<TopupResult>("POST", "/local/topup", { user_id, amount }),
  transact: (user_id: string, product_id: string, discount_code: string | null, quantity: number) =>
    call<TransactResult>("POST", "/local/transact", { user_id, product_id, discount_code, quantity }),
  history: (userId: string) => call<HistoryResult>("GET", `/local/history/${user(userId)}`),
};
