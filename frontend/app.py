"""Minimal Streamlit chat UI for HBot."""
import sys
import uuid
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from agents.workflow import chat

st.set_page_config(page_title='HBot', page_icon='🏥', layout='centered')
st.markdown('''<style>
.block-container {max-width:850px; padding-top:1.3rem; padding-bottom:5rem;}
.hbot-title {text-align:center;font-size:2.4rem;font-weight:750;}
.hbot-subtitle {text-align:center;color:#888;margin-bottom:1.6rem;}
</style>''', unsafe_allow_html=True)

if 'thread_id' not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if 'messages' not in st.session_state:
    st.session_state.messages = [{'role': 'assistant', 'content':
        'Hello! 👋 I am HBot. I can help you find specialists, register, and manage appointments.'}]
if 'pending' not in st.session_state:
    st.session_state.pending = False

st.markdown('<div class="hbot-title">🏥 HBot</div>'
            '<div class="hbot-subtitle">Your Hospital Assistant</div>',
            unsafe_allow_html=True)
if st.button('New conversation'):
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.pending = False
    st.session_state.messages = [{'role': 'assistant', 'content': 'Hello! How can I help?'}]
    st.rerun()

for item in st.session_state.messages:
    with st.chat_message(item['role'], avatar='🏥' if item['role'] == 'assistant' else '👤'):
        st.write(item['content'])

prompt = st.chat_input('Message HBot...')
if prompt:
    st.session_state.messages.append({'role': 'user', 'content': prompt})
    with st.chat_message('user', avatar='👤'):
        st.write(prompt)
    with st.chat_message('assistant', avatar='🏥'):
        with st.spinner('HBot is thinking...'):
            try:
                response = chat(prompt, st.session_state.thread_id, st.session_state.pending)
                if response.get('pending'):
                    p = response['pending']
                    answer = p.get('summary', 'Confirm this request.') + '\n\n' + p.get('instruction', 'Type CONFIRM or NO.')
                    st.session_state.pending = True
                else:
                    answer = response.get('answer') or 'No response was generated.'
                    st.session_state.pending = False
            except Exception:
                answer = 'Something went wrong while processing your request. Please check the Streamlit terminal for details.'
                st.session_state.pending = False
        st.write(answer)
    st.session_state.messages.append({'role': 'assistant', 'content': answer})
