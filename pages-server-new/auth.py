import os
import streamlit as st
import streamlit_authenticator as stauth
import yaml
from yaml.loader import SafeLoader
from datetime import datetime, timedelta

def _config_mtime(path):
    try:
        return os.path.getmtime(path) if os.path.exists(path) else 0
    except Exception:
        return 0

@st.cache_data
def _load_config_cached(path, mtime=0):
    with open(path, 'r', encoding='utf-8') as file:
        return yaml.load(file, Loader=SafeLoader)

def load_config():
    path = 'data/config_2026_new.yaml'
    return _load_config_cached(path, mtime=_config_mtime(path))

def check_expiry():
    if 'login_time' in st.session_state and 'expiry_minutes' in st.session_state:
        expiry_duration = timedelta(minutes=st.session_state['expiry_minutes'])
        current_time = datetime.now()
        if current_time - st.session_state['login_time'] > expiry_duration:
            st.session_state['authentication_status'] = False
            st.rerun()

def authenticate():
    config = load_config()

    authenticator = stauth.Authenticate(
        config['credentials'],
        config['cookie']['name'],
        config['cookie']['key'],
        config['cookie']['expiry_days'],
        config['pre-authorized']
    )

    name, authentication_status, username = authenticator.login()

    if authentication_status:
        st.session_state['authentication_status'] = True
        st.session_state['name'] = name
        st.session_state['authenticator'] = authenticator
        if 'login_time' not in st.session_state:
            st.session_state['login_time'] = datetime.now()
        if 'expiry_minutes' not in st.session_state:
            st.session_state['expiry_minutes'] = 30
        check_expiry()
        return authenticator, name
    elif authentication_status is False:
        st.error('Username atau password anda keliru')
        return None, None
    elif authentication_status is None:
        st.warning('Silahkan ketik username dan password anda')
        return None, None
