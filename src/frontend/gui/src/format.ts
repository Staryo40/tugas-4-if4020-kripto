import type { Product } from "./api";

const rupiah = new Intl.NumberFormat("id-ID", {
  style: "currency",
  currency: "IDR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export const formatMoney = (value: number) => rupiah.format(value);

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KiB`;
  return `${(bytes / 1024 / 1024).toFixed(2)} MiB`;
}

export const productName = (id: string) =>
  id.split("-").map((word) => word.charAt(0).toUpperCase() + word.slice(1)).join(" ");

export const productLabel = (product: Product) =>
  product.price === null
    ? productName(product.id)
    : `${productName(product.id)} · ${formatMoney(product.price)}`;

export const discountLabel = (code: string) => (code === "none" ? "No discount" : code);

export const PROFILE_NOTES: Record<string, string> = {
  balanced: "N = 8192, 2 multiplications. Faster, smaller ciphertexts.",
  deeper: "N = 16384, 3 multiplications. Slower, about 3x larger ciphertexts.",
};
