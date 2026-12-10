from datetime import date
from decimal import Decimal

from finance.mara_layerzero_reserve_model import (
    ActivationReconciliation,
    annualized_gross_fee_usd,
    credited_reserve_btc,
    gross_fee_usd,
)


def test_reserve_defaults_to_zero_until_every_activation_gate_passes():
    assert credited_reserve_btc(ActivationReconciliation()) == Decimal("0")


def test_reconciliation_still_fails_closed_without_counterparty_verification():
    reconciliation = ActivationReconciliation(
        completed=True,
        checked_on=date(2026, 12, 10),
        unencumbered_btc=Decimal("100"),
        treasury_policy_reviewed=True,
        authorized_signers_confirmed=True,
        counterparty_arrangement_verified=False,
    )
    assert credited_reserve_btc(reconciliation) == Decimal("0")


def test_fully_reconciled_reserve_can_be_credited():
    reconciliation = ActivationReconciliation(
        completed=True,
        checked_on=date(2026, 12, 10),
        unencumbered_btc=Decimal("100"),
        treasury_policy_reviewed=True,
        authorized_signers_confirmed=True,
        counterparty_arrangement_verified=True,
    )
    assert credited_reserve_btc(reconciliation) == Decimal("100")


def test_fee_is_based_on_eligible_settlement_volume():
    assert gross_fee_usd(Decimal("100000000")) == Decimal("50000.0000000")
    assert annualized_gross_fee_usd(Decimal("100000000")) == Decimal("600000.000000000")


def test_negative_settlement_volume_is_rejected():
    try:
        gross_fee_usd(Decimal("-1"))
    except ValueError:
        return
    raise AssertionError("negative settlement volume must be rejected")
