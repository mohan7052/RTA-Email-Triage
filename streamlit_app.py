"""
Interactive demo UI for RTA Email Triage System.

Run:
    streamlit run streamlit_app.py
"""

import json
from datetime import datetime, timezone
from typing import Dict, Any, List
from urllib.parse import urlparse, parse_qs

import requests
import streamlit as st
from streamlit_autorefresh import st_autorefresh

API_BASE = "http://localhost:8000/api/triage"

DEMO_EMAILS = [
    {
        "email_id": "demo_001",
        "subject": "Why was my SIP transaction rejected?",
        "sender": "rajesh@example.com",
        "sender_name": "Rajesh Kumar",
        "received": datetime.now(timezone.utc).isoformat(),
        "is_unread": True,
        "has_attachments": False,
        "attachment_names": [],
        "body_text": "My SIP transaction for Rs. 10,000 was rejected. Folio: ABCD123456789. Transaction ID: TXN_20240415_001. Please explain and guide next steps.",
        "body_preview": "My SIP transaction for Rs. 10,000 was rejected. Folio: ABCD123456789...",
    },
    {
        "email_id": "demo_002",
        "subject": "Update my bank account details",
        "sender": "priya@example.com",
        "sender_name": "Priya Sharma",
        "received": datetime.now(timezone.utc).isoformat(),
        "is_unread": True,
        "has_attachments": True,
        "attachment_names": ["cancelled_cheque.pdf"],
        "body_text": "I want to update my registered bank account. Folio: XYZ987654321. New bank account: 1234567890123. Attached cancelled cheque.",
        "body_preview": "I want to update my registered bank account. Folio: XYZ987654321...",
    },
    {
        "email_id": "demo_003",
        "subject": "Legal succession request for folio ABC123",
        "sender": "anil.kumar@example.com",
        "sender_name": "Anil Kumar",
        "received": datetime.now(timezone.utc).isoformat(),
        "is_unread": True,
        "has_attachments": True,
        "attachment_names": ["death_cert.pdf", "will.pdf"],
        "body_text": "My father passed away and I need to claim investments as legal heir. Folio: ABC123456. I have death certificate and succession documents.",
        "body_preview": "My father passed away and I need to claim investments as legal heir...",
    },
]

st.set_page_config(page_title="RTA Triage Studio", page_icon="📧", layout="wide")

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&family=Source+Sans+3:wght@400;600;700&display=swap');

    :root {
        --rta-bg: #f4f6fb;
        --rta-ink: #0d1b2a;
        --rta-muted: #5c677d;
        --rta-brand: #0f4c81;
        --rta-accent: #ff6b35;
        --rta-good: #1b9e77;
        --rta-warn: #e69500;
        --rta-risk: #c53030;
        --cams-blue: #005B9A;
        --cams-orange: #F28C28;
    }

    .stApp {
        background: radial-gradient(circle at 20% 0%, #eef3ff 0%, var(--rta-bg) 45%, #f8f9fb 100%);
    }

    h1, h2, h3, .st-emotion-cache-10trblm, .st-emotion-cache-16idsys {
        font-family: "Space Grotesk", sans-serif !important;
        color: var(--rta-ink);
        letter-spacing: 0.2px;
    }

    h1, .stApp h1, [data-testid="stAppViewContainer"] h1 {
        color: var(--cams-blue) !important;
        font-weight: 700 !important;
    }

    p, label, .stMarkdown, .stText, .stCaption, .st-emotion-cache-ue6h4q {
        font-family: "Source Sans 3", sans-serif !important;
        color: var(--rta-muted);
    }

    .kpi-card {
        border: 1px solid #dfe5ef;
        border-left: 5px solid var(--cams-blue);
        border-radius: 12px;
        padding: 0.8rem 1rem;
        background: #ffffff;
        box-shadow: 0 2px 8px rgba(17, 24, 39, 0.04);
        margin-bottom: 0.4rem;
    }

    .kpi-label {
        color: #4b5563;
        font-size: 0.9rem;
        margin-bottom: 0.25rem;
    }

    .kpi-value {
        color: var(--rta-ink);
        font-size: 1.75rem;
        line-height: 1.1;
        font-weight: 700;
    }

    .badge {
        display: inline-block;
        padding: 0.35rem 0.6rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.3px;
        margin-right: 0.4rem;
        margin-top: 0.1rem;
    }

    .badge-good { background: #e8f7f1; color: var(--rta-good); }
    .badge-warn { background: #fff4de; color: #9a6700; }
    .badge-risk { background: #fde8e8; color: var(--rta-risk); }
    .badge-brand { background: #e6f0fa; color: var(--rta-brand); }

    .kpi-strip {
        border: 1px solid #d7e1ef;
        border-left: 6px solid var(--cams-blue);
        border-radius: 14px;
        padding: 0.85rem 1rem;
        background: linear-gradient(90deg, #f9fbff 0%, #ffffff 55%, #fffaf2 100%);
        margin-bottom: 0.6rem;
    }

    .kpi-strip-title {
        font-family: "Space Grotesk", sans-serif;
        color: #1f2a44;
        font-size: 1.0rem;
        font-weight: 700;
        margin-bottom: 0.25rem;
    }

    .kpi-strip-sub {
        color: #60708d;
        font-size: 0.85rem;
        margin-bottom: 0.2rem;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 0.45rem;
        border-bottom: 1px solid #d8e1ef;
        padding-bottom: 0.2rem;
        flex-wrap: wrap;
    }

    .stTabs [data-baseweb="tab"] {
        border-radius: 10px 10px 0 0;
        padding: 0.55rem 0.9rem;
        background: #edf2fb;
        color: #31405f;
        font-weight: 600;
    }

    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        background: var(--cams-blue);
        color: #ffffff;
    }

    .stTabs [data-baseweb="tab-highlight"] {
        background-color: var(--cams-orange);
        height: 3px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _api_post(path: str, payload: Dict[str, Any] = None, params: Dict[str, Any] = None) -> Dict[str, Any]:
    response = requests.post(
        f"{API_BASE}{path}",
        json=payload,
        params=params,
        timeout=120,
    )
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail") or response.text
        except Exception:
            detail = response.text
        raise RuntimeError(f"{response.status_code} - {detail}")
    return response.json()


def _api_get(path: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
    response = requests.get(f"{API_BASE}{path}", params=params, timeout=60)
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail") or response.text
        except Exception:
            detail = response.text
        raise RuntimeError(f"{response.status_code} - {detail}")
    return response.json()


def _normalize_raw_email(email: Dict[str, Any]) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    return {
        "email_id": email.get("email_id", f"manual_{int(datetime.now(timezone.utc).timestamp())}"),
        "subject": email.get("subject") or "(No Subject)",
        "body_text": email.get("body_text") or email.get("body_preview") or "",
        "sender_email": email.get("sender") or "unknown@example.com",
        "sender_name": email.get("sender_name") or "Unknown",
        "received_date": email.get("received") or now_iso,
        "is_unread": email.get("is_unread", True),
        "has_attachments": email.get("has_attachments", False),
        "attachment_names": email.get("attachment_names", []),
    }


def _score(trace: Dict[str, Any]) -> Dict[str, Any]:
    stages = trace.get("stages", {})
    result = trace.get("result", {})
    classification = stages.get("classification", {})
    compliance = stages.get("compliance_validation", {})
    decision = stages.get("decision_engine", {})

    cls_conf = float(classification.get("confidence_score") or 0.0)
    comp_conf = float(compliance.get("confidence_score") or 0.0)
    risk_level = (result.get("risk_level") or "Medium").lower()

    risk_penalty = 0.35 if risk_level == "high" else (0.18 if risk_level == "medium" else 0.05)
    review_penalty = 0.2 if decision.get("requires_human_review") else 0.0

    automation_readiness = max(0, min(100, int((0.5 * cls_conf + 0.5 * comp_conf - risk_penalty - review_penalty) * 100)))

    return {
        "automation_readiness": automation_readiness,
        "classification_confidence": int(cls_conf * 100),
        "compliance_confidence": int(comp_conf * 100),
        "requires_review": bool(decision.get("requires_human_review") or result.get("requires_human_review")),
        "processing_time": float(result.get("processing_time_seconds") or trace.get("processing_time_seconds") or 0.0),
    }


def _to_kpi_record(trace: Dict[str, Any]) -> Dict[str, Any]:
    result = trace.get("result", {})
    stages = trace.get("stages", {})
    action = (result.get("action") or "").lower()
    compliance_stage = stages.get("compliance_validation", {})

    is_escalated = "escalate" in action or bool(result.get("requires_human_review"))
    is_fcr = not is_escalated and "auto" in action

    return {
        "fcr": is_fcr,
        "compliance_passed": bool(result.get("compliance_check_passed") or compliance_stage.get("passed")),
        "resolution_time": float(result.get("processing_time_seconds") or trace.get("processing_time_seconds") or 0.0),
        "escalated": is_escalated,
    }


def _compute_kpis(history: List[Dict[str, Any]]) -> Dict[str, float]:
    if not history:
        return {
            "fcr": 0.0,
            "compliance_accuracy": 0.0,
            "avg_resolution_time": 0.0,
            "escalation_rate": 0.0,
            "volume": 0,
        }

    total = len(history)
    fcr = (sum(1 for h in history if h.get("fcr")) / total) * 100
    compliance = (sum(1 for h in history if h.get("compliance_passed")) / total) * 100
    avg_time = sum(float(h.get("resolution_time", 0.0)) for h in history) / total
    escalation = (sum(1 for h in history if h.get("escalated")) / total) * 100

    return {
        "fcr": fcr,
        "compliance_accuracy": compliance,
        "avg_resolution_time": avg_time,
        "escalation_rate": escalation,
        "volume": total,
    }


def _kpi_status_class(metric: str, value: float) -> str:
    if metric == "fcr":
        if value >= 70:
            return "good"
        if value >= 50:
            return "warn"
        return "risk"

    if metric == "compliance_accuracy":
        if value >= 95:
            return "good"
        if value >= 85:
            return "warn"
        return "risk"

    if metric == "avg_resolution_time":
        if value <= 3:
            return "good"
        if value <= 6:
            return "warn"
        return "risk"

    if metric == "escalation_rate":
        if value <= 20:
            return "good"
        if value <= 35:
            return "warn"
        return "risk"

    return "warn"


def _status_badge(status_class: str, label: str) -> str:
    return f'<span class="badge badge-{status_class}">{label}</span>'


def _render_cams_kpi_strip(history: List[Dict[str, Any]]):
    k = _compute_kpis(history)

    fcr_state = _kpi_status_class("fcr", k["fcr"])
    comp_state = _kpi_status_class("compliance_accuracy", k["compliance_accuracy"])
    art_state = _kpi_status_class("avg_resolution_time", k["avg_resolution_time"])
    esc_state = _kpi_status_class("escalation_rate", k["escalation_rate"])

    st.markdown(
        """
        <div class="kpi-strip">
            <div class="kpi-strip-title">Operations KPI Snapshot</div>
            <div class="kpi-strip-sub">CAMS-style traffic light: Green = healthy, Amber = watch, Red = action needed</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        _render_kpi("First Contact Resolution (FCR)", f"{k['fcr']:.1f}%", "#005B9A")
        st.markdown(_status_badge(fcr_state, fcr_state.upper()), unsafe_allow_html=True)
    with c2:
        _render_kpi("Compliance Accuracy", f"{k['compliance_accuracy']:.1f}%", "#1b9e77")
        st.markdown(_status_badge(comp_state, comp_state.upper()), unsafe_allow_html=True)
    with c3:
        _render_kpi("Average Resolution Time", f"{k['avg_resolution_time']:.2f}s", "#F28C28")
        st.markdown(_status_badge(art_state, art_state.upper()), unsafe_allow_html=True)
    with c4:
        _render_kpi("Escalation Rate (L1 -> L2)", f"{k['escalation_rate']:.1f}%", "#c53030")
        st.markdown(_status_badge(esc_state, esc_state.upper()), unsafe_allow_html=True)

    st.caption(f"Processed emails in this session: {k['volume']}")


def _risk_badge(risk: str) -> str:
    risk_l = (risk or "Medium").lower()
    if risk_l == "low":
        return '<span class="badge badge-good">LOW RISK</span>'
    if risk_l == "high":
        return '<span class="badge badge-risk">HIGH RISK</span>'
    return '<span class="badge badge-warn">MEDIUM RISK</span>'


def _decision_badge(action: str) -> str:
    action_l = (action or "").lower()
    if "auto" in action_l:
        return '<span class="badge badge-good">AUTO RESPOND</span>'
    if "ask" in action_l:
        return '<span class="badge badge-warn">ASK FOR INFO</span>'
    return '<span class="badge badge-risk">ESCALATE</span>'


def _render_kpi(title: str, value: str, border_color: str = "var(--rta-brand)"):
    st.markdown(
        f"""
        <div class="kpi-card" style="border-left-color:{border_color};">
            <div class="kpi-label">{title}</div>
            <div class="kpi-value">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_trace(trace: Dict[str, Any]):
    stages = trace.get("stages", {})
    result = trace.get("result", {})

    kpis = _score(trace)
    summary = stages.get("summarization", {})
    extraction = stages.get("extraction", {})
    fields = extraction.get("fields", {})
    compliance = stages.get("compliance_validation", {})
    decision = stages.get("decision_engine", {})
    rag = stages.get("rag_retrieval", {})

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        _render_kpi("Automation Readiness", f"{kpis['automation_readiness']}%", "#0f4c81")
    with k2:
        _render_kpi("Classification Confidence", f"{kpis['classification_confidence']}%", "#3b82f6")
    with k3:
        _render_kpi("Compliance Confidence", f"{kpis['compliance_confidence']}%", "#1b9e77")
    with k4:
        _render_kpi("Processing Time", f"{kpis['processing_time']:.2f}s", "#ff6b35")

    st.markdown(
        _decision_badge(result.get("action", ""))
        + _risk_badge(result.get("risk_level", "Medium"))
        + f'<span class="badge badge-brand">ASSIGNED: {(result.get("assigned_team") or "Support Team").upper()}</span>',
        unsafe_allow_html=True,
    )

    if kpis["requires_review"]:
        st.warning("Human review recommended before sending response.")
    else:
        st.success("Safe for assisted response with standard review.")

    overview_tab, entities_tab, compliance_tab, response_tab, technical_tab = st.tabs(
        ["Business Summary", "Customer Details", "Compliance Evidence", "Draft Reply", "Technical Trace"]
    )

    with overview_tab:
        st.subheader("Business Outcome")
        st.write(f"**Category:** {result.get('classification', 'Unknown')}")
        st.write(f"**Recommended Action:** {result.get('action', 'Escalate')}")
        st.write(f"**Reason:** {result.get('decision_reason') or decision.get('reason') or 'Not available'}")
        st.write("**Email Summary**")
        st.write(summary.get("summary") or "No summary generated.")

        breakdown = summary.get("breakdown") or {}
        if breakdown:
            st.write("**Email Breakdown**")
            st.write(f"**Customer Intent:** {breakdown.get('customer_intent') or 'Not available'}")
            asks = breakdown.get("customer_asks") or []
            if asks:
                st.write("**Customer Ask(s):**")
                for ask in asks:
                    st.write(f"- {ask}")

            entities = breakdown.get("identified_entities") or {}
            if entities:
                st.write("**Detected Entities:**")
                for key, value in entities.items():
                    st.write(f"- {key.replace('_', ' ').title()}: {value}")

            missing_info = breakdown.get("missing_information") or []
            if missing_info:
                st.write(f"**Still Missing:** {', '.join(missing_info)}")
        bullets = summary.get("bullet_points") or result.get("bullet_points") or []
        for point in bullets:
            st.write(f"- {point}")

    with entities_tab:
        c1, c2 = st.columns(2)
        with c1:
            st.text_input("Customer Name", value=fields.get("customer_name") or "Not found", disabled=True)
            st.text_input("Folio Number", value=fields.get("folio_number") or "Not found", disabled=True)
            st.text_input("Transaction ID", value=fields.get("transaction_id") or "Not found", disabled=True)
        with c2:
            st.text_input("Phone Number", value=fields.get("phone_number") or "Not found", disabled=True)
            st.text_input("Urgency", value=fields.get("urgency") or "Medium", disabled=True)
            st.text_input("Missing Info", value=", ".join(fields.get("missing_information") or []) or "None", disabled=True)

    with compliance_tab:
        retrieved = rag.get("retrieved_count", 0)
        passed = compliance.get("passed", False)
        st.write(f"**Compliance Chunks Retrieved:** {retrieved}")
        st.write(f"**Compliance Status:** {'Pass' if passed else 'Needs Review'}")

        chunks = rag.get("top_chunks", [])
        if chunks:
            for idx, chunk in enumerate(chunks, start=1):
                st.markdown(f"**Evidence Snippet {idx}**")
                st.info(chunk)
        else:
            st.warning("No compliance references were retrieved. Load compliance documents for stronger validation.")

    with response_tab:
        draft_response = stages.get("response_generation", {}).get("draft_response", "")
        st.text_area(
            "Suggested response draft",
            value=draft_response or "No draft generated.",
            height=220,
            key=f"draft_{trace.get('email_id', 'x')}",
        )
        st.caption("Use this as an assisted draft and approve manually before sending.")

    with technical_tab:
        with st.expander("1) Preprocessing", expanded=False):
            st.json(stages.get("preprocessing", {}))
        with st.expander("2) Classification", expanded=False):
            st.json(stages.get("classification", {}))
        with st.expander("3) Entity Extraction", expanded=False):
            st.json(stages.get("extraction", {}))
        with st.expander("4) Summarization", expanded=False):
            st.json(stages.get("summarization", {}))
        with st.expander("5) Compliance Retrieval", expanded=False):
            st.json(stages.get("rag_retrieval", {}))
        with st.expander("6) Response Generation", expanded=False):
            st.json(stages.get("response_generation", {}))
        with st.expander("7) Compliance Validation", expanded=False):
            st.json(stages.get("compliance_validation", {}))
        with st.expander("8) Decision", expanded=False):
            st.json(stages.get("decision_engine", {}))

    st.download_button(
        "Export Trace JSON",
        data=json.dumps(trace, indent=2, default=str),
        file_name=f"triage_trace_{trace.get('email_id', 'email')}.json",
        mime="application/json",
    )


st.title("RTA Smart Mail Assistant")
st.caption("Business demo: prioritize customer emails, validate against compliance, and produce safe draft responses")
st.info("Outlook Live Mode: Connect mailbox in sidebar, then fetch and analyze real emails.")

if "last_run_status" not in st.session_state:
    st.session_state["last_run_status"] = "No run yet"

if "run_history" not in st.session_state:
    st.session_state["run_history"] = []

if "demo_bootstrap_done" not in st.session_state:
    st.session_state["demo_bootstrap_done"] = False

_render_cams_kpi_strip(st.session_state["run_history"])

with st.sidebar:
    outlook_state = {"initialized": False, "authenticated": False}
    try:
        outlook_state = _api_get("/outlook/status")
    except Exception:
        pass

    if not outlook_state.get("authenticated"):
        st.header("Demo Setup")
        if st.button("Initialize Demo Compliance Data", use_container_width=True):
            try:
                data = _api_post("/demo/bootstrap")
                if data.get("success"):
                    st.success(
                        f"Loaded {data.get('documents_loaded', 0)} docs | Vector chunks: {data.get('vector_count', 0)} | Mode: {data.get('retrieval_mode', 'unknown')}"
                    )
                else:
                    st.warning(
                        f"Bootstrap completed with warnings | Mode: {data.get('retrieval_mode', 'fallback-only')} | {data.get('message', 'Using fallback retrieval')}"
                    )
            except Exception as exc:
                st.error(f"Demo bootstrap failed: {exc}")

    if st.button("Reset KPI Session", use_container_width=True):
        st.session_state["run_history"] = []
        st.session_state["trace_result"] = None
        st.session_state["last_run_status"] = "No run yet"
        st.success("KPI session reset")

    st.header("Connection")
    api_base_input = st.text_input("API Base URL", API_BASE)
    if api_base_input and api_base_input != API_BASE:
        API_BASE = api_base_input.rstrip("/")

    if st.button("Health Check"):
        try:
            health = _api_get("/health")
            st.success(f"API healthy at {health.get('timestamp')}")
        except Exception as exc:
            st.error(f"Health check failed: {exc}")

    st.header("Outlook Connection")

    if st.button("Check Outlook Status", use_container_width=True):
        try:
            status = _api_get("/outlook/status")
            if status.get("authenticated"):
                st.success("Outlook is authenticated")
                try:
                    whoami = _api_get("/outlook/whoami")
                    mailbox = whoami.get("mailbox")
                    if mailbox:
                        st.info(f"Connected mailbox: {mailbox}")
                    else:
                        st.info("Connected mailbox: (mailbox not exposed by Graph profile)")
                except Exception as whoami_exc:
                    st.caption(f"Could not resolve mailbox identity: {whoami_exc}")
            elif status.get("initialized"):
                st.warning("Outlook client initialized but not authenticated")
            else:
                st.info("Outlook client not initialized yet")
            st.caption(f"Token expiry: {status.get('token_expires_at') or 'N/A'}")
        except Exception as exc:
            st.error(f"Status check failed: {exc}")

    st.subheader("Device Code Login (Optional)")
    st.caption("Use only if Azure app has 'Mobile and desktop applications' platform and 'Allow public client flows' enabled.")
    client_id = st.text_input("Azure Client ID", "", key="dc_client_id")
    client_secret = st.text_input("Azure Client Secret", "", type="password", key="dc_client_secret")

    if st.button("Start Device Code Login", use_container_width=True):
        try:
            params = {}
            if client_id:
                params["client_id"] = client_id
            if client_secret:
                params["client_secret"] = client_secret

            dc = _api_post("/auth/outlook/device/start", params=params)
            st.session_state["device_login"] = dc
            st.success("Device code generated")
        except Exception as exc:
            st.error(f"Failed to start device login: {exc}")

    dc_state = st.session_state.get("device_login")
    if dc_state:
        user_code = dc_state.get("user_code", "")
        verify_url = dc_state.get("verification_uri", "https://microsoft.com/devicelogin")
        st.info(f"**Step 1:** Open [{verify_url}]({verify_url})\n\n**Step 2:** Enter code below, then click Complete")
        st.code(user_code, language=None)
        st.caption(dc_state.get("message", ""))

    if st.button("Complete Device Login", use_container_width=True, disabled=not bool(dc_state)):
        try:
            params = {"timeout_seconds": 240}
            if client_id:
                params["client_id"] = client_id
            if client_secret:
                params["client_secret"] = client_secret
            _ = _api_post("/auth/outlook/device/complete", params=params)
            st.success("Device login successful. Outlook is now connected.")
            st.session_state["device_login"] = None
        except Exception as exc:
            st.error(f"Device login not completed: {exc}")

    if st.button("Test Outlook Inbox Access", use_container_width=True):
        try:
            data = _api_get("/outlook/fetch-emails", params={"unread_only": True, "limit": 1})
            st.success(f"Inbox connected. Sample fetched: {data.get('total_fetched', 0)}")
        except Exception as exc:
            st.error(f"Inbox test failed: {exc}")

    with st.expander("Browser OAuth (Recommended)", expanded=True):
        redirect_uri = st.text_input("Redirect URI", "http://localhost:8000/api/triage/auth/outlook/callback")
        st.caption("Register this URI in Azure Portal → App Registrations → Authentication before using.")

        if st.button("Generate Outlook Login URL", use_container_width=True):
            try:
                params = {"redirect_uri": redirect_uri}
                data = _api_post("/auth/outlook/login", params=params)
                st.session_state["auth_url"] = data.get("auth_url", "")
            except Exception as exc:
                st.error(f"Could not generate auth URL: {exc}")

        auth_url = st.session_state.get("auth_url")
        if auth_url:
            st.markdown(f"[Open Microsoft Login]({auth_url})")

        callback_url = st.text_input("Paste callback URL after login", "")
        if st.button("Extract Code From Callback URL", use_container_width=True):
            try:
                parsed = urlparse(callback_url)
                code = parse_qs(parsed.query).get("code", [""])[0]
                if code:
                    st.session_state["auth_code"] = code
                    st.success("Authorization code extracted")
                else:
                    st.warning("No 'code' parameter found in callback URL")
            except Exception as exc:
                st.error(f"Failed to parse callback URL: {exc}")

        auth_code = st.text_input("Authorization Code", st.session_state.get("auth_code", ""))
        if st.button("Exchange Auth Code", use_container_width=True):
            try:
                _ = _api_post("/auth/outlook/callback", params={"code": auth_code, "redirect_uri": redirect_uri})
                st.success("Outlook authentication successful")
            except Exception as exc:
                st.error(f"Token exchange failed: {exc}")

st.subheader("Inbox Control Center")
left, right = st.columns([1, 2])

with left:
    if outlook_state.get("authenticated"):
        st.success("Connected to Outlook. Demo mode hidden.")
        data_source = "Outlook Inbox"
    else:
        data_source = st.radio("Data source", options=["Outlook Inbox", "Demo Inbox"], index=0)
    auto_refresh = st.checkbox("Auto-refresh inbox (15s)", value=False)
    limit = st.slider("Fetch limit", min_value=5, max_value=50, value=15, step=5)
    unread_only = st.checkbox("Unread only", value=True)

    if auto_refresh:
        st_autorefresh(interval=15000, key="inbox_refresh")

    refresh_clicked = st.button("Refresh Inbox", use_container_width=True)

    if (not outlook_state.get("authenticated")) and data_source == "Demo Inbox" and not st.session_state.get("demo_bootstrap_done", False):
        try:
            _ = _api_post("/demo/bootstrap")
            st.session_state["demo_bootstrap_done"] = True
            st.success("Demo compliance knowledge loaded")
        except Exception:
            st.warning("Could not auto-load compliance docs. Use 'Initialize Demo Compliance Data' in sidebar.")

    if refresh_clicked or "inbox_data" not in st.session_state or auto_refresh:
        if data_source == "Outlook Inbox":
            try:
                status = _api_get("/outlook/status")
                if not status.get("initialized"):
                    st.error("Outlook is not initialized. In sidebar: Generate Outlook Login URL, sign in, then Exchange Auth Code.")
                    st.session_state["inbox_data"] = []
                    status = None
                if not status.get("authenticated"):
                    st.warning("Outlook client is initialized but not authenticated yet. Complete OAuth in sidebar before refreshing inbox.")
                    st.session_state["inbox_data"] = []
                    status = None

                if status:
                    inbox = _api_get("/outlook/fetch-emails", params={"unread_only": unread_only, "limit": limit})
                    emails = inbox.get("emails", [])

                    # If unread-only returns nothing, retry once with all messages.
                    if unread_only and not emails:
                        inbox_all = _api_get("/outlook/fetch-emails", params={"unread_only": False, "limit": limit})
                        emails = inbox_all.get("emails", [])
                        if emails:
                            st.info("No unread emails found. Showing recent read emails instead.")

                    st.session_state["inbox_data"] = emails
            except Exception as exc:
                st.error(f"Failed to load Outlook inbox: {exc}")
                st.session_state["inbox_data"] = []
        else:
            st.session_state["inbox_data"] = DEMO_EMAILS[:limit]

    emails: List[Dict[str, Any]] = st.session_state.get("inbox_data", [])
    if not emails:
        st.info("No emails loaded yet.")
    else:
        options = [f"{e.get('subject', '(No Subject)')} | {e.get('sender', '')}" for e in emails]
        selected_idx = st.selectbox("Select email", range(len(options)), format_func=lambda i: options[i])
        st.session_state["selected_email"] = emails[selected_idx]

        if st.button("Analyze Selected Email", type="primary", use_container_width=True):
            try:
                payload = _normalize_raw_email(st.session_state["selected_email"])
                with st.spinner("Running triage trace..."):
                    trace = _api_post("/process-email-trace", payload=payload)
                    st.session_state["trace_result"] = trace
                    st.session_state["run_history"].append(_to_kpi_record(trace))
                    st.session_state["last_run_status"] = (
                        f"Completed at {datetime.now().strftime('%H:%M:%S')} for {payload['email_id']}"
                    )
                st.success("Triage trace completed")
            except Exception as exc:
                st.session_state["last_run_status"] = f"Failed: {exc}"
                st.error(f"Trace failed: {exc}")

with right:
    st.info(f"Run status: {st.session_state.get('last_run_status', 'No run yet')}")

    trace = st.session_state.get("trace_result")
    if trace:
        st.markdown("### Analysis Dashboard")
        _render_trace(trace)
        st.markdown("---")

    selected = st.session_state.get("selected_email")
    if selected:
        st.markdown("### Selected Email")
        st.write(f"**Subject:** {selected.get('subject', '(No Subject)')}")
        st.write(f"**From:** {selected.get('sender', '')}")
        st.write(f"**Received:** {selected.get('received', '-')}")
        st.write(f"**Attachments:** {', '.join(selected.get('attachment_names', [])) or 'None'}")
        st.text_area("Body Preview", value=selected.get("body_text") or selected.get("body_preview") or "", height=180)


