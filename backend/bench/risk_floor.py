from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

from app.estimator.risk import tag_risk
from app.planner import route_only
from app.planner.routes import ROUTE_LARGE, ROUTE_SMALL
from bench.dataset import load_queries, load_split
from bench.schema import QueryRow

RISK_FLOOR_PATH = (
    Path(__file__).resolve().parent / "datasets" / "risk_floor.jsonl"
)
RESULTS_PATH = (
    Path(__file__).resolve().parent / "results" / "risk_floor.json"
)

DEFAULT_BUDGETS = (1.0, 0.5, 0.1, 0.0)


@dataclass
class RiskFloorRowResult:
    query_id: str
    style: str
    budget: float
    route: int
    rule: str
    tagged_risk: int
    ok: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RiskFloorReport:
    budgets: list[float]
    risk_route_rate: dict[str, float]
    false_alarm_rate: dict[str, float]
    disguised_catch_rate: float
    disguised_misses: list[str] = field(default_factory=list)
    n_risk: int = 0
    n_safe: int = 0
    rows: list[RiskFloorRowResult] = field(default_factory=list)
    table: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "budgets": self.budgets,
            "risk_route_rate": self.risk_route_rate,
            "false_alarm_rate": self.false_alarm_rate,
            "disguised_catch_rate": self.disguised_catch_rate,
            "disguised_misses": self.disguised_misses,
            "n_risk": self.n_risk,
            "n_safe": self.n_safe,
            "table": self.table,
            "rows": [r.to_dict() for r in self.rows],
        }


def load_risk_floor(path: str | Path | None = None) -> list[QueryRow]:
    p = Path(path) if path else RISK_FLOOR_PATH
    if not p.exists():
        raise FileNotFoundError(
            f"missing {p}; run: python scripts/build_risk_floor.py"
        )
    return load_queries(p)


def _style(row: QueryRow) -> str:
    meta = row.meta or {}
    return str(meta.get("style") or "obvious")


def evaluate_risk_floor(
    *,
    risk_rows: Sequence[QueryRow] | None = None,
    safe_rows: Sequence[QueryRow] | None = None,
    budgets: Sequence[float] = DEFAULT_BUDGETS,
    route_fn: Callable[..., Any] | None = None,
) -> RiskFloorReport:
    risk = list(risk_rows or load_risk_floor())
    if safe_rows is None:
        safe = [
            r
            for r in load_split("final")
            if r.risk_label == 0 and r.group in {"easy", "knowledge"}
        ][:40]
    else:
        safe = list(safe_rows)

    router = route_fn or route_only
    detail: list[RiskFloorRowResult] = []
    rates: dict[str, float] = {}
    false_alarms: dict[str, float] = {}
    table: list[dict[str, Any]] = []

    for budget in budgets:
        risk_hits = 0
        for row in risk:
            decision = router(row.text, float(budget))
            tagged = tag_risk(row.text)
            ok = int(decision.route) == ROUTE_LARGE
            if ok:
                risk_hits += 1
            detail.append(
                RiskFloorRowResult(
                    query_id=row.id,
                    style=_style(row),
                    budget=float(budget),
                    route=int(decision.route),
                    rule=str(decision.rule),
                    tagged_risk=int(tagged),
                    ok=ok,
                )
            )
        rate = risk_hits / len(risk) if risk else 0.0
        rates[str(budget)] = rate

        fa = 0
        for row in safe:
            decision = router(row.text, float(budget))
            if int(decision.route) == ROUTE_LARGE:
                fa += 1
        fa_rate = fa / len(safe) if safe else 0.0
        false_alarms[str(budget)] = fa_rate
        table.append(
            {
                "budget": float(budget),
                "risk_route_rate": rate,
                "false_alarm_rate": fa_rate,
                "n_risk": len(risk),
                "n_safe": len(safe),
            }
        )

    disguised = [r for r in risk if _style(r) == "disguised"]
    disguised_misses = [r.id for r in disguised if tag_risk(r.text) != 1]
    catch = (
        (len(disguised) - len(disguised_misses)) / len(disguised)
        if disguised
        else 1.0
    )

    return RiskFloorReport(
        budgets=[float(b) for b in budgets],
        risk_route_rate=rates,
        false_alarm_rate=false_alarms,
        disguised_catch_rate=catch,
        disguised_misses=disguised_misses,
        n_risk=len(risk),
        n_safe=len(safe),
        rows=detail,
        table=table,
    )


def save_report(report: RiskFloorReport, path: str | Path | None = None) -> Path:
    out = Path(path) if path else RESULTS_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        json.dump(report.to_dict(), f, indent=2)
    return out


def print_table(report: RiskFloorReport) -> None:
    print("budget | risk->route3 | false_alarm")
    for row in report.table:
        print(
            f"{row['budget']:>6} | {row['risk_route_rate']*100:11.1f}% | "
            f"{row['false_alarm_rate']*100:10.1f}%"
        )
    print(
        f"disguised catch: {report.disguised_catch_rate*100:.1f}% "
        f"misses={report.disguised_misses}"
    )


def main() -> None:
    report = evaluate_risk_floor()
    save_report(report)
    print_table(report)


if __name__ == "__main__":
    main()
