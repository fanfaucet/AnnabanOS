"""MARA–LayerZero reserve and fee simulation controls.

DRAFT SIMULATION — FOR ARCHITECTURAL MODELING ONLY.
No partnership, reserve pledge, or revenue is represented as verified.
Reserve capacity defaults to zero until activation-date reconciliation passes.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional


class EvidenceStatus(str, Enum):
    FILING_REPORTED = "filing_reported"
    COMPANY_REPORTED = "company_reported"
    SECONDARY_REPORT = "secondary_report"
    LEGACY_SIMULATION = "legacy_simulation"
    USER_SUPPLIED_SCENARIO = "user_supplied_scenario"
    UNVERIFIED = "unverified"


# User-supplied scenario input; not independently verified as a live quote.
BTC_SCENARIO_PRICE_USD = Decimal("47391.24")


@dataclass(frozen=True)
class ReserveEvidence:
    as_of: date
    btc_quantity: Decimal
    status: EvidenceStatus
    encumbered_btc: Optional[Decimal] = None
    source_note: str = ""

    def __post_init__(self):
        if self.btc_quantity < 0:
            raise ValueError("BTC quantity cannot be negative")
        if self.encumbered_btc is not None:
            if self.encumbered_btc < 0 or self.encumbered_btc > self.btc_quantity:
                raise ValueError("Encumbered BTC must be between zero and total BTC")


@dataclass(frozen=True)
class ActivationReconciliation:
    completed: bool = False
    checked_on: Optional[date] = None
    unencumbered_btc: Decimal = Decimal("0")
    treasury_policy_reviewed: bool = False
    authorized_signers_confirmed: bool = False
    counterparty_arrangement_verified: bool = False

    def __post_init__(self):
        if self.unencumbered_btc < 0:
            raise ValueError("Unencumbered BTC cannot be negative")


def credited_reserve_btc(reconciliation: ActivationReconciliation) -> Decimal:
    """Fail closed: no capacity credit before all activation gates pass."""
    gates_pass = (
        reconciliation.completed
        and reconciliation.checked_on is not None
        and reconciliation.treasury_policy_reviewed
        and reconciliation.authorized_signers_confirmed
        and reconciliation.counterparty_arrangement_verified
    )
    return reconciliation.unencumbered_btc if gates_pass else Decimal("0")


def scenario_reserve_value_usd(
    btc_quantity: Decimal,
    btc_price_usd: Decimal = BTC_SCENARIO_PRICE_USD,
) -> Decimal:
    """Illustrative mark-to-scenario value; not available collateral or a live quote."""
    if btc_quantity < 0 or btc_price_usd < 0:
        raise ValueError("BTC quantity and scenario price cannot be negative")
    return btc_quantity * btc_price_usd


def gross_fee_usd(
    eligible_monthly_settlement_usd: Decimal,
    fee_rate: Decimal = Decimal("0.0005"),
) -> Decimal:
    """Fee is based on eligible settlement volume, not reserve size."""
    if eligible_monthly_settlement_usd < 0:
        raise ValueError("Eligible settlement volume cannot be negative")
    if fee_rate < 0 or fee_rate > 1:
        raise ValueError("Fee rate must be between zero and one")
    return eligible_monthly_settlement_usd * fee_rate


def annualized_gross_fee_usd(
    eligible_monthly_settlement_usd: Decimal,
    fee_rate: Decimal = Decimal("0.0005"),
) -> Decimal:
    return gross_fee_usd(eligible_monthly_settlement_usd, fee_rate) * Decimal("12")


# Dated evidence supplied for this simulation; not live balances or commitments.
# 2026-09-30 10-Q snapshot: 34,012 BTC; 19,260 loaned or pledged per filing excerpts.
# Post-quarter sale/repayment are COMPANY_REPORTED pending direct review of notes.
# 2026-12-03 ~20,415 BTC is a SECONDARY_REPORT, not an SEC filing.
# 50,000 BTC / $120,000 BTC is a LEGACY_SIMULATION only and must not be used as base case.
PUBLIC_EVIDENCE = (
    ReserveEvidence(
        as_of=date(2026, 9, 30),
        btc_quantity=Decimal("34012"),
        encumbered_btc=Decimal("19260"),
        status=EvidenceStatus.FILING_REPORTED,
        source_note="MARA Q3 2026 Form 10-Q quarter-end snapshot; filing excerpts reported."
    ),
    ReserveEvidence(
        as_of=date(2026, 12, 3),
        btc_quantity=Decimal("20415"),
        status=EvidenceStatus.SECONDARY_REPORT,
        source_note="Approximate secondary-report snapshot; not SEC-filing verified."
    ),
    ReserveEvidence(
        as_of=date(2026, 10, 1),
        btc_quantity=Decimal("50000"),
        status=EvidenceStatus.LEGACY_SIMULATION,
        source_note="Legacy assumption only; excluded from active capacity and base-case calculations. $120,000/BTC is stale."
    ),
)
