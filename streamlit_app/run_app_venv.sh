#!/bin/bash

# Activate virtual environment and run Streamlit app
source /Users/achintan/Desktop/ProServe/blog/venv/bin/activate

# Change to the streamlit_app directory
cd "$(dirname "$0")"

# Run the Streamlit app
streamlit run strands_medical_app.py --server.port 8501 --server.address localhost
