import streamlit as st
import tempfile
import zipfile
import io

from pathlib import Path
from src.dicom_package import restore_package
from src.dicom_restore import restore_dicom_series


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

            st.session_state["restored_dicom_zip"] = zip_bytes
            st.session_state["restored_slice_count"] = len(headers)

            st.success("Integrity verification passed. DICOM restoration completed.")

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

        st.download_button(
            "Download Restored DICOM Series (.zip)",
            data=restored_zip,
            file_name="restored_dicom_series.zip",
            mime="application/zip"
        )
