import streamlit as st
import tempfile
import zipfile
import secrets
import io
import numpy as np
from pathlib import Path

from src.dicom_io import (
    load_dicom_series,
    select_middle_slices,
    extract_raw_pixels
)
from src.dicom_package import create_package
from src.key_derivation import validate_key_nonce


def _scale(a):
    a = a.astype("float64")
    lo, hi = float(a.min()), float(a.max())
    return ((a - lo) / (hi - lo) * 255).astype("uint8") if hi > lo else np.zeros(a.shape, "uint8")


def render():
    st.subheader("Encrypt DICOM Series")
    st.write("Upload a ZIP file containing one DICOM imaging series.")

    uploaded = st.file_uploader(
        "Upload DICOM ZIP",
        type=["zip"],
        key="dicom_zip_upload"
    )

    if uploaded is not None:
        if st.button("Validate DICOM Series"):
            try:
                with tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir).resolve()

                    with zipfile.ZipFile(uploaded) as archive:
                        for member in archive.infolist():
                            if member.is_dir():
                                continue

                            target = (root / member.filename).resolve()

                            if not target.is_relative_to(root):
                                raise ValueError("Unsafe ZIP path detected.")

                            target.parent.mkdir(parents=True, exist_ok=True)

                            with archive.open(member) as source:
                                with open(target, "wb") as destination:
                                    destination.write(source.read())

                    datasets = load_dicom_series(root)

                    if len(datasets) < 16:
                        raise ValueError(
                            f"Only {len(datasets)} slices found. "
                            "At least 16 are required."
                        )

                    selected = select_middle_slices(datasets, count=16)
                    volume = extract_raw_pixels(selected)

                    if volume.dtype != "uint16":
                        raise ValueError(
                            f"Expected uint16 pixels, received {volume.dtype}."
                        )

                    st.session_state["selected_datasets"] = selected
                    st.session_state["plain_volume"] = volume
                    st.session_state.pop("encrypted_package", None)

                st.success("DICOM validation completed.")

            except Exception as error:
                st.error(f"Validation failed: {error}")
                return

    volume = st.session_state.get("plain_volume")
    datasets = st.session_state.get("selected_datasets")

    if volume is None or datasets is None:
        st.info("Upload and validate a DICOM series to continue.")
        return

    st.divider()
    st.subheader("Validation Results")

    col1, col2, col3 = st.columns(3)
    col1.metric("Selected slices", len(datasets))
    col2.metric("Image dimensions", f"{volume.shape[1]} × {volume.shape[2]}")
    col3.metric("Bit depth", f"{datasets[0].BitsAllocated}-bit")

    st.write(f"Volume shape: `{volume.shape}`")
    st.write(f"Data type: `{volume.dtype}`")
    st.write(f"Modality: `{getattr(datasets[0], 'Modality', 'Unknown')}`")

    st.subheader("Middle Slice Preview")

    preview = volume[len(volume) // 2].astype("float32")
    low, high = float(preview.min()), float(preview.max())

    if high > low:
        preview = ((preview - low) / (high - low) * 255).astype("uint8")
    else:
        preview = preview.astype("uint8")

    st.image(preview, caption="Middle slice preview", width=450)
    st.caption("Display scaling only. Original pixel values remain unchanged.")

    st.divider()
    st.subheader("Encryption")

    master_key = st.session_state.get("master_key")

    if master_key is None:
        st.warning("Generate or upload a 256-bit key in Key Management first.")
        return

    if st.button("Encrypt DICOM Volume", type="primary"):
        try:
            key = bytes(master_key)
            nonce = secrets.token_bytes(16)
            validate_key_nonce(key, nonce)

            with tempfile.TemporaryDirectory() as temp_dir:
                package_path = Path(temp_dir) / "encrypted_dicom.npz"

                create_package(
                    datasets,
                    volume,
                    key,
                    nonce,
                    package_path
                )

                package_bytes = package_path.read_bytes()

            with np.load(io.BytesIO(package_bytes), allow_pickle=False) as pkg:
                cipher = pkg["cipher_volume"]
            idx = [0, len(volume) // 2, len(volume) - 1]
            st.session_state["plain_cipher_pairs"] = [
                (i, _scale(volume[i]), _scale(cipher[i])) for i in idx
            ]
            st.session_state["encrypted_package"] = package_bytes
            st.session_state["encryption_nonce"] = nonce

            st.success("Volume encrypted and package created.")

        except Exception as error:
            st.error(f"Encryption failed: {error}")
            return

    package_bytes = st.session_state.get("encrypted_package")

    if package_bytes:
        st.download_button(
            "Download Encrypted Package (.npz)",
            data=package_bytes,
            file_name="encrypted_dicom_volume.npz",
            mime="application/octet-stream"
        )

        st.success("Encrypted package is ready for download.")

        pairs = st.session_state.get("plain_cipher_pairs")
        if pairs:
            st.subheader("Plain and Cipher Slices")
            for i, plain, cip in pairs:
                a, b = st.columns(2)
                a.image(plain, caption=f"Plain slice {i + 1}", use_container_width=True)
                b.image(cip, caption=f"Cipher slice {i + 1}", use_container_width=True)
            st.caption("Display scaling only.")
        st.caption("Keep your master key separately. It is not included in the package.")
