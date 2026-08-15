"""
Smart Analytics & Fraud-Alert Dashboard
Mock Data Generator — 5,000 Transactions
=========================================
Generates synthetic but realistic e-commerce data with 3 hidden patterns:
  1. Normal buying behavior
  2. Churn at UPI payment step (step 4 dropoff spike)
  3. Velocity fraud: 1 device → 5 high-value txns in <3 min, different cities

Output: CSV files ready for Supabase import or Streamlit direct load.

Run:
    pip install pandas numpy faker
    python generate_data.py
"""

import uuid
import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from faker import Faker

# ── Reproducibility ────────────────────────────────────────────────────────────
SEED = 42
random.seed(SEED)
np.random.seed(SEED)
fake = Faker("en_IN")
Faker.seed(SEED)

# ── Config ─────────────────────────────────────────────────────────────────────
N_USERS        = 800
N_CHECKOUTS    = 6_000   # more checkouts than txns (funnel drops)
N_TRANSACTIONS = 5_000
N_FRAUD_CLUSTERS = 12    # fraud device clusters to inject

CITIES = [
    ("Mumbai", "Maharashtra"), ("Delhi", "Delhi"), ("Bengaluru", "Karnataka"),
    ("Hyderabad", "Telangana"), ("Chennai", "Tamil Nadu"), ("Pune", "Maharashtra"),
    ("Ahmedabad", "Gujarat"), ("Kolkata", "West Bengal"), ("Jaipur", "Rajasthan"),
    ("Surat", "Gujarat"), ("Lucknow", "Uttar Pradesh"), ("Kochi", "Kerala"),
]

PAYMENT_METHODS  = ["upi", "card_debit", "card_credit", "netbanking", "wallet", "cod"]
PAYMENT_WEIGHTS  = [0.45, 0.20, 0.15, 0.08, 0.08, 0.04]   # UPI dominates India
ACQUISITION_CH   = ["organic", "paid_ads", "referral", "social_media", "email_campaign"]
ACQ_WEIGHTS      = [0.35, 0.25, 0.20, 0.12, 0.08]


# ══════════════════════════════════════════════════════════════════════════════
# 1. USERS
# ══════════════════════════════════════════════════════════════════════════════
def generate_users(n: int) -> pd.DataFrame:
    """Generate realistic user profiles with engagement tiers."""
    rows = []
    base_date = datetime(2023, 1, 1)

    for _ in range(n):
        city, state = random.choice(CITIES)
        signup      = base_date + timedelta(days=random.randint(0, 540))

        # Engagement tier drives last_login gap
        tier = random.choices(["active", "occasional", "churned"], weights=[0.5, 0.3, 0.2])[0]
        if tier == "active":
            last_login = datetime.now() - timedelta(days=random.randint(0, 7))
        elif tier == "occasional":
            last_login = datetime.now() - timedelta(days=random.randint(8, 60))
        else:
            last_login = datetime.now() - timedelta(days=random.randint(61, 400))

        rows.append({
            "id":                   str(uuid.uuid4()),
            "email":                fake.unique.email(),
            "full_name":            fake.name(),
            "phone":                fake.phone_number(),
            "age":                  random.randint(18, 65),
            "gender":               random.choice(["male", "female", "other"]),
            "city":                 city,
            "state":                state,
            "country":              "IN",
            "signup_date":          signup.isoformat(),
            "acquisition_channel":  random.choices(ACQUISITION_CH, ACQ_WEIGHTS)[0],
            "last_login":           last_login.isoformat(),
            "total_orders":         random.randint(0, 50) if tier != "churned" else random.randint(0, 3),
            "lifetime_value":       round(random.uniform(0, 50_000), 2),
            "is_premium":           random.random() < 0.15,
            "is_active":            tier != "churned",
            "risk_score":           round(random.uniform(0, 20), 2),  # normal users low risk
            "is_flagged":           False,
        })

    return pd.DataFrame(rows)


# ══════════════════════════════════════════════════════════════════════════════
# 2. DEVICES
# ══════════════════════════════════════════════════════════════════════════════
def generate_devices(n_normal: int, fraud_device_ids: list) -> pd.DataFrame:
    """Normal devices + known-bad fraud devices."""
    rows = []
    device_types = ["mobile", "desktop", "tablet"]
    type_weights = [0.70, 0.25, 0.05]
    os_map = {
        "mobile":  ["Android 13", "Android 12", "iOS 17", "iOS 16"],
        "desktop": ["Windows 11", "Windows 10", "macOS 14", "Ubuntu 22"],
        "tablet":  ["iPadOS 17", "Android 13"],
    }

    for _ in range(n_normal):
        dtype = random.choices(device_types, type_weights)[0]
        rows.append({
            "id":           str(uuid.uuid4()),
            "device_id":    "dev_" + uuid.uuid4().hex[:16],
            "device_type":  dtype,
            "os":           random.choice(os_map[dtype]),
            "browser":      random.choice(["Chrome 120", "Safari 17", "Firefox 121", "Edge 119"]),
            "is_known_bad": False,
            "first_seen":   (datetime.now() - timedelta(days=random.randint(30, 500))).isoformat(),
            "last_seen":    (datetime.now() - timedelta(days=random.randint(0, 30))).isoformat(),
        })

    # Inject fraud device records
    for fid in fraud_device_ids:
        rows.append({
            "id":           str(uuid.uuid4()),
            "device_id":    fid,
            "device_type":  "mobile",
            "os":           "Android 12",
            "browser":      "Chrome 120",
            "is_known_bad": True,
            "first_seen":   (datetime.now() - timedelta(days=random.randint(1, 10))).isoformat(),
            "last_seen":    datetime.now().isoformat(),
        })

    df = pd.DataFrame(rows)
    return df


# ══════════════════════════════════════════════════════════════════════════════
# 3. CHECKOUTS — with UPI CHURN PATTERN
# ══════════════════════════════════════════════════════════════════════════════
def generate_checkouts(n: int, users_df: pd.DataFrame, all_device_ids: list) -> pd.DataFrame:
    """
    HIDDEN PATTERN 2 — UPI Churn:
    40% of sessions that reach the payment step drop off at step 4 (UPI/OTP).
    Normal drop rate at step 4 would be ~5–8%. The spike is detectable in analytics.
    """
    rows        = []
    user_ids    = users_df["id"].tolist()
    base_date   = datetime(2023, 6, 1)

    # Step drop probability weights (normal)
    #   step 1=cart, 2=address, 3=payment_method, 4=upi_otp, None=completed
    STEP_PROBS_NORMAL = {
        "completed": 0.45,
        1: 0.08,   # drops at cart review
        2: 0.12,   # drops at address entry
        3: 0.10,   # drops at payment method select
        4: 0.25,   # ← ELEVATED for UPI churn pattern (realistic in India: OTP fatigue)
    }

    for i in range(n):
        user_id  = random.choice(user_ids) if random.random() < 0.80 else None  # 20% guest
        device   = random.choice(all_device_ids)
        city, state = random.choice(CITIES)

        start    = base_date + timedelta(
            days=random.randint(0, 450),
            hours=random.randint(8, 23),
            minutes=random.randint(0, 59),
        )
        duration = random.randint(30, 900)   # seconds in session

        # Cart value: log-normal — most carts ₹200–₹3000, occasional large
        cart_val = round(np.random.lognormal(mean=7.5, sigma=0.8), 2)
        cart_val = max(99, min(cart_val, 150_000))

        # Determine drop
        outcome  = random.choices(
            list(STEP_PROBS_NORMAL.keys()),
            weights=list(STEP_PROBS_NORMAL.values())
        )[0]

        step_dropped = None if outcome == "completed" else outcome
        step_reached = step_dropped if step_dropped else 5

        rows.append({
            "id":                       str(uuid.uuid4()),
            "user_id":                  user_id,
            "session_id":               "sess_" + uuid.uuid4().hex[:20],
            "cart_value":               cart_val,
            "item_count":               random.randint(1, 8),
            "step_reached":             step_reached,
            "step_dropped_off":         step_dropped,
            "session_start":            start.isoformat(),
            "session_end":              (start + timedelta(seconds=duration)).isoformat(),
            "session_duration_seconds": duration,
            "device_id":                device,
            "ip_address":               fake.ipv4(),
            "utm_source":               random.choice([None, "google", "facebook", "instagram"]),
            "utm_campaign":             random.choice([None, "summer_sale", "retargeting", "brand"]),
        })

    return pd.DataFrame(rows)


# ══════════════════════════════════════════════════════════════════════════════
# 4. TRANSACTIONS — with VELOCITY FRAUD CLUSTERS
# ══════════════════════════════════════════════════════════════════════════════
def generate_transactions(
    n: int,
    users_df: pd.DataFrame,
    checkouts_df: pd.DataFrame,
    fraud_device_ids: list,
) -> tuple[pd.DataFrame, list]:
    """
    HIDDEN PATTERN 3 — Velocity Fraud:
    Each fraud device fires 5 high-value (₹8k–₹25k) transactions within 3 minutes,
    each from a DIFFERENT city. Normal txn amounts are ₹200–₹5000.
    This is detectable via device_id + timestamp + city variance.
    """
    rows            = []
    fraud_alert_ids = []
    user_ids        = users_df["id"].tolist()
    checkout_ids    = checkouts_df[checkouts_df["step_dropped_off"].isna()]["id"].tolist()
    all_device_ids  = checkouts_df["device_id"].unique().tolist()
    base_date       = datetime(2023, 6, 1)

    # ── Normal transactions ────────────────────────────────────────────────────
    n_fraud_txns = N_FRAUD_CLUSTERS * 5
    n_normal     = n - n_fraud_txns

    for _ in range(n_normal):
        user_id  = random.choice(user_ids)
        city, state = random.choice(CITIES)
        ts       = base_date + timedelta(
            days=random.randint(0, 450),
            hours=random.randint(0, 23),
            minutes=random.randint(0, 59),
        )
        amount   = round(np.random.lognormal(mean=7.2, sigma=0.7), 2)
        amount   = max(50, min(amount, 8000))

        method   = random.choices(PAYMENT_METHODS, PAYMENT_WEIGHTS)[0]
        status   = random.choices(
            ["success", "failed", "pending"],
            weights=[0.82, 0.14, 0.04]
        )[0]

        fraud_score = round(random.uniform(0, 25), 2)

        tid = str(uuid.uuid4())
        rows.append({
            "id":               tid,
            "checkout_id":      random.choice(checkout_ids) if checkout_ids else None,
            "user_id":          user_id,
            "amount":           amount,
            "currency":         "INR",
            "payment_method":   method,
            "payment_gateway":  random.choice(["razorpay", "paytm", "phonepe", "stripe"]),
            "gateway_txn_id":   "gtw_" + uuid.uuid4().hex[:16],
            "status":           status,
            "failure_reason":   "insufficient_funds" if status == "failed" else None,
            "initiated_at":     ts.isoformat(),
            "completed_at":     (ts + timedelta(seconds=random.randint(2, 30))).isoformat() if status != "pending" else None,
            "timestamp":        ts.isoformat(),
            "device_id":        random.choice(all_device_ids),
            "ip_address":       fake.ipv4(),
            "latitude":         round(random.uniform(8.0, 37.0), 6),
            "longitude":        round(random.uniform(68.0, 97.0), 6),
            "city":             city,
            "state":            state,
            "country":          "IN",
            "is_fraud_suspect": False,
            "fraud_score":      fraud_score,
            "fraud_reasons":    None,
            "is_reviewed":      False,
        })

    # ── Fraud velocity clusters ────────────────────────────────────────────────
    for fid in fraud_device_ids:
        # Pick a random user to compromise (account takeover scenario)
        victim_user = random.choice(user_ids)

        # Cluster burst starts at a random point in the dataset window
        burst_start = base_date + timedelta(
            days=random.randint(10, 440),
            hours=random.randint(1, 23),
        )

        # 5 txns, each ≤36 seconds apart → total burst < 3 minutes
        burst_cities = random.sample(CITIES, 5)   # different city each time = impossible travel

        for i in range(5):
            ts      = burst_start + timedelta(seconds=i * random.randint(20, 36))
            city, state = burst_cities[i]
            amount  = round(random.uniform(8_000, 25_000), 2)
            method  = "upi"   # UPI preferred by fraudsters (instant settlement)
            status  = random.choices(["success", "failed"], weights=[0.6, 0.4])[0]

            fraud_score = round(random.uniform(78, 99), 2)
            reasons = ["velocity_attack", "geo_mismatch"]
            if i == 0:
                reasons.append("high_value_new_user")

            tid = str(uuid.uuid4())
            rows.append({
                "id":               tid,
                "checkout_id":      None,
                "user_id":          victim_user,
                "amount":           amount,
                "currency":         "INR",
                "payment_method":   method,
                "payment_gateway":  "razorpay",
                "gateway_txn_id":   "gtw_" + uuid.uuid4().hex[:16],
                "status":           status,
                "failure_reason":   None,
                "initiated_at":     ts.isoformat(),
                "completed_at":     (ts + timedelta(seconds=random.randint(2, 8))).isoformat(),
                "timestamp":        ts.isoformat(),
                "device_id":        fid,
                "ip_address":       fake.ipv4(),
                "latitude":         round(random.uniform(8.0, 37.0), 6),
                "longitude":        round(random.uniform(68.0, 97.0), 6),
                "city":             city,
                "state":            state,
                "country":          "IN",
                "is_fraud_suspect": True,
                "fraud_score":      fraud_score,
                "fraud_reasons":    reasons,
                "is_reviewed":      False,
            })

            fraud_alert_ids.append({
                "transaction_id": tid,
                "user_id":        victim_user,
                "device_id":      fid,
                "fraud_score":    fraud_score,
                "city":           city,
                "amount":         amount,
                "reasons":        reasons,
                "timestamp":      ts.isoformat(),
            })

    df = pd.DataFrame(rows)
    df = df.sample(frac=1, random_state=SEED).reset_index(drop=True)  # shuffle
    return df, fraud_alert_ids


# ══════════════════════════════════════════════════════════════════════════════
# 5. FRAUD ALERTS TABLE
# ══════════════════════════════════════════════════════════════════════════════
def generate_fraud_alerts(fraud_alert_ids: list) -> pd.DataFrame:
    rows = []
    for f in fraud_alert_ids:
        severity = "critical" if f["fraud_score"] > 90 else "high"
        rows.append({
            "id":               str(uuid.uuid4()),
            "alert_type":       "velocity_attack" if "velocity_attack" in f["reasons"] else "geo_mismatch",
            "severity":         severity,
            "transaction_id":   f["transaction_id"],
            "user_id":          f["user_id"],
            "device_id":        f["device_id"],
            "description":      (
                f"Device {f['device_id'][:12]}… attempted ₹{f['amount']:,.0f} txn "
                f"from {f['city']} — fraud score {f['fraud_score']:.0f}/100"
            ),
            "evidence":         str({
                "fraud_score": f["fraud_score"],
                "reasons": f["reasons"],
                "city": f["city"],
                "amount": f["amount"],
            }),
            "status":           "open",
            "created_at":       f["timestamp"],
        })
    return pd.DataFrame(rows)


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════
def main():
    print("🔧 Generating Smart Analytics mock data...")

    # Fraud device fingerprints (pre-create so we can thread them through)
    fraud_device_ids = ["fraud_dev_" + uuid.uuid4().hex[:12] for _ in range(N_FRAUD_CLUSTERS)]

    # 1. Users
    print(f"  → {N_USERS} users...")
    users_df = generate_users(N_USERS)

    # 2. Devices (normal pool + fraud)
    print(f"  → Devices (normal + {N_FRAUD_CLUSTERS} fraud)...")
    all_device_ids_normal = ["dev_" + uuid.uuid4().hex[:16] for _ in range(1_200)]
    devices_df = generate_devices(1_200, fraud_device_ids)

    # 3. Checkouts (funnel data)
    print(f"  → {N_CHECKOUTS} checkouts with UPI churn pattern...")
    all_device_ids = devices_df["device_id"].tolist()
    checkouts_df = generate_checkouts(N_CHECKOUTS, users_df, all_device_ids)

    # 4. Transactions
    print(f"  → {N_TRANSACTIONS} transactions with {N_FRAUD_CLUSTERS} fraud clusters...")
    txns_df, fraud_alert_ids = generate_transactions(
        N_TRANSACTIONS, users_df, checkouts_df, fraud_device_ids
    )

    # 5. Fraud alerts
    print(f"  → {len(fraud_alert_ids)} fraud alert records...")
    alerts_df = generate_fraud_alerts(fraud_alert_ids)

    # ── Save to CSV ────────────────────────────────────────────────────────────
    users_df.to_csv("data/users.csv", index=False)
    devices_df.to_csv("data/devices.csv", index=False)
    checkouts_df.to_csv("data/checkouts.csv", index=False)
    txns_df.to_csv("data/transactions.csv", index=False)
    alerts_df.to_csv("data/fraud_alerts.csv", index=False)

    # ── Summary ────────────────────────────────────────────────────────────────
    print("\n✅ DONE. Files saved to data/")
    print(f"   users.csv          → {len(users_df):,} rows")
    print(f"   devices.csv        → {len(devices_df):,} rows")
    print(f"   checkouts.csv      → {len(checkouts_df):,} rows")
    print(f"   transactions.csv   → {len(txns_df):,} rows")
    print(f"   fraud_alerts.csv   → {len(alerts_df):,} rows")

    # ── Quick sanity checks ────────────────────────────────────────────────────
    print("\n📊 Quick Stats:")
    fraud_count = txns_df["is_fraud_suspect"].sum()
    revenue     = txns_df[txns_df["status"] == "success"]["amount"].sum()
    conv_rate   = (txns_df["status"] == "success").mean() * 100
    upi_drop    = (checkouts_df["step_dropped_off"] == 4).sum()
    upi_drop_pct = upi_drop / len(checkouts_df) * 100

    print(f"   Total Revenue       : ₹{revenue:,.0f}")
    print(f"   Conversion Rate     : {conv_rate:.1f}%")
    print(f"   Fraud Transactions  : {fraud_count} ({fraud_count/len(txns_df)*100:.1f}%)")
    print(f"   UPI Drop (step 4)   : {upi_drop} sessions ({upi_drop_pct:.1f}%) ← hidden pattern")
    print(f"   Fraud Device IDs    : {len(fraud_device_ids)} clusters × 5 txns")


if __name__ == "__main__":
    import os
    os.makedirs("data", exist_ok=True)
    main()
