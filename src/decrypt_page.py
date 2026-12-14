import streamlit as st
import tempfile
import zipfile
import io
import hashlib
import numpy as np

from pathlib import Path
from src.dicom_package import restore_package
from src.dicom_restore import restore_dicom_series
from src.dicom_io import load_dicom_series, select_middle_slices, extract_raw_pixels


def _scale(a):
    a = a.astype("float64")
    lo, hi = float(a.min()), float(a.max())
    return ((a - lo) / (hi - lo) * 255).astype("uint8") if hi > lo else np.zeros(a.shape, "uint8")


def _sha(a):
    a = np.asarray(a)
    if a.dtype == np.int16:
        a = a.view(np.uint16)
    return hashlib.sha256(np.ascontiguousarray(a.astype(np.uint16, copy=False)).tobytes()).hexdigest()


def render():
    st.subheader("Decrypt Encrypted DICOM Package")

    package_file = st.file_uploader(
        "Upload encrypted package (.npz)",
        type=["npz"],
        key="decrypt_package"
    )

    key_file = st.file_uploader(
        "Upload matching master key (.key)",
        type=["key"],
        key="decrypt_key"
    )

    original_zip = st.file_uploader(
        "Optional: upload the original DICOM ZIP for the lossless check",
        type=["zip"],
        key="decrypt_original"
    )

    if package_file is None or key_file is None:
        st.info("Upload both the encrypted package and its matching key.")
        return

    if st.button("Decrypt and Restore DICOM", type="primary"):
        try:
            key = key_file.getvalue()

            if len(key) != 32:
                raise ValueError("Invalid key. Expected exactly 32 bytes.")

            with tempfile.TemporaryDirectory() as temp_dir:
                temp = Path(temp_dir)
                package_path = temp / "encrypted_package.npz"
                output_folder = temp / "restored_dicom"

                package_path.write_bytes(package_file.getvalue())

                # Verify integrity and decrypt volume and headers.
                volume, headers = restore_package(package_path, key)

                output_folder.mkdir()

                restore_dicom_series(
                    volume,
                    headers,
                    output_folder
                )

                dicom_files = sorted(output_folder.glob("*.dcm"))

                if len(dicom_files) != len(headers):
                    raise ValueError(
                        "Restored DICOM file count does not match header count."
                    )

                # Create ZIP in memory before temporary files disappear.
                zip_buffer = io.BytesIO()

                with zipfile.ZipFile(
                    zip_buffer,
                    "w",
                    compression=zipfile.ZIP_DEFLATED
                ) as archive:
                    for file in dicom_files:
                        archive.write(file, arcname=file.name)

                zip_bytes = zip_buffer.getvalue()

                idx = [0, len(volume) // 2, len(volume) - 1]
                st.session_state["decrypted_slices"] = [(i, _scale(np.asarray(volume[i]))) for i in idx]
                st.session_state["lossless_check"] = None

                if original_zip is not None:
                    root = (temp / "original").resolve()
                    root.mkdir()
                    with zipfile.ZipFile(original_zip) as archive:
                        for member in archive.infolist():
                            if member.is_dir():
                                continue
                            target = (root / member.filename).resolve()
                            if not target.is_relative_to(root):
                                raise ValueError("Unsafe ZIP path detected.")
                            target.parent.mkdir(parents=True, exist_ok=True)
                            target.write_bytes(archive.read(member))
                    orig = extract_raw_pixels(select_middle_slices(load_dicom_series(root), count=len(volume)))
                    h0, h1 = _sha(orig), _sha(volume)
                    st.session_state["lossless_check"] = (h0, h1, h0 == h1)

            st.session_state["restored_dicom_zip"] = zip_bytes
            st.session_state["restored_slice_count"] = len(headers)

            st.success("Integrity check passed. DICOM restoration completed.")

        except Exception as error:
            st.session_state.pop("restored_dicom_zip", None)
            st.error(f"Decryption failed: {error}")
            return

    restored_zip = st.session_state.get("restored_dicom_zip")

    if restored_zip:
        st.metric(
            "Restored DICOM slices",
            st.session_state["restored_slice_count"]
        )

        slices = st.session_state.get("decrypted_slices")
        if slices:
            st.subheader("Decrypted Slices")
            cols = st.columns(len(slices))
            for col, (i, img) in zip(cols, slices):
                col.image(img, caption=f"Decrypted slice {i + 1}", use_container_width=True)
            st.caption("Display scaling only.")

        check = st.session_state.get("lossless_check")
        if check:
            h0, h1, same = check
            st.subheader("Lossless Check (SHA-256)")
            st.write(f"Original: `{h0}`")
            st.write(f"Decrypted: `{h1}`")
            (st.success if same else st.error)("Hashes are identical." if same else "Hashes differ.")

        st.download_button(
            "Download Restored DICOM Series (.zip)",
            data=restored_zip,
            file_name="restored_dicom_series.zip",
            mime="application/zip"
        )
