import json
import time
import uuid
import sys
import os
from typing import Dict, List
import boto3
import streamlit as st
from streamlit.logger import get_logger
import pandas as pd
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import agent client
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from agent_client import HealthcareAgentClient

from app_modules.styles import apply_custom_styles, create_metric_card, format_medical_response, get_score_class

logger = get_logger(__name__)
logger.setLevel("INFO")

# Initialize agent client
agent_client = HealthcareAgentClient()

# Page config
st.set_page_config(
    page_title="Medical Strands AgentCore Knowledge Base",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Apply custom styles
apply_custom_styles()

# Header with mode indicator
col1, col2 = st.columns([3, 1])
with col1:
    st.title("🏥 Medical AI Knowledge Base")
    st.markdown("*Powered by Healthcare AI Agents*")

with col2:
    mode = agent_client.get_mode()
    if mode == 'agentcore':
        st.success(f"🚀 AgentCore Mode")
    else:
        st.info(f"💻 Local Mode")

HUMAN_AVATAR = os.path.join(os.path.dirname(__file__), "static", "user-profile.svg")
AI_AVATAR = os.path.join(os.path.dirname(__file__), "static", "gen-ai-dark.svg")

def initialize_session_state():
    """Initialize session state variables"""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())

def display_header():
    """Display main header"""
    st.markdown(
        """
        <div class="main-header">
            <h1>🏥 Medical Strands AgentCore Knowledge Base</h1>
            <p>Multi-agent AI system for ACR guidelines and medical decision support using FHIR Patient Data</p>
        </div>
        """,
        unsafe_allow_html=True
    )

def display_sidebar():
    """Display sidebar with metrics and sample queries"""
    with st.sidebar:
        st.markdown("### 📊 System Status")
        
        # Agent status metrics
        col1, col2 = st.columns(2)
        with col1:
            st.markdown(create_metric_card("🤖", "Active Agents", "3"), unsafe_allow_html=True)
        with col2:
            st.markdown(create_metric_card("🔍", "Vector Indexes", "3"), unsafe_allow_html=True)
        
        st.markdown("---")
        
        # Agent capabilities
        st.markdown("### 🎯 Agent Capabilities")
        st.markdown("""
        **🏥 ACR Guidelines Agent**
        - ACR guideline compliance & radiology validation
        - Evidence-based recommendations
        - Medical imaging protocols
        
        **👥 Patient Similarity**
        - FHIR data analysis
        - Clinical pattern matching
        - Treatment history comparison
        
        **💰 Medical Billing**
        - CPT code lookup & validation
        - Cost analysis & fee schedules
        - Prior authorization requirements
        
        **🎛️ Medical Supervisor**
        - Multi-agent coordination
        - Consolidated responses
        - Intelligent query routing
        """)
        
        st.markdown("---")
        
        # Session management
        st.markdown("### 🔧 Session Management")
        st.text(f"Session ID: {st.session_state.session_id[:8]}...")
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔄 New Session"):
                st.session_state.session_id = str(uuid.uuid4())
                st.session_state.messages = []
                st.rerun()
        
        with col2:
            if st.button("🗑️ Clear Chat"):
                st.session_state.messages = []
                st.rerun()
        
        st.markdown("---")
        
        # Sample queries
        st.markdown("### 💡 Sample Queries")
        
        sample_queries = {
            "🏥 ACR Guidelines": """What are the ACR appropriateness criteria for routine chest X-ray on hospital admission for patients without cardiopulmonary symptoms?""",
            
            "👥 Patient Similarity": """Find similar patients to a 65-year-old male with diabetes type 2, hypertension, and recent MI on metformin and lisinopril.""",
            
            "💰 Medical Billing": """What is the billing code and fee for sterile water used in nebulizer treatments for COPD patients?""",
            
            "🎛️ Multi-Agent Query": """I was diagnosed with COPD, what supplies will I need and what will they cost?"""
        }
        
        for query_type, query_text in sample_queries.items():
            if st.button(query_type, key=f"sample_{query_type}"):
                st.session_state.sample_query = query_text

def process_medical_query(query: str) -> str:
    """Process medical query using Strands AgentCore supervisor"""
    try:
        with st.spinner("🤖 Medical agents analyzing your query..."):
            response = agent_client.query(query, st.session_state.session_id)
            return response
    except Exception as e:
        logger.error(f"Error processing query: {e}")
        return f"Error processing medical query: {str(e)}"

def display_chat_interface():
    """Display chat interface"""
    # Display chat messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"], avatar=HUMAN_AVATAR if message["role"] == "user" else AI_AVATAR):
            if message["role"] == "assistant":
                st.markdown(format_medical_response(message["content"]), unsafe_allow_html=True)
            else:
                st.markdown(message["content"])
    
    # Handle sample query
    if hasattr(st.session_state, 'sample_query'):
        query = st.session_state.sample_query
        del st.session_state.sample_query
        
        # Add user message
        st.session_state.messages.append({"role": "user", "content": query})
        with st.chat_message("user", avatar=HUMAN_AVATAR):
            st.markdown(query)
        
        # Process and add assistant response
        response = process_medical_query(query)
        st.session_state.messages.append({"role": "assistant", "content": response})
        with st.chat_message("assistant", avatar=AI_AVATAR):
            st.markdown(format_medical_response(response), unsafe_allow_html=True)
        
        st.rerun()
    
    # Chat input
    if prompt := st.chat_input("Ask about ACR guidelines, radiology validation, patient similarity, or medical billing..."):
        # Add user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar=HUMAN_AVATAR):
            st.markdown(prompt)
        
        # Process and add assistant response
        response = process_medical_query(prompt)
        st.session_state.messages.append({"role": "assistant", "content": response})
        with st.chat_message("assistant", avatar=AI_AVATAR):
            st.markdown(format_medical_response(response), unsafe_allow_html=True)

def main():
    """Main application"""
    # Add logo with correct path
    logo_path = os.path.join(os.path.dirname(__file__), "static", "agentcore-service-icon.png")
    st.logo(logo_path, size="large")
    
    initialize_session_state()
    display_header()
    display_sidebar()
    
    # Main content area
    st.markdown("### 💬 Medical AI Assistant")
    st.markdown("Ask questions about ACR guidelines, radiology validation, patient similarity, or medical billing. The system will automatically coordinate the appropriate specialized agents.")
    
    display_chat_interface()
    
    # Footer
    st.markdown("---")
    st.markdown(
        """
        <div style='text-align: center; color: #666; font-size: 0.8em;'>
            Powered by Strands AgentCore • Medical Knowledge Base System<br>
            ⚠️ For educational purposes only. Always consult healthcare professionals for medical decisions.
        </div>
        """,
        unsafe_allow_html=True
    )

if __name__ == "__main__":
    main()
