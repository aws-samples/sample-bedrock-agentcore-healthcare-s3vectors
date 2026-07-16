"""
Healthcare AI Agents - Streamlit Application with Cognito Authentication.

Features:
- Cognito login with role-based access indicators
- Per-role tool visibility (radiologist, billing_specialist, clinician, admin)
- Memory-aware sessions (conversation persists within session)
- AgentCore component status display
"""

import json
import uuid
import sys
import os
from typing import Dict, List

import streamlit as st
from streamlit.logger import get_logger
from dotenv import load_dotenv

load_dotenv()

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from streamlit_app.agent_client import HealthcareAgentClient, AuthenticationError

from app_modules.styles import (
    apply_custom_styles,
    create_metric_card,
    format_medical_response,
    get_score_class,
)

logger = get_logger(__name__)
logger.setLevel("INFO")

# Page config
st.set_page_config(
    page_title="Healthcare AI Agents",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_custom_styles()

HUMAN_AVATAR = os.path.join(os.path.dirname(__file__), "static", "user-profile.svg")
AI_AVATAR = os.path.join(os.path.dirname(__file__), "static", "gen-ai-dark.svg")

# Role-based tool access (mirrors Cedar policy)
ROLE_ACCESS = {
    "radiologist": ["search_medical_guidelines", "validate_radiology_report"],
    "billing_specialist": ["query_medical_billing", "calculate_supply_costs", "check_authorization_requirements"],
    "clinician": ["search_medical_guidelines", "find_similar_patients", "query_medical_billing"],
    "admin": ["search_medical_guidelines", "validate_radiology_report", "find_similar_patients",
              "query_medical_billing", "calculate_supply_costs", "check_authorization_requirements"],
}

ROLE_COLORS = {
    "radiologist": "🔵",
    "billing_specialist": "🟢",
    "clinician": "🟠",
    "admin": "🔴",
}


def initialize_session_state():
    """Initialize session state."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "user_info" not in st.session_state:
        st.session_state.user_info = {}
    if "agent_client" not in st.session_state:
        st.session_state.agent_client = HealthcareAgentClient()


def display_login_page():
    """Display Cognito login form."""
    st.markdown("# 🏥 Healthcare AI Agents")
    st.markdown("*Powered by Amazon Bedrock AgentCore*")
    st.markdown("---")

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("### 🔐 Clinician Login")
        st.markdown("Authenticate with your hospital credentials to access AI-powered clinical tools.")

        with st.form("login_form"):
            username = st.text_input("Email", placeholder="dr.clinician@hospital.example")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign In", use_container_width=True)

            if submitted:
                if not username or not password:
                    st.error("Please enter both email and password.")
                else:
                    try:
                        client = st.session_state.agent_client
                        result = client.authenticate(username, password)
                        st.session_state.authenticated = True
                        st.session_state.user_info = result.get("user_info", {})
                        st.rerun()
                    except AuthenticationError as e:
                        st.error(f"Authentication failed: {e}")
                    except Exception as e:
                        st.error(f"Error: {e}")

        st.markdown("---")
        st.markdown("**Demo accounts:**")
        st.code(
            "dr.radiology@hospital.example / Radiology2026!\n"
            "billing@hospital.example / Billing2026!\n"
            "dr.clinician@hospital.example / Clinician2026!\n"
            "dr.clinician@hospital.example / ClinicianPass123!\n"
            "admin@hospital.example / Admin2026!",
            language=None,
        )

        st.markdown("---")
        st.markdown("**AgentCore Components Active:**")
        cols = st.columns(4)
        cols[0].metric("Memory", "STM+LTM")
        cols[1].metric("Policy", "Cedar")
        cols[2].metric("Identity", "Cognito")
        cols[3].metric("Tools", "6")


def display_role_badge(user_info: dict):
    """Show role badge and accessible tools."""
    role = user_info.get("role", "unknown")
    email = user_info.get("email", "")
    emoji = ROLE_COLORS.get(role, "⚪")
    tools = ROLE_ACCESS.get(role, [])

    st.markdown(
        f"**{emoji} {role.replace('_', ' ').title()}** | {email} | "
        f"Tools: {len(tools)}"
    )


def display_sidebar(user_info: dict):
    """Sidebar with role info, tools, and session management."""
    with st.sidebar:
        role = user_info.get("role", "unknown")
        emoji = ROLE_COLORS.get(role, "⚪")

        st.markdown(f"### {emoji} {role.replace('_', ' ').title()}")
        st.markdown(f"*{user_info.get('email', '')}*")
        st.markdown(f"Department: {user_info.get('department', 'N/A')}")

        st.markdown("---")

        # Accessible tools
        st.markdown("### 🔧 Your Tools")
        tools = ROLE_ACCESS.get(role, [])
        for tool in tools:
            st.markdown(f"✅ `{tool}`")

        # Blocked tools
        all_tools = set()
        for t_list in ROLE_ACCESS.values():
            all_tools.update(t_list)
        blocked = all_tools - set(tools)
        if blocked:
            st.markdown("### 🚫 Restricted")
            for tool in sorted(blocked):
                st.markdown(f"❌ `{tool}`")

        st.markdown("---")

        # AgentCore status
        st.markdown("### 🧠 AgentCore Components")
        st.markdown("- ✅ Runtime (deployed)")
        st.markdown("- ✅ Memory (STM + LTM)")
        st.markdown("- ✅ Policy (Cedar enforced)")
        st.markdown("- ✅ Code Interpreter")
        st.markdown("- ✅ Identity (Cognito)")
        st.markdown("- ✅ Observability (OTEL)")
        st.markdown("- ✅ Gateway (MCP tools)")
        st.markdown("- ✅ Evaluations")

        st.markdown("---")

        # Session controls
        st.markdown("### 📋 Session")
        st.text(f"ID: {st.session_state.session_id[:8]}...")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔄 New"):
                st.session_state.session_id = str(uuid.uuid4())
                st.session_state.messages = []
                st.rerun()
        with col2:
            if st.button("🚪 Logout"):
                st.session_state.authenticated = False
                st.session_state.user_info = {}
                st.session_state.messages = []
                st.rerun()

        st.markdown("---")

        # Sample queries based on role
        st.markdown("### 💡 Try Asking")
        samples = _get_role_samples(role)
        for label, query in samples.items():
            if st.button(label, key=f"sample_{label}"):
                st.session_state.sample_query = query


def _get_role_samples(role: str) -> dict:
    """Get sample queries relevant to the user's role."""
    base = {
        "radiologist": {
            "📋 ACR Chest Guidelines": "What are the ACR appropriateness criteria for routine chest X-ray?",
            "🔍 Validate Report": "Validate: Normal cardiomediastinal silhouette with clear lungs bilaterally.",
        },
        "billing_specialist": {
            "💰 Sterile Water Code": "What is the billing code for sterile water in nebulizer treatments?",
            "📊 COPD Supply Costs": "Calculate monthly cost for COPD nebulizer supplies",
            "🔒 Prior Auth Check": "Does oxygen concentrator equipment require prior authorization?",
        },
        "clinician": {
            "📋 Imaging Guidelines": "What imaging is appropriate for pediatric chest pain?",
            "👥 Similar Patients": "Find patients similar to a 65-year-old male with diabetes",
            "💰 Oxygen Therapy Cost": "What is the billing code for oxygen therapy equipment?",
        },
        "admin": {
            "🔄 Multi-Agent": "I was diagnosed with COPD, what supplies will I need and what will they cost?",
            "📋 ACR Guidelines": "What are ACR criteria for routine chest X-ray on admission?",
            "👥 Patient Search": "Find pediatric patients with respiratory conditions",
        },
    }
    return base.get(role, base["clinician"])


def display_chat(user_info: dict):
    """Main chat interface."""
    role = user_info.get("role", "unknown")
    display_role_badge(user_info)

    st.markdown("---")

    # Display chat history
    for message in st.session_state.messages:
        avatar = HUMAN_AVATAR if message["role"] == "user" else AI_AVATAR
        with st.chat_message(message["role"], avatar=avatar):
            if message["role"] == "assistant":
                st.markdown(format_medical_response(message["content"]), unsafe_allow_html=True)
            else:
                st.markdown(message["content"])

    # Handle sample query from sidebar
    if hasattr(st.session_state, "sample_query"):
        query = st.session_state.sample_query
        del st.session_state.sample_query
        _process_query(query)
        st.rerun()

    # Chat input
    if prompt := st.chat_input(f"Ask a question ({role})..."):
        _process_query(prompt)


def _process_query(query: str):
    """Process a query through the agent."""
    st.session_state.messages.append({"role": "user", "content": query})

    client = st.session_state.agent_client
    try:
        with st.spinner("🤖 Healthcare agents processing..."):
            response = client.query(query, st.session_state.session_id)
    except Exception as e:
        response = f"❌ Error: {str(e)}"

    st.session_state.messages.append({"role": "assistant", "content": response})
    st.rerun()


def main():
    """Main application entry point."""
    logo_path = os.path.join(os.path.dirname(__file__), "static", "agentcore-service-icon.png")
    if os.path.exists(logo_path):
        st.logo(logo_path, size="large")

    initialize_session_state()

    if not st.session_state.authenticated:
        display_login_page()
    else:
        user_info = st.session_state.user_info
        st.title("🏥 Healthcare AI Agents")
        display_sidebar(user_info)
        display_chat(user_info)

        # Footer
        st.markdown("---")
        st.caption(
            "⚠️ For educational purposes only. Always consult healthcare professionals. "
            "Powered by Amazon Bedrock AgentCore."
        )


if __name__ == "__main__":
    main()
