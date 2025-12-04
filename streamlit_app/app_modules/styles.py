"""
Streamlit styling for Medical S3 Vectors app
"""

import streamlit as st

def apply_custom_styles():
    """Apply custom CSS styles to the Streamlit app"""
    st.markdown(
        """
        <style>
        /* Hide Streamlit deployment components */
        .stAppDeployButton {display:none;}
        #MainMenu {visibility: hidden;}
        
        /* Custom medical theme colors */
        .main-header {
            background: linear-gradient(90deg, #1f4e79 0%, #2e7d9a 100%);
            padding: 1rem;
            border-radius: 10px;
            color: white;
            text-align: center;
            margin-bottom: 2rem;
        }
        
        /* Knowledge base status cards */
        .kb-status {
            background: #f0f8ff;
            border-left: 4px solid #1f4e79;
            padding: 1rem;
            margin: 0.5rem 0;
            border-radius: 5px;
        }
        
        /* Medical query cards */
        .query-card {
            background: #f9f9f9;
            border: 1px solid #ddd;
            border-radius: 8px;
            padding: 1rem;
            margin: 0.5rem 0;
        }
        
        /* Response formatting */
        .medical-response {
            background: #ffffff;
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            padding: 1.5rem;
            margin: 1rem 0;
        }
        
        /* ACR guideline highlights */
        .acr-guideline {
            background: #e8f4fd;
            border-left: 4px solid #2196f3;
            padding: 0.8rem;
            margin: 0.5rem 0;
            border-radius: 4px;
        }
        
        /* Patient case highlights */
        .patient-case {
            background: #f3e5f5;
            border-left: 4px solid #9c27b0;
            padding: 0.8rem;
            margin: 0.5rem 0;
            border-radius: 4px;
        }
        
        /* Recommendation highlights */
        .recommendation {
            background: #e8f5e8;
            border-left: 4px solid #4caf50;
            padding: 0.8rem;
            margin: 0.5rem 0;
            border-radius: 4px;
        }
        
        /* Score indicators */
        .score-high { color: #4caf50; font-weight: bold; }
        .score-medium { color: #ff9800; font-weight: bold; }
        .score-low { color: #f44336; font-weight: bold; }
        
        /* Footer styling */
        .footer {
            text-align: center;
            color: #666;
            font-size: 0.9rem;
            margin-top: 2rem;
            padding: 1rem;
            border-top: 1px solid #eee;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

def create_metric_card(title: str, value: str, delta: str = None, help_text: str = None):
    """Create a styled metric card"""
    delta_html = f"<div style='color: #666; font-size: 0.8rem;'>{delta}</div>" if delta else ""
    help_html = f"<div style='color: #999; font-size: 0.7rem; margin-top: 0.5rem;'>{help_text}</div>" if help_text else ""
    
    return f"""
    <div class="kb-status">
        <div style="font-size: 0.9rem; color: #666; margin-bottom: 0.2rem;">{title}</div>
        <div style="font-size: 1.5rem; font-weight: bold; color: #1f4e79;">{value}</div>
        {delta_html}
        {help_html}
    </div>
    """

def format_medical_response(content: str, response_type: str = "general"):
    """Format medical response with appropriate styling"""
    if response_type == "acr":
        return f'<div class="acr-guideline">{content}</div>'
    elif response_type == "patient":
        return f'<div class="patient-case">{content}</div>'
    elif response_type == "recommendation":
        return f'<div class="recommendation">{content}</div>'
    else:
        return f'<div class="medical-response">{content}</div>'

def get_score_class(score: float):
    """Get CSS class for score based on value"""
    if score >= 0.7:
        return "score-high"
    elif score >= 0.4:
        return "score-medium"
    else:
        return "score-low"
