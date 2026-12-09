import streamlit as st
import secrets

def render():
    st.subheader("Key Management")
    st.write("Generate or upload your 256-bit master key.")

    if st.button("Generate New Key"):
        st.session_state["master_key"] = secrets.token_bytes(32)

    key = st.session_state.get("master_key")

    if key:
        st.success("256-bit key is ready.")
        st.download_button(
            "Download Key (.key)",
            data=key,
            file_name="dicom_master.key",
            mime="application/octet-stream"
        )
        st.warning("Keep this key private. It is not stored in the encrypted package.")

    uploaded = st.file_uploader("Upload an existing key", type=["key"])

    if uploaded:
        uploaded_key = uploaded.getvalue()
        if len(uploaded_key) == 32:
            st.session_state["master_key"] = uploaded_key
            st.success("Valid 256-bit key loaded.")
        else:
            st.error("Invalid key. Expected exactly 32 bytes.")
