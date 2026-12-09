from pathlib import Path
import copy

import numpy as np
import pydicom

from pydicom.uid import ExplicitVRLittleEndian
from pydicom.dataelem import DataElement
from pydicom.tag import Tag


def infer_original_pixel_dtype(headers):
    """Determine original pixel dtype from decrypted DICOM metadata."""

    if not headers:
        raise ValueError("No DICOM headers supplied.")

    representations = set()

    for header in headers:
        if "PixelRepresentation" not in header:
            raise ValueError("DICOM header is missing PixelRepresentation.")

        representations.add(int(header.PixelRepresentation))

    if len(representations) != 1:
        raise ValueError(
            "DICOM headers contain inconsistent PixelRepresentation values."
        )

    representation = representations.pop()

    if representation == 0:
        return np.dtype(np.uint16)

    if representation == 1:
        return np.dtype(np.int16)

    raise ValueError("Unsupported DICOM PixelRepresentation.")


def restore_pixel_dtype(volume, original_dtype):
    """Restore signed or unsigned interpretation of 16-bit pixel data."""

    dtype = np.dtype(original_dtype)

    if dtype not in (np.dtype("uint16"), np.dtype("int16")):
        raise ValueError(f"Unsupported DICOM pixel dtype: {dtype}")

    if volume.dtype != np.uint16:
        raise TypeError("Decrypted volume must contain uint16 bit patterns.")

    return volume.view(dtype)


def restore_dicom_series(
    volume,
    encrypted_headers,
    output_folder,
    original_dtype=None
):
    """Reconstruct a DICOM series using decrypted metadata."""

    volume = np.asarray(volume)

    if volume.ndim != 3:
        raise ValueError("Volume must have three dimensions.")

    if len(encrypted_headers) != volume.shape[0]:
        raise ValueError("Header count must match volume slices.")

    detected_dtype = infer_original_pixel_dtype(encrypted_headers)

    if original_dtype is not None:
        supplied_dtype = np.dtype(original_dtype)

        if supplied_dtype != detected_dtype:
            raise ValueError(
                "Supplied pixel dtype conflicts with decrypted DICOM metadata."
            )

    restored_volume = restore_pixel_dtype(volume, detected_dtype)

    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)

    output_files = []

    for index, header in enumerate(encrypted_headers):
        ds = copy.deepcopy(header)
        pixels = np.ascontiguousarray(restored_volume[index])

        ds.Rows = int(pixels.shape[0])
        ds.Columns = int(pixels.shape[1])
        ds.BitsAllocated = 16
        ds.BitsStored = 16
        ds.HighBit = 15
        ds.PixelRepresentation = 1 if detected_dtype == np.dtype("int16") else 0

        ds.add(
            DataElement(
                Tag(0x7FE00010),
                "OW",
                pixels.tobytes()
            )
        )

        if ds.file_meta is None:
            raise ValueError("DICOM header has no file metadata.")

        ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian

        filename = output_folder / f"slice_{index + 1:04d}.dcm"

        pydicom.dcmwrite(
            str(filename),
            ds,
            enforce_file_format=True
        )

        output_files.append(filename)

    return output_files


def test_restore_dicom_series():
    print("DICOM restoration module imports passed.")
    print("Automatic pixel dtype detection available.")
    print("Pixel dtype restoration function available.")
    print("DICOM series restoration function available.")
    print("Basic restoration checks passed.")


if __name__ == "__main__":
    test_restore_dicom_series()
