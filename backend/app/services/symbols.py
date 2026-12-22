"""The universe of supported symbols (S&P 500 + common ETFs) and ticker search."""

import csv
from pathlib import Path

from app.schemas.market import SymbolInfo


class SymbolDirectory:
    def __init__(self, entries: list[SymbolInfo]) -> None:
        self._by_symbol = {e.symbol: e for e in entries}

    @classmethod
    def from_csv(cls, path: Path) -> "SymbolDirectory":
        with path.open(newline="", encoding="utf-8") as f:
            return cls(
                [
                    SymbolInfo.model_validate({**row, "cik": row.get("cik") or None})
                    for row in csv.DictReader(f)
                ]
            )

    @staticmethod
    def normalize(symbol: str) -> str:
        """Upper-case and use the dot form for share classes (BRK-B -> BRK.B)."""
        return symbol.strip().upper().replace("-", ".")

    def get(self, symbol: str) -> SymbolInfo | None:
        return self._by_symbol.get(self.normalize(symbol))

    def all(self) -> list[SymbolInfo]:
        return list(self._by_symbol.values())

    def __len__(self) -> int:
        return len(self._by_symbol)

    def search(self, query: str, limit: int = 8) -> list[SymbolInfo]:
        """Rank matches: exact ticker > ticker prefix > name word prefix > name contains."""
        q = query.strip().lower()
        if not q:
            return []
        q_symbol = self.normalize(q).lower()

        scored: list[tuple[int, int, str, SymbolInfo]] = []
        for entry in self._by_symbol.values():
            sym = entry.symbol.lower()
            name = entry.name.lower()
            if sym == q_symbol:
                rank = 0
            elif sym.startswith(q_symbol):
                rank = 1
            elif any(word.startswith(q) for word in name.split()):
                rank = 2
            elif q in name:
                rank = 3
            else:
                continue
            scored.append((rank, len(sym), sym, entry))

        scored.sort(key=lambda t: t[:3])
        return [entry for *_, entry in scored[:limit]]
