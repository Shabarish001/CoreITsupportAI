import streamlit as st
import requests
import uuid

# Configuration
API_URL = "http://127.0.0.1:8000/api/v1/chat"

st.set_page_config(page_title="CoreIT Support AI", page_icon="🤖", layout="centered")

# Initialize session state for chat history and session ID
if "messages" not in st.session_state:
    st.session_state.messages = []

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

st.title("🤖 CoreIT Support AI")
st.markdown("### Enterprise IT Helpdesk Copilot")
st.info("I can help with password resets, ticket status, and general IT diagnostics.")

# Display chat messages from history on app rerun
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# React to user input
if prompt := st.chat_input("How can I help you today?"):
    # Display user message in chat message container
    st.chat_message("user").markdown(prompt)
    # Add user message to chat history
    st.session_state.messages.append({"role": "user", "content": prompt})

    try:
        # Send request to FastAPI backend
        with st.spinner("Agent is thinking..."):
            response = requests.post(
                API_URL,
                json={
                    "message": prompt,
                    "session_id": st.session_state.session_id,
                    "user_email": "demo_user@example.com"
                }
            )
            response.raise_for_status()
            data = response.json()
            agent_response = data["response"]

        # Display assistant response in chat message container
        with st.chat_message("assistant"):
            st.markdown(agent_response)
        
        # Add assistant response to chat history
        st.session_state.messages.append({"role": "assistant", "content": agent_response})

    except Exception as e:
        st.error(f"Error communicating with backend: {e}")
        st.warning("Make sure the backend is running at http://127.0.0.1:8000")
