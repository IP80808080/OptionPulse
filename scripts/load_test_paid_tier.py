"""
Paid-tier delivery load harness (PAID.3).

Simulates N paid subscribers receiving the same signal simultaneously and reports
wall-clock + per-delivery latency. This is an operational tool, NOT a CI test: it
is not collected by pytest and is run manually against a configured emailer (real
Listmonk in staging, or a stub) during launch validation.

Usage (staging, real emailer):
    from services.delivery.email.paid_alert_emailer import PaidAlertEmailer
    emailer = PaidAlertEmailer(listmonk, pg_conn, valkey)
    run_load_test(emailer, concurrent_subscribers=100)

Run directly for a dry run with a no-op emailer (measures harness overhead only):
    python -m scripts.load_test_paid_tier
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

#: PAID.3 acceptance target: 100 concurrent deliveries complete in < 30s total.
DEFAULT_CONCURRENCY = 100
TARGET_TOTAL_SECONDS = 30.0


def _mock_subscriber(i: int) -> dict:
    return {"id": i, "email": f"loadtest+{i}@example.com"}


def _mock_signal() -> dict:
    # Descriptive-only (B-AI-1) cleared-source signal — mirrors a real OI_SPIKE.
    return {
        "signal_type": "OI_SPIKE",
        "symbol": "NIFTY",
        "strike": 22000.0,
        "option_type": "CE",
        "confidence": 75.0,
        "source": "kite",
        "narrative": "OI rose by 5,00,000 lots at the 22000 CE strike.",
        "oi_change": 500000,
        "pcr": 0.85,
        "india_vix": 18.0,
    }


def run_load_test(emailer, concurrent_subscribers: int = DEFAULT_CONCURRENCY) -> dict:
    """Fan a single signal out to N subscribers concurrently via send_paid_alert.

    ``emailer`` must expose ``send_paid_alert(subscriber: dict, event: dict) -> bool``
    (the real PaidAlertEmailer, or a stub). Returns a summary dict.
    """
    signal = _mock_signal()
    started = time.time()
    with ThreadPoolExecutor(max_workers=concurrent_subscribers) as pool:
        futures = [
            pool.submit(emailer.send_paid_alert, _mock_subscriber(i), signal)
            for i in range(concurrent_subscribers)
        ]
        results = [f.result() for f in futures]
    elapsed = time.time() - started

    summary = {
        "concurrent_subscribers": concurrent_subscribers,
        "succeeded": sum(1 for r in results if r),
        "elapsed_seconds": round(elapsed, 2),
        "avg_ms_per_delivery": round(elapsed / max(concurrent_subscribers, 1) * 1000, 1),
        "within_target": elapsed < TARGET_TOTAL_SECONDS,
    }
    print(
        f"Load test: {summary['succeeded']}/{concurrent_subscribers} deliveries in "
        f"{summary['elapsed_seconds']}s "
        f"(avg {summary['avg_ms_per_delivery']}ms; "
        f"target <{TARGET_TOTAL_SECONDS}s: {'PASS' if summary['within_target'] else 'FAIL'})"
    )
    return summary


class _NoopEmailer:
    """Dry-run stub — measures harness overhead with no real delivery."""

    def send_paid_alert(self, subscriber: dict, event: dict) -> bool:
        return True


if __name__ == "__main__":
    print("Dry run with a no-op emailer (harness overhead only — no real sends).")
    print("For a real load test, import run_load_test and pass a configured PaidAlertEmailer.")
    run_load_test(_NoopEmailer(), DEFAULT_CONCURRENCY)
