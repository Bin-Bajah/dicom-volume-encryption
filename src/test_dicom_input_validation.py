import tempfile
import numpy as np
import pydicom

from pathlib import Path
from pydicom.uid import generate_uid

from test_dicom_package import make_test_dataset
from dicom_io import (
    load_dicom_series,
    validate_dicom_series,
    select_middle_slices,
    extract_raw_pixels,
)


def make_series(count=18):
    """Create a synthetic, consistent DICOM series."""

    study_uid = generate_uid()
    series_uid = generate_uid()

    datasets = []

    for i in range(count):
        pixels = np.full((16, 16), i, dtype=np.uint16)
        ds = make_test_dataset(i, pixels)

        ds.StudyInstanceUID = study_uid
        ds.SeriesInstanceUID = series_uid

        datasets.append(ds)

    return datasets


def write_series(datasets, folder):
    folder.mkdir(parents=True, exist_ok=True)

    for i, ds in enumerate(datasets):
        pydicom.dcmwrite(
            str(folder / f"slice_{i:04d}.dcm"),
            ds,
            enforce_file_format=True
        )


def expect_failure(function, description):
    try:
        function()
    except (ValueError, TypeError):
        print(f"{description}: correctly rejected.")
        return

    raise AssertionError(f"{description}: validation should have failed.")


def main():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)

        # Test valid series loading and sorting.
        datasets = make_series(18)

        shuffled = datasets[::-1]
        valid_folder = root / "valid"
        write_series(shuffled, valid_folder)

        loaded = load_dicom_series(valid_folder)

        assert len(loaded) == 18
        assert [
            int(ds.InstanceNumber) for ds in loaded
        ] == list(range(1, 19))

        print("Valid series loading and slice ordering passed.")

        # Test selection of 16 consecutive middle slices.
        selected = select_middle_slices(loaded, 16)

        assert len(selected) == 16
        assert int(selected[0].InstanceNumber) == 2
        assert int(selected[-1].InstanceNumber) == 17

        print("Sixteen consecutive middle slices selected correctly.")

        # Test raw pixel extraction.
        volume = extract_raw_pixels(selected)

        assert volume.shape == (16, 16, 16)
        assert volume.dtype == np.uint16

        for index in range(16):
            expected_value = int(selected[index].InstanceNumber) - 1
            assert np.all(volume[index] == expected_value)

        print("Raw 16-bit pixel extraction passed.")

        # Test duplicate instance numbers.
        duplicate = make_series(4)
        duplicate[1].InstanceNumber = duplicate[0].InstanceNumber

        expect_failure(
            lambda: validate_dicom_series(duplicate),
            "Duplicate InstanceNumber"
        )

        # Test multiple series.
        mixed = make_series(4)
        mixed[1].SeriesInstanceUID = generate_uid()

        expect_failure(
            lambda: validate_dicom_series(mixed),
            "Multiple series"
        )

        # Test inconsistent dimensions.
        dimensions = make_series(4)
        dimensions[1].Rows = 8

        expect_failure(
            lambda: validate_dicom_series(dimensions),
            "Inconsistent dimensions"
        )

        # Test unsupported bit depth.
        bit_depth = make_series(4)
        bit_depth[1].BitsAllocated = 8

        expect_failure(
            lambda: validate_dicom_series(bit_depth),
            "Unsupported bit depth"
        )

        # Test insufficient slices.
        expect_failure(
            lambda: select_middle_slices(make_series(10), 16),
            "Insufficient slice count"
        )

        print("\nALL DICOM INPUT VALIDATION TESTS PASSED.")


if __name__ == "__main__":
    main()
