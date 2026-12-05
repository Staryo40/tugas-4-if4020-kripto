"""File-backed product prices and discount rules."""

import json
from dataclasses import dataclass
from pathlib import Path


class CatalogNotFoundError(LookupError):
    pass


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    unit_price: float
    percent_discount: float
    fixed_discount: float


class FileCatalog:
    def __init__(self, path: Path) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        self._prices = data["products"]
        self._discounts = data["discounts"]

    def prices(self) -> dict[str, float]:
        return dict(self._prices)

    def lookup(self, product_id: str, discount_code: str | None) -> CatalogEntry:
        try:
            price = self._prices[product_id]
            if discount_code is None:
                return CatalogEntry(price, 0.0, 0.0)
            rule = self._discounts[discount_code]
        except KeyError as exc:
            raise CatalogNotFoundError(exc.args[0]) from exc
        return CatalogEntry(price, rule["percent_discount"], rule["fixed_discount"])
