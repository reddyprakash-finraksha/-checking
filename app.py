"""
Smart Analytics & Fraud-Alert Dashboard
With File Upload + Freemium Payment Gate
UPI: 9652292623
"""

import os
import io
import warnings
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from datetime import datetime, timedelta

warnings.filterwarnings("ignore")

# ══════════════════════════════════════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════════════════════════════════════
UPI_ID       = "9652292623@ybl"
UPI_NAME     = "Reddy Prakash"
PRICE        = 499
FREE_UPLOAD_LIMIT = 3
VALID_CODES = [
    "ANALYTICS3295", "ANALYTICS3555", "ANALYTICS3921", "ANALYTICS7224", "ANALYTICS7544",
    "ELITE1519", "ELITE2330", "ELITE3777", "ELITE5857", "ELITE6200",
    "ELITE6358", "ELITE6971", "FINRAK1951", "FINRAK3961", "FINRAK9903",
    "FRAUD3116", "FRAUD4486", "FRAUD4494", "PREMIUM0178", "PREMIUM2497",
    "PREMIUM5854", "PREMIUM9541", "PRO0652", "PRO3798", "PRO6635",
    "PRO8235", "SECURE0990", "SECURE5780", "SECURE6342", "SECURE7138",
    "SMART0392", "SMART1490", "SMART2621", "SMART3922", "SMART6189",
    "SMART7525", "UNLOCK0047", "UNLOCK0470", "UNLOCK1682", "UNLOCK2939",
    "UNLOCK7494", "UNLOCK9364", "UNLOCK9844", "VIP2020", "VIP2352",
    "VIP4040", "VIP5924", "VIP5979", "VIP6657", "VIP7475",
]

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Smart Analytics | Fraud Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&family=Space+Grotesk:wght@400;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Space Grotesk', sans-serif; }
.stApp { background: #0a0e1a; color: #e2e8f0; }
.kpi-card {
    background: linear-gradient(135deg, #1a2035 0%, #0f1623 100%);
    border: 1px solid #2d3748; border-radius: 12px;
    padding: 1.4rem 1.6rem; position: relative; overflow: hidden;
}
.kpi-card::before {
    content: ''; position: absolute; top: 0; left: 0; right: 0; height: 3px;
    background: var(--accent);
}
.kpi-label { font-size: 0.75rem; color: #718096; text-transform: uppercase; letter-spacing: 0.1em; }
.kpi-value { font-family: 'JetBrains Mono', monospace; font-size: 2rem; font-weight: 700; color: #f7fafc; margin: 0.3rem 0; }
.section-header {
    font-size: 1rem; font-weight: 700; color: #a0aec0;
    border-left: 3px solid #4299e1; padding-left: 0.8rem;
    margin: 1.5rem 0 1rem; text-transform: uppercase; letter-spacing: 0.05em;
}
.lock-banner {
    background: linear-gradient(135deg, #1a0f2e, #0f1a2e);
    border: 2px dashed #4299e1; border-radius: 16px;
    padding: 2.5rem; text-align: center; margin: 2rem 0;
}
.lock-banner h2 { color: #f7fafc; font-size: 1.5rem; margin-bottom: 0.5rem; }
.lock-banner p  { color: #718096; margin-bottom: 1.5rem; }
.upi-box {
    background: #0d1220; border: 1px solid #2d3748;
    border-radius: 12px; padding: 1.2rem; margin: 1rem auto;
    max-width: 320px; text-align: center;
}
.upi-id { font-family: 'JetBrains Mono', monospace; font-size: 1.1rem;
    color: #48bb78; font-weight: 700; letter-spacing: 0.05em; }
.free-badge {
    background: #0f2820; border: 1px solid #48bb78; color: #48bb78;
    padding: 4px 12px; border-radius: 20px; font-size: 0.72rem;
    font-weight: 700; display: inline-block; margin-bottom: 1rem;
}
.premium-badge {
    background: #1a102d; border: 1px solid #9f7aea; color: #b794f4;
    padding: 4px 12px; border-radius: 20px; font-size: 0.72rem;
    font-weight: 700; display: inline-block; margin-bottom: 1rem;
}
section[data-testid="stSidebar"] { background: #0d1220; border-right: 1px solid #1e2a3a; }
</style>
""", unsafe_allow_html=True)

PLOT_THEME = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font_color="#a0aec0",
    font_family="Space Grotesk",
)

# ══════════════════════════════════════════════════════════════════════════════
# SESSION STATE
# ══════════════════════════════════════════════════════════════════════════════
if "unlocked" not in st.session_state:
    st.session_state.unlocked = False
if "df" not in st.session_state:
    st.session_state.df = None
if "file_name" not in st.session_state:
    st.session_state.file_name = None
if "upload_count" not in st.session_state:
    st.session_state.upload_count = 0


# ══════════════════════════════════════════════════════════════════════════════
# PARSE UPLOADED FILE
# ══════════════════════════════════════════════════════════════════════════════
def parse_statement(uploaded_file) -> pd.DataFrame:
    name = uploaded_file.name.lower()
    

    try:
        if name.endswith(".csv"):
            df = pd.read_csv(uploaded_file)

        elif name.endswith((".xlsx", ".xls")):
            raw = pd.read_excel(uploaded_file, header=None)
            header_row = 0
            for i, row in raw.iterrows():
                row_str = " ".join(str(v).lower() for v in row.values)
                if ("date" in row_str or "time" in row_str) and \
                   ("amount" in row_str or "debit" in row_str or "credit" in row_str):
                    header_row = i
                    break
            df = pd.read_excel(uploaded_file, header=header_row)
            df = df.dropna(how="all")
            df = df.loc[:, ~df.columns.str.contains("^unnamed", case=False, na=False)]

        elif name.endswith(".pdf"):
            try:
                import pdfplumber, re
                rows = []
                with pdfplumber.open(uploaded_file) as pdf:
                    for page in pdf.pages:
                        text = page.extract_text()
                        if not text:
                            continue
                        lines = text.split("\n")
                        i = 0
                        while i < len(lines):
                            # Match date line like "May 22, 2026"
                            date_match = re.match(r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},\s+\d{4})", lines[i])
                            if date_match:
                                date_str = date_match.group(1)
                                time_str = ""
                                desc = ""
                                txn_type = ""
                                amount = None
                                # Next line has time
                                if i+1 < len(lines):
                                    time_match = re.match(r"(\d{1,2}:\d{2}\s*[ap]m)", lines[i+1].strip(), re.IGNORECASE)
                                    if time_match:
                                        time_str = time_match.group(1)
                                        i += 1
                                # Next line has description + type + amount
                                if i+1 < len(lines):
                                    detail_line = lines[i+1]
                                    amt_match = re.search(r"(DEBIT|CREDIT)\s+₹?([\d,]+)", detail_line, re.IGNORECASE)
                                    if amt_match:
                                        txn_type = amt_match.group(1)
                                        amount = float(amt_match.group(2).replace(",", ""))
                                        desc = detail_line[:amt_match.start()].strip()
                                        i += 1
                                if amount:
                                    rows.append({
                                        "Date": f"{date_str} {time_str}".strip(),
                                        "Transaction Details": desc,
                                        "Type": txn_type,
                                        "Amount (INR)": amount
                                    })
                            i += 1
                if rows:
                    df = pd.DataFrame(rows)
                else:
                    st.error("❌ Could not parse PDF. Please upload the CSV version instead.")
                    return None
            except ImportError:
                st.error("PDF parsing needs: pip install pdfplumber")
                return None
        else:
            st.error("❌ Unsupported file type. Please upload CSV, XLSX, XLS, or PDF.")
            return None
    except Exception as e:
        st.error(f"❌ Failed to parse file: {e}")
        return None

    # ── Normalize ALL special chars (brackets, spaces, etc.) to underscore ────
    df.columns = df.columns.astype(str).str.strip().str.lower().str.replace(r"[^a-z0-9]", "_", regex=True)

    # DEBUG — shows exact column names; remove this line after confirming it works
    st.info("📋 Detected columns: " + str(df.columns.tolist()))

    # ── Amount detection ───────────────────────────────────────────────────────
    AMOUNT_CANDIDATES = [
        "transaction_amount__inr_",   # PhonePe: "Transaction Amount (INR)"
        "transaction_amount_inr_",
        "transaction_amount__rs__",
        "transaction_amount",
        "txn_amount",
        "amount__inr_",
        "amount_inr",
        "amount__rs__",
        "amount",
        "value",
        "net_amount",
        "total_amount",
    ]
    for col in AMOUNT_CANDIDATES:
        if col in df.columns:
            df["amount"] = pd.to_numeric(df[col], errors="coerce").abs()
            break

    # PhonePe sometimes uses separate Debit + Credit columns
    if "amount" not in df.columns:
        debit_col  = next((c for c in df.columns if "debit"  in c), None)
        credit_col = next((c for c in df.columns if "credit" in c), None)
        if debit_col or credit_col:
            debit  = pd.to_numeric(df[debit_col],  errors="coerce").fillna(0) if debit_col  else 0
            credit = pd.to_numeric(df[credit_col], errors="coerce").fillna(0) if credit_col else 0
            df["amount"] = (debit + credit).abs()

    # Last resort: use first numeric column
    if "amount" not in df.columns:
        num_cols = df.select_dtypes(include="number").columns.tolist()
        if num_cols:
            df["amount"] = pd.to_numeric(df[num_cols[0]], errors="coerce").abs()
        else:
            st.error("❌ Cannot find amount column. Columns found: " + ", ".join(df.columns.tolist()))
            return None

    # ── Timestamp detection ────────────────────────────────────────────────────
    TIMESTAMP_CANDIDATES = [
        "date", "transaction_date", "txn_date", "value_date",
        "posting_date", "transaction_date___time", "date___time",
    ]
    if "timestamp" not in df.columns:
        for col in TIMESTAMP_CANDIDATES:
            if col in df.columns:
                df["timestamp"] = pd.to_datetime(df[col], errors="coerce", dayfirst=True)
                break
        else:
            date_cols = [c for c in df.columns if "date" in c or "time" in c]
            if date_cols:
                df["timestamp"] = pd.to_datetime(df[date_cols[0]], errors="coerce", dayfirst=True)
            else:
                df["timestamp"] = pd.date_range(end=datetime.now(), periods=len(df), freq="D")

    # ── Description detection ──────────────────────────────────────────────────
    DESC_CANDIDATES = [
        "transaction_details", "narration", "description",
        "particulars", "remarks", "details", "comment",
        "transaction_id", "utr_no_", "merchant_name",
    ]
    if "description" not in df.columns:
        for col in DESC_CANDIDATES:
            if col in df.columns:
                df["description"] = df[col].astype(str)
                break
        else:
            df["description"] = "N/A"

    # ── Final cleanup ──────────────────────────────────────────────────────────
    df["amount"]    = pd.to_numeric(df["amount"], errors="coerce").abs()
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", dayfirst=True)
    df = df.dropna(subset=["amount"])
    df = df[df["amount"] > 0]

    df["date"]   = df["timestamp"].dt.date
    df["month"]  = df["timestamp"].dt.to_period("M").astype(str)
    df["hour"]   = df["timestamp"].dt.hour.fillna(0).astype(int)
    df["status"] = "success"

    # ── Payment method detection ───────────────────────────────────────────────
    desc = df["description"].astype(str).str.lower()
    df["payment_method"] = "other"
    df.loc[desc.str.contains("upi|gpay|phonepe|paytm|bhim", na=False), "payment_method"] = "upi"
    df.loc[desc.str.contains("neft|rtgs|imps|transfer",      na=False), "payment_method"] = "netbanking"
    df.loc[desc.str.contains("atm|cash",                     na=False), "payment_method"] = "cash"
    df.loc[desc.str.contains("emi|loan",                     na=False), "payment_method"] = "emi"
    df.loc[desc.str.contains("card|swipe|pos",               na=False), "payment_method"] = "card"

    # PhonePe "Type" column overrides description-based detection
    type_col = next((c for c in df.columns if c in ("type", "transaction_type", "txn_type")), None)
    if type_col:
        t = df[type_col].astype(str).str.lower()
        df.loc[t.str.contains("upi",      na=False), "payment_method"] = "upi"
        df.loc[t.str.contains("transfer", na=False), "payment_method"] = "netbanking"
        df.loc[t.str.contains("merchant", na=False), "payment_method"] = "card"

    # ── Fraud score ────────────────────────────────────────────────────────────
    mean_amt = df["amount"].mean()
    std_amt  = df["amount"].std()
    df["fraud_score"]      = ((df["amount"] - mean_amt) / (std_amt + 1)).clip(0, 100).round(2)
    df["is_fraud_suspect"] = df["fraud_score"] > 70

    return df


# ══════════════════════════════════════════════════════════════════════════════
# KPI CARD
# ══════════════════════════════════════════════════════════════════════════════
def kpi(label, value, accent="#4299e1"):
    st.markdown(f"""
    <div class="kpi-card" style="--accent:{accent}">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
    </div>""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# FREE PREVIEW (3 charts only)
# ══════════════════════════════════════════════════════════════════════════════
def render_free_preview(df):
    st.markdown(
        f'<div class="free-badge">✅ FREE PREVIEW — Upload {st.session_state.upload_count}/{FREE_UPLOAD_LIMIT} used</div>',
        unsafe_allow_html=True
    )
    st.markdown('<div class="section-header">Executive Summary</div>', unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    with c1: kpi("Total Transactions", f"{len(df):,}", "#48bb78")
    with c2: kpi("Total Amount", f"₹{df['amount'].sum():,.0f}", "#4299e1")
    with c3: kpi("Avg Transaction", f"₹{df['amount'].mean():,.0f}", "#9f7aea")

    st.markdown("<br>", unsafe_allow_html=True)
    col1, col2 = st.columns(2)

    with col1:
        st.markdown('<div class="section-header">Monthly Spend</div>', unsafe_allow_html=True)
        monthly = df.groupby("month")["amount"].sum().reset_index()
        fig = px.bar(monthly, x="month", y="amount", color_discrete_sequence=["#4299e1"])
        fig.update_layout(**PLOT_THEME, height=280, margin=dict(l=0,r=0,t=10,b=0),
                          xaxis=dict(showgrid=False), yaxis=dict(gridcolor="#1e2a3a"))
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown('<div class="section-header">Payment Method Mix</div>', unsafe_allow_html=True)
        pm = df.groupby("payment_method")["amount"].sum().reset_index()
        fig2 = px.pie(pm, names="payment_method", values="amount", hole=0.55,
                      color_discrete_sequence=px.colors.sequential.Blues_r)
        fig2.update_layout(**PLOT_THEME, height=280, margin=dict(l=0,r=0,t=10,b=0))
        st.plotly_chart(fig2, use_container_width=True)

    st.markdown('<div class="section-header">Recent Transactions (preview)</div>', unsafe_allow_html=True)
    preview = df[["timestamp","amount","payment_method","description"]].head(10).copy()
    preview["timestamp"] = preview["timestamp"].astype(str).str[:10]
    preview["amount"]    = preview["amount"].apply(lambda x: f"₹{x:,.0f}")
    st.dataframe(preview, use_container_width=True, hide_index=True)


# ══════════════════════════════════════════════════════════════════════════════
# PAYMENT GATE
# ══════════════════════════════════════════════════════════════════════════════
def render_payment_gate():
    st.markdown(f"""
    <div class="lock-banner">
        <div style="font-size:2.5rem">🔒</div>
        <h2>Unlock Full Report — ₹{PRICE} One-Time</h2>
        <p>Get fraud alerts, deep analytics, spend patterns, risk score & downloadable report</p>
    </div>
    """, unsafe_allow_html=True)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### What you unlock:")
        st.markdown("""
- 🚨 **Fraud Alert Table** — suspicious transactions highlighted
- 📉 **Spend Pattern Analysis** — where money goes
- ⏰ **Hour-by-hour breakdown** — peak spend times
- 📊 **Risk Score** — per transaction fraud probability
- 📥 **Download CSV** — clean processed data
- 🔄 **Unlimited uploads** — analyze any statement
        """)

    with col2:
        st.markdown("### Pay via UPI:")
        st.markdown(f"""
        <div class="upi-box">
            <div style="font-size:0.75rem;color:#718096;margin-bottom:0.5rem">SCAN & PAY</div>
            <div style="font-size:3rem;margin-bottom:0.5rem">📱</div>
            <div class="upi-id">{UPI_ID}</div>
            <div style="color:#718096;font-size:0.75rem;margin-top:0.4rem">{UPI_NAME}</div>
            <div style="margin-top:1rem;padding:0.8rem;background:#0a1f12;border-radius:8px">
                <div style="font-size:0.7rem;color:#48bb78;font-weight:700">AMOUNT TO PAY</div>
                <div style="font-family:'JetBrains Mono',monospace;font-size:1.5rem;color:#f7fafc;font-weight:700">₹{PRICE}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("**After payment:**")
        st.markdown("WhatsApp screenshot to **9652292623** → get access code")

    st.markdown("---")
    st.markdown("### Already paid? Enter your access code:")
    col_a, col_b = st.columns([3, 1])
    with col_a:
        code = st.text_input("Access Code", placeholder="e.g. SMART0392", label_visibility="collapsed")
    with col_b:
        if st.button("🔓 Unlock", use_container_width=True):
            if code.strip().upper() in VALID_CODES:
                st.session_state.unlocked = True
                st.success("✅ Unlocked! Loading full dashboard...")
                st.rerun()
            else:
                st.error("❌ Invalid code. WhatsApp 9652292623 for help.")


# ══════════════════════════════════════════════════════════════════════════════
# FULL DASHBOARD (premium)
# ══════════════════════════════════════════════════════════════════════════════
def render_full_dashboard(df):
    st.markdown('<div class="premium-badge">⚡ PREMIUM — Full Access</div>', unsafe_allow_html=True)

    st.markdown('<div class="section-header">Executive Summary</div>', unsafe_allow_html=True)
    c1,c2,c3,c4,c5 = st.columns(5)
    with c1: kpi("Total Transactions", f"{len(df):,}", "#48bb78")
    with c2: kpi("Total Amount", f"₹{df['amount'].sum():,.0f}", "#4299e1")
    with c3: kpi("Avg Transaction", f"₹{df['amount'].mean():,.0f}", "#9f7aea")
    with c4: kpi("Highest Txn", f"₹{df['amount'].max():,.0f}", "#f6ad55")
    with c5:
        fraud_n = df["is_fraud_suspect"].sum()
        kpi("Fraud Alerts", f"{int(fraud_n)}", "#fc8181")

    st.markdown("<br>", unsafe_allow_html=True)

    col1, col2 = st.columns([3,2])
    with col1:
        st.markdown('<div class="section-header">Monthly Spend Trend</div>', unsafe_allow_html=True)
        monthly = df.groupby("month")["amount"].sum().reset_index()
        fig = px.area(monthly, x="month", y="amount", color_discrete_sequence=["#4299e1"])
        fig.update_traces(fill="tozeroy", line_width=2)
        fig.update_layout(**PLOT_THEME, height=280, margin=dict(l=0,r=0,t=10,b=0),
                          xaxis=dict(showgrid=False), yaxis=dict(gridcolor="#1e2a3a"))
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown('<div class="section-header">Payment Mix</div>', unsafe_allow_html=True)
        pm = df.groupby("payment_method")["amount"].sum().reset_index()
        fig2 = px.pie(pm, names="payment_method", values="amount", hole=0.55,
                      color_discrete_sequence=px.colors.sequential.Blues_r)
        fig2.update_layout(**PLOT_THEME, height=280, margin=dict(l=0,r=0,t=10,b=0))
        st.plotly_chart(fig2, use_container_width=True)

    col3, col4 = st.columns(2)
    with col3:
        st.markdown('<div class="section-header">Spend by Hour</div>', unsafe_allow_html=True)
        hourly = df.groupby("hour")["amount"].sum().reset_index()
        fig3 = px.bar(hourly, x="hour", y="amount", color_discrete_sequence=["#9f7aea"])
        fig3.update_layout(**PLOT_THEME, height=260, margin=dict(l=0,r=0,t=10,b=0),
                           xaxis=dict(showgrid=False), yaxis=dict(gridcolor="#1e2a3a"))
        st.plotly_chart(fig3, use_container_width=True)

    with col4:
        st.markdown('<div class="section-header">Transaction Size Distribution</div>', unsafe_allow_html=True)
        fig4 = px.histogram(df, x="amount", nbins=30, color_discrete_sequence=["#48bb78"])
        fig4.update_layout(**PLOT_THEME, height=260, margin=dict(l=0,r=0,t=10,b=0),
                           xaxis=dict(showgrid=False), yaxis=dict(gridcolor="#1e2a3a"))
        st.plotly_chart(fig4, use_container_width=True)

    st.markdown('<div class="section-header">🚨 Fraud Alert Transactions</div>', unsafe_allow_html=True)
    fraud_df = df[df["is_fraud_suspect"] == True].copy()
    if len(fraud_df):
        display = fraud_df[["timestamp","amount","payment_method","description","fraud_score"]].copy()
        display["timestamp"]   = display["timestamp"].astype(str).str[:16]
        display["amount"]      = display["amount"].apply(lambda x: f"₹{x:,.0f}")
        display["fraud_score"] = display["fraud_score"].apply(lambda x: f"{x:.0f}/100")
        display.columns        = ["Time","Amount","Method","Description","Risk Score"]
        st.dataframe(display, use_container_width=True, height=300, hide_index=True)
    else:
        st.success("✅ No suspicious transactions detected.")

    st.markdown('<div class="section-header">All Transactions</div>', unsafe_allow_html=True)
    full = df[["timestamp","amount","payment_method","description"]].copy()
    full["timestamp"] = full["timestamp"].astype(str).str[:16]
    full["amount"]    = full["amount"].apply(lambda x: f"₹{x:,.0f}")
    full.columns      = ["Time","Amount","Method","Description"]
    st.dataframe(full, use_container_width=True, height=400, hide_index=True)

    st.markdown("---")
    csv_out = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="📥 Download Processed Data (CSV)",
        data=csv_out,
        file_name="smart_analytics_report.csv",
        mime="text/csv",
    )


# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════
def render_sidebar():
    st.sidebar.markdown("## ⚡ Smart Analytics")
    st.sidebar.markdown("*Bank Statement Analyzer*")
    st.sidebar.markdown("---")

    if st.session_state.unlocked:
        st.sidebar.success("🔓 Premium Unlocked")
        if st.sidebar.button("🔒 Lock / Switch Account"):
            st.session_state.unlocked = False
            st.session_state.df       = None
            st.session_state.upload_count = 0
            st.rerun()
    else:
        remaining = FREE_UPLOAD_LIMIT - st.session_state.upload_count
        st.sidebar.info(f"🆓 Free uploads remaining: {remaining}/{FREE_UPLOAD_LIMIT}")

    st.sidebar.markdown("---")
    st.sidebar.markdown("### 📂 Upload Statement")
    uploaded = st.sidebar.file_uploader(
        "Bank statement",
        type=["csv", "xlsx", "xls", "pdf"],
        label_visibility="collapsed",
    )

    st.sidebar.markdown("---")
    st.sidebar.markdown("**Supported formats:**")
    st.sidebar.markdown("✅ CSV · Excel (.xlsx) · PDF")
    st.sidebar.markdown("**Works with:**")
    st.sidebar.markdown("SBI · HDFC · ICICI · Axis\nGPay · PhonePe · Paytm")
    st.sidebar.markdown("---")
    st.sidebar.markdown(f"**Support:** WhatsApp\n📱 9652292623")

    return uploaded


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════
def main():
    uploaded = render_sidebar()

    if uploaded is None and st.session_state.df is None:
        st.markdown("""
        <div style="text-align:center;padding:3rem 1rem">
            <div style="font-size:3.5rem">⚡</div>
            <h1 style="font-size:2.2rem;font-weight:800;background:linear-gradient(135deg,#60a5fa,#a78bfa,#34d399);
                -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text">
                Smart Analytics
            </h1>
            <p style="color:#4a6080;font-size:1rem;margin-bottom:2rem">
                Upload your bank statement → get instant fraud alerts & spend analytics
            </p>
        </div>
        """, unsafe_allow_html=True)

        c1,c2,c3 = st.columns(3)
        with c1:
            st.markdown("""
            <div style="background:#0d1220;border:1px solid #1e2a3a;border-radius:12px;padding:1.5rem;text-align:center">
                <div style="font-size:2rem">📤</div>
                <div style="font-weight:700;color:#f7fafc;margin:0.5rem 0">Upload Statement</div>
                <div style="font-size:0.8rem;color:#718096">CSV, Excel or PDF from any bank</div>
            </div>""", unsafe_allow_html=True)
        with c2:
            st.markdown("""
            <div style="background:#0d1220;border:1px solid #1e2a3a;border-radius:12px;padding:1.5rem;text-align:center">
                <div style="font-size:2rem">📊</div>
                <div style="font-weight:700;color:#f7fafc;margin:0.5rem 0">See Analytics</div>
                <div style="font-size:0.8rem;color:#718096">Spend patterns, monthly trends</div>
            </div>""", unsafe_allow_html=True)
        with c3:
            st.markdown("""
            <div style="background:#0d1220;border:1px solid #1e2a3a;border-radius:12px;padding:1.5rem;text-align:center">
                <div style="font-size:2rem">🚨</div>
                <div style="font-weight:700;color:#f7fafc;margin:0.5rem 0">Fraud Alerts</div>
                <div style="font-size:0.8rem;color:#718096">Detect suspicious transactions</div>
            </div>""", unsafe_allow_html=True)

        st.markdown("<br><br>", unsafe_allow_html=True)
        st.info("👈 Upload your bank statement from the sidebar to get started")
        return

    if uploaded is not None:
        if st.session_state.file_name != uploaded.name:

            if not st.session_state.unlocked and st.session_state.upload_count >= FREE_UPLOAD_LIMIT:
                st.warning(f"⚠️ Free limit reached! You used {FREE_UPLOAD_LIMIT}/{FREE_UPLOAD_LIMIT} free uploads.")
                render_payment_gate()
                st.stop()

            with st.spinner("Analyzing your statement..."):
                df = parse_statement(uploaded)
                if df is not None:
                    st.session_state.df        = df
                    st.session_state.file_name = uploaded.name
                    if not st.session_state.unlocked:
                        st.session_state.upload_count += 1

    df = st.session_state.df
    if df is None:
        return

    st.markdown(f"**📄 File:** `{st.session_state.file_name}` · **{len(df):,} transactions found**")
    st.markdown("---")

    render_free_preview(df)

    if not st.session_state.unlocked:
        st.markdown("<br>", unsafe_allow_html=True)
        render_payment_gate()
    else:
        st.markdown("<br>", unsafe_allow_html=True)
        render_full_dashboard(df)


if __name__ == "__main__":
    main()