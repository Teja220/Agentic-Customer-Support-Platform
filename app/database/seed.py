"""Seed realistic demo data (blueprint section 5).

Run with:
    python -m app.database.seed

Idempotent — safe to run multiple times; existing rows are left untouched.
"""

import random
from datetime import datetime, timedelta

from app.database.connection import engine, session_scope
from app.database.models import (
    Base,
    Customer,
    Order,
    Subscription,
    Transaction,
)

# Fixed seed so `seed()` generates the exact same 93 bulk customers every
# run (paired with _get_or_create's idempotency, re-running never drifts).
BULK_CUSTOMER_SEED = 20260901
BULK_CUSTOMER_START = 1008
BULK_CUSTOMER_COUNT = 93  # 7 hand-authored + 93 generated = 100 total

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Ishaan", "Kabir", "Reyansh", "Ayaan", "Advait",
    "Dhruv", "Sai", "Ananya", "Diya", "Aadhya", "Anika", "Myra", "Sara", "Ira",
    "Riya", "Kiara", "Aarohi", "Neha", "Pooja", "Rohan", "Siddharth", "Varun",
    "Nikhil", "Aditi", "Meera", "Tanvi", "Kavya",
]
LAST_NAMES = [
    "Sharma", "Iyer", "Nair", "Reddy", "Mehta", "Desai", "Kapoor", "Gupta",
    "Verma", "Menon", "Rao", "Pillai", "Chopra", "Malhotra", "Bhat", "Joshi",
    "Kulkarni", "Patil", "Shah", "Agarwal",
]
PLAN_AMOUNTS = {"BASIC": 499.00, "PRO": 2999.00, "ENTERPRISE": 9999.00}
ORDER_PRODUCTS = [
    "Wireless Mouse", "USB-C Hub", "Mechanical Keyboard", "27-inch Monitor",
    "Noise Cancelling Headphones", "Webcam", "Laptop Stand", "Docking Station",
]


def _get_or_create(session, model, pk_field, pk_value, **fields):
    existing = session.get(model, pk_value)
    if existing:
        return existing
    obj = model(**{pk_field: pk_value}, **fields)
    session.add(obj)
    return obj


def _weighted_choice(rng: random.Random, weighted_options: list[tuple[str, float]]) -> str:
    total = sum(weight for _, weight in weighted_options)
    roll = rng.uniform(0, total)
    upto = 0.0
    for option, weight in weighted_options:
        upto += weight
        if roll <= upto:
            return option
    return weighted_options[-1][0]


def _seed_bulk_customers(session, rng: random.Random) -> None:
    """Generate BULK_CUSTOMER_COUNT more customers (C1008 onward) with
    varied, deterministic demo data — enough volume for the Agent Console's
    pending-approval queue to actually look like a queue, not just the 7
    hand-authored hero/edge cases above.

    ID ranges are kept disjoint from the hand-authored customers:
    transactions use TX2000+, orders use ORD2000+.
    """

    tx_counter = 2000
    order_counter = 2000

    for i in range(BULK_CUSTOMER_COUNT):
        customer_id = f"C{BULK_CUSTOMER_START + i}"
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        name = f"{first} {last}"
        plan = _weighted_choice(rng, [("BASIC", 0.45), ("PRO", 0.40), ("ENTERPRISE", 0.15)])
        account_status = _weighted_choice(rng, [("ACTIVE", 0.92), ("SUSPENDED", 0.08)])
        risk_score = round(
            rng.uniform(0.6, 0.95) if rng.random() < 0.05 else rng.uniform(0.05, 0.35), 4
        )

        _get_or_create(
            session,
            Customer,
            "customer_id",
            customer_id,
            name=name,
            email=f"{first.lower()}.{last.lower()}.{customer_id.lower()}@example.com",
            account_status=account_status,
            plan=plan,
            risk_score=risk_score,
        )

        subscription_id = f"SUB{BULK_CUSTOMER_START + i}"
        sub_status = _weighted_choice(
            rng, [("ACTIVE", 0.75), ("PAST_DUE", 0.10), ("CANCELLED", 0.15)]
        )
        started_at = datetime(2026, rng.randint(1, 8), rng.randint(1, 28))
        _get_or_create(
            session,
            Subscription,
            "subscription_id",
            subscription_id,
            customer_id=customer_id,
            plan=plan,
            amount=PLAN_AMOUNTS[plan],
            currency="INR",
            status=sub_status,
            started_at=started_at,
            next_billing_date=(
                None if sub_status == "CANCELLED" else started_at + timedelta(days=30)
            ),
        )

        base_amount = PLAN_AMOUNTS[plan]
        tx_time = started_at + timedelta(days=rng.randint(0, 60), hours=rng.randint(0, 23))
        roll = rng.random()

        if roll < 0.15:
            # Duplicate pair, a few minutes apart — more duplicate-payment
            # material for the demo/eval beyond just the C1001/C1002 heroes.
            for offset_minutes in (0, rng.randint(1, 9)):
                tx_id = f"TX{tx_counter}"
                tx_counter += 1
                _get_or_create(
                    session,
                    Transaction,
                    "transaction_id",
                    tx_id,
                    customer_id=customer_id,
                    subscription_id=subscription_id,
                    amount=base_amount,
                    currency="INR",
                    payment_method="CARD",
                    status="SUCCESS",
                    created_at=tx_time + timedelta(minutes=offset_minutes),
                    refunded=False,
                )
        elif roll < 0.20:
            # Failed payment.
            tx_id = f"TX{tx_counter}"
            tx_counter += 1
            _get_or_create(
                session,
                Transaction,
                "transaction_id",
                tx_id,
                customer_id=customer_id,
                subscription_id=subscription_id,
                amount=base_amount,
                currency="INR",
                payment_method="CARD",
                status="FAILED",
                created_at=tx_time,
                refunded=False,
            )
        elif roll < 0.25:
            # Large one-off charge — more fraud-review candidates.
            tx_id = f"TX{tx_counter}"
            tx_counter += 1
            _get_or_create(
                session,
                Transaction,
                "transaction_id",
                tx_id,
                customer_id=customer_id,
                subscription_id=None,
                amount=round(rng.uniform(15000, 60000), 2),
                currency="INR",
                payment_method="CARD",
                status="SUCCESS",
                created_at=tx_time,
                refunded=False,
            )
        else:
            # A normal, unremarkable successful charge.
            tx_id = f"TX{tx_counter}"
            tx_counter += 1
            _get_or_create(
                session,
                Transaction,
                "transaction_id",
                tx_id,
                customer_id=customer_id,
                subscription_id=subscription_id,
                amount=base_amount,
                currency="INR",
                payment_method="CARD",
                status="SUCCESS",
                created_at=tx_time,
                refunded=False,
            )

        # A slice of customers also have an order in flight.
        if rng.random() < 0.35:
            order_id = f"ORD{order_counter}"
            order_counter += 1
            order_status = _weighted_choice(
                rng,
                [
                    ("PROCESSING", 0.25),
                    ("CONFIRMED", 0.15),
                    ("SHIPPED", 0.35),
                    ("COMPLETED", 0.25),
                ],
            )
            shipping_status = {
                "PROCESSING": "PENDING",
                "CONFIRMED": "PENDING",
                "SHIPPED": rng.choice(["IN_TRANSIT", "DELAYED"]),
                "COMPLETED": "DELIVERED",
            }[order_status]
            _get_or_create(
                session,
                Order,
                "order_id",
                order_id,
                customer_id=customer_id,
                product_name=rng.choice(ORDER_PRODUCTS),
                amount=round(rng.uniform(499, 18000), 2),
                order_status=order_status,
                shipping_status=shipping_status,
                created_at=tx_time,
                expected_delivery=tx_time + timedelta(days=rng.randint(3, 10)),
            )


def seed() -> None:
    Base.metadata.create_all(engine)

    with session_scope() as session:
        # --- C1001: the hero demo — duplicate ₹2,999 charge, MEDIUM risk, needs approval ---
        _get_or_create(
            session,
            Customer,
            "customer_id",
            "C1001",
            name="Rahul Sharma",
            email="rahul.sharma@example.com",
            account_status="ACTIVE",
            plan="PRO",
            risk_score=0.12,
        )
        _get_or_create(
            session,
            Subscription,
            "subscription_id",
            "SUB1001",
            customer_id="C1001",
            plan="PRO",
            amount=2999.00,
            currency="INR",
            status="ACTIVE",
            started_at=datetime(2026, 6, 1, 0, 0),
            next_billing_date=datetime(2026, 10, 1, 0, 0),
        )
        _get_or_create(
            session,
            Transaction,
            "transaction_id",
            "TX1001",
            customer_id="C1001",
            subscription_id="SUB1001",
            amount=2999.00,
            currency="INR",
            payment_method="CARD",
            status="SUCCESS",
            created_at=datetime(2026, 9, 1, 14, 30),
            refunded=False,
        )
        _get_or_create(
            session,
            Transaction,
            "transaction_id",
            "TX1002",
            customer_id="C1001",
            subscription_id="SUB1001",
            amount=2999.00,
            currency="INR",
            payment_method="CARD",
            status="SUCCESS",
            created_at=datetime(2026, 9, 1, 14, 31),
            refunded=False,
        )
        # A shipped order for C1001 so the order-status / cancel-order demo
        # (blueprint section 36) has something to point at.
        _get_or_create(
            session,
            Order,
            "order_id",
            "ORD1005",
            customer_id="C1001",
            product_name="Wireless Mechanical Keyboard",
            amount=4499.00,
            order_status="SHIPPED",
            shipping_status="IN_TRANSIT",
            created_at=datetime(2026, 9, 5, 9, 0),
            expected_delivery=datetime(2026, 9, 12, 0, 0),
        )

        # --- C1002: duplicate payment above the escalation threshold (₹9,999) ---
        _get_or_create(
            session,
            Customer,
            "customer_id",
            "C1002",
            name="Ananya Iyer",
            email="ananya.iyer@example.com",
            account_status="ACTIVE",
            plan="ENTERPRISE",
            risk_score=0.18,
        )
        _get_or_create(
            session,
            Subscription,
            "subscription_id",
            "SUB1002",
            customer_id="C1002",
            plan="ENTERPRISE",
            amount=9999.00,
            currency="INR",
            status="ACTIVE",
            started_at=datetime(2026, 5, 1, 0, 0),
            next_billing_date=datetime(2026, 10, 1, 0, 0),
        )
        _get_or_create(
            session,
            Transaction,
            "transaction_id",
            "TX1003",
            customer_id="C1002",
            subscription_id="SUB1002",
            amount=9999.00,
            currency="INR",
            payment_method="CARD",
            status="SUCCESS",
            created_at=datetime(2026, 9, 2, 10, 0),
            refunded=False,
        )
        _get_or_create(
            session,
            Transaction,
            "transaction_id",
            "TX1004",
            customer_id="C1002",
            subscription_id="SUB1002",
            amount=9999.00,
            currency="INR",
            payment_method="CARD",
            status="SUCCESS",
            created_at=datetime(2026, 9, 2, 10, 2),
            refunded=False,
        )

        # --- C1003: suspected fraud — ₹48,000 unrecognized transaction ---
        _get_or_create(
            session,
            Customer,
            "customer_id",
            "C1003",
            name="Vikram Nair",
            email="vikram.nair@example.com",
            account_status="ACTIVE",
            plan="PRO",
            risk_score=0.81,
        )
        _get_or_create(
            session,
            Transaction,
            "transaction_id",
            "TX1005",
            customer_id="C1003",
            subscription_id=None,
            amount=48000.00,
            currency="INR",
            payment_method="CARD",
            status="SUCCESS",
            created_at=datetime(2026, 9, 3, 22, 15),
            refunded=False,
        )

        # --- C1004: failed payment ---
        _get_or_create(
            session,
            Customer,
            "customer_id",
            "C1004",
            name="Sneha Reddy",
            email="sneha.reddy@example.com",
            account_status="ACTIVE",
            plan="BASIC",
            risk_score=0.20,
        )
        _get_or_create(
            session,
            Subscription,
            "subscription_id",
            "SUB1004",
            customer_id="C1004",
            plan="BASIC",
            amount=499.00,
            currency="INR",
            status="PAST_DUE",
            started_at=datetime(2026, 7, 1, 0, 0),
            next_billing_date=datetime(2026, 9, 1, 0, 0),
        )
        _get_or_create(
            session,
            Transaction,
            "transaction_id",
            "TX1006",
            customer_id="C1004",
            subscription_id="SUB1004",
            amount=499.00,
            currency="INR",
            payment_method="CARD",
            status="FAILED",
            created_at=datetime(2026, 9, 1, 8, 0),
            refunded=False,
        )

        # --- C1005: cancelled subscription ---
        _get_or_create(
            session,
            Customer,
            "customer_id",
            "C1005",
            name="Arjun Mehta",
            email="arjun.mehta@example.com",
            account_status="ACTIVE",
            plan="PRO",
            risk_score=0.10,
        )
        _get_or_create(
            session,
            Subscription,
            "subscription_id",
            "SUB1005",
            customer_id="C1005",
            plan="PRO",
            amount=2999.00,
            currency="INR",
            status="CANCELLED",
            started_at=datetime(2026, 3, 1, 0, 0),
            next_billing_date=None,
        )

        # --- C1006: delayed order ---
        _get_or_create(
            session,
            Customer,
            "customer_id",
            "C1006",
            name="Priya Desai",
            email="priya.desai@example.com",
            account_status="ACTIVE",
            plan="BASIC",
            risk_score=0.15,
        )
        _get_or_create(
            session,
            Order,
            "order_id",
            "ORD1006",
            customer_id="C1006",
            product_name="USB-C Docking Station",
            amount=3299.00,
            order_status="PROCESSING",
            shipping_status="DELAYED",
            created_at=datetime(2026, 8, 20, 11, 0),
            expected_delivery=datetime(2026, 8, 30, 0, 0),
        )

        # --- C1007: delivered order ---
        _get_or_create(
            session,
            Customer,
            "customer_id",
            "C1007",
            name="Karan Kapoor",
            email="karan.kapoor@example.com",
            account_status="ACTIVE",
            plan="PRO",
            risk_score=0.09,
        )
        _get_or_create(
            session,
            Order,
            "order_id",
            "ORD1007",
            customer_id="C1007",
            product_name="27-inch Monitor",
            amount=15999.00,
            order_status="COMPLETED",
            shipping_status="DELIVERED",
            created_at=datetime(2026, 8, 15, 10, 0),
            expected_delivery=datetime(2026, 8, 22, 0, 0),
        )

        # --- C1008-C1100: bulk-generated customers for demo/eval volume ---
        _seed_bulk_customers(session, random.Random(BULK_CUSTOMER_SEED))

    print(
        "Seed complete: customers C1001-C1007 (hero + edge cases) plus "
        f"C{BULK_CUSTOMER_START}-C{BULK_CUSTOMER_START + BULK_CUSTOMER_COUNT - 1} "
        "(generated) — 100 customers total, with subscriptions, transactions, orders."
    )


if __name__ == "__main__":
    seed()
