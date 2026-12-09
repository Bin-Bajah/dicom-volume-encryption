import io
import os
import copy

import numpy as np
import pydicom

from pydicom.filewriter import dcmwrite


PIXEL_METADATA_FIELDS = (
    "Rows",
    "Columns",
    "BitsAllocated",
    "BitsStored",
    "HighBit",
    "PixelRepresentation",
    "SamplesPerPixel",
)


def validate_dicom_series(datasets):
    """Validate that all datasets belong to one consistent DICOM series."""

    if not datasets:
        raise ValueError("No DICOM datasets supplied.")

    series_uids = {str(ds.SeriesInstanceUID) for ds in datasets}
    if len(series_uids) != 1:
        raise ValueError("Multiple DICOM series detected.")

    study_uids = {
        str(ds.StudyInstanceUID)
        for ds in datasets
        if "StudyInstanceUID" in ds
    }
    if len(study_uids) != 1 or any(
        "StudyInstanceUID" not in ds for ds in datasets
    ):
        raise ValueError("Missing or inconsistent StudyInstanceUID.")

    instance_numbers = [int(ds.InstanceNumber) for ds in datasets]

    if len(instance_numbers) != len(set(instance_numbers)):
        raise ValueError("Duplicate DICOM InstanceNumber detected.")

    reference = datasets[0]

    for field in PIXEL_METADATA_FIELDS:
        if field not in reference:
            raise ValueError(f"Missing required DICOM field: {field}")

    reference_metadata = {
        field: int(reference.get(field))
        for field in PIXEL_METADATA_FIELDS
    }

    if reference_metadata["BitsAllocated"] != 16:
        raise ValueError("Only 16-bit DICOM images are supported.")

    if reference_metadata["SamplesPerPixel"] != 1:
        raise ValueError("Only single-channel DICOM images are supported.")

    if reference_metadata["PixelRepresentation"] not in (0, 1):
        raise ValueError("Unsupported PixelRepresentation.")

    if reference_metadata["BitsStored"] > 16:
        raise ValueError("BitsStored cannot exceed 16.")

    if reference_metadata["HighBit"] >= 16:
        raise ValueError("HighBit cannot exceed 15.")

    for index, ds in enumerate(datasets):
        for field, expected in reference_metadata.items():
            if field not in ds:
                raise ValueError(
                    f"Slice {index + 1} is missing {field}."
                )

            actual = int(ds.get(field))

            if actual != expected:
                raise ValueError(
                    f"Inconsistent {field} in slice {index + 1}."
                )

    return True


def load_dicom_series(folder_path):
    """Load and sort DICOM files belonging to one series."""

    datasets = []

    for filename in os.listdir(folder_path):
        filepath = os.path.join(folder_path, filename)

        if not os.path.isfile(filepath):
            continue

        try:
            ds = pydicom.dcmread(filepath, force=False)

            if "PixelData" not in ds:
                continue

            if "InstanceNumber" not in ds:
                continue

            if "SeriesInstanceUID" not in ds:
                continue

            datasets.append(ds)

        except Exception:
            continue

    if not datasets:
        raise ValueError("No valid DICOM image files were found.")

    datasets.sort(key=lambda ds: int(ds.InstanceNumber))

    validate_dicom_series(datasets)

    return datasets


def select_middle_slices(datasets, count=16):
    """Select consecutive middle slices."""

    if count <= 0:
        raise ValueError("Slice count must be positive.")

    if len(datasets) < count:
        raise ValueError(f"At least {count} slices are required.")

    start = (len(datasets) - count) // 2

    return datasets[start:start + count]


def get_original_pixel_dtype(datasets):
    """Determine the original signed or unsigned pixel type."""

    if not datasets:
        raise ValueError("No DICOM datasets supplied.")

    representations = {
        int(ds.PixelRepresentation)
        for ds in datasets
    }

    if len(representations) != 1:
        raise ValueError(
            "All slices must have matching PixelRepresentation."
        )

    representation = representations.pop()

    if representation == 0:
        return np.dtype(np.uint16)

    if representation == 1:
        return np.dtype(np.int16)

    raise ValueError("Unsupported PixelRepresentation.")


def extract_raw_pixels(datasets):
    """Extract raw pixels without rescaling or windowing."""

    validate_dicom_series(datasets)

    original_dtype = get_original_pixel_dtype(datasets)

    reference_shape = (
        int(datasets[0].Rows),
        int(datasets[0].Columns)
    )

    pixel_arrays = []

    for ds in datasets:

        if "TransferSyntaxUID" in ds.file_meta:
            if ds.file_meta.TransferSyntaxUID.is_compressed:
                ds.decompress()

        pixels = ds.pixel_array

        if pixels.ndim != 2:
            raise ValueError(
                "Only 2D single-frame DICOM slices are supported."
            )

        if pixels.shape != reference_shape:
            raise ValueError("All slices must have matching dimensions.")

        if original_dtype == np.dtype(np.int16):
            if pixels.dtype != np.int16:
                raise TypeError(
                    f"Expected int16 pixels, received {pixels.dtype}."
                )

            pixels = pixels.view(np.uint16)

        else:
            if pixels.dtype != np.uint16:
                raise TypeError(
                    f"Expected uint16 pixels, received {pixels.dtype}."
                )

        pixel_arrays.append(pixels)

    return np.stack(pixel_arrays, axis=0)


def serialize_dicom_header(dataset):
    """Serialize DICOM metadata without pixel data."""

    header = copy.deepcopy(dataset)

    for element in (
        "PixelData",
        "FloatPixelData",
        "DoubleFloatPixelData"
    ):
        if element in header:
            del header[element]

    buffer = io.BytesIO()

    dcmwrite(
        buffer,
        header,
        enforce_file_format=True
    )

    return buffer.getvalue()


def deserialize_dicom_header(header_bytes):
    """Reconstruct DICOM metadata from serialized bytes."""

    return pydicom.dcmread(
        io.BytesIO(header_bytes),
        force=False
    )


def test_dicom_io():
    print("DICOM module imports passed.")
    print("DICOM series validation available.")
    print("Middle-slice selection available.")
    print("Original pixel dtype detection available.")
    print("Raw pixel extraction available.")
    print("Safe header serialization available.")


if __name__ == "__main__":
    test_dicom_io()

