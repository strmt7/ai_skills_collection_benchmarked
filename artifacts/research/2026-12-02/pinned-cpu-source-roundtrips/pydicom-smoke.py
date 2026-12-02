import hashlib
import json
import sys
from io import BytesIO
from pathlib import Path
from unittest.mock import patch


def main() -> None:
    source = Path(sys.argv[1]).resolve()
    profile = Path(sys.argv[2]).resolve()
    sys.path.insert(0, str(source))
    # This pinned release selects its configuration directory during import.
    with patch.object(Path, "home", return_value=profile):
        import pydicom
        from pydicom.dataset import Dataset, FileMetaDataset
        from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage

    assert Path(pydicom.__file__).resolve().is_relative_to(source)
    assert (profile / ".pydicom").is_dir()
    sample = Dataset()
    sample.file_meta = FileMetaDataset()
    sample.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    sample.SOPClassUID = SecondaryCaptureImageStorage
    sample.SOPInstanceUID = "1.2.826.0.1.3680043.10.543.1"
    sample.PatientID = "synthetic-control"
    sample.Rows = 2
    sample.Columns = 3
    sample.SamplesPerPixel = 1
    sample.PhotometricInterpretation = "MONOCHROME2"
    sample.BitsAllocated = 8
    sample.BitsStored = 8
    sample.HighBit = 7
    sample.PixelRepresentation = 0
    sample.PixelData = bytes([0, 1, 2, 3, 4, 5])
    stream = BytesIO()
    pydicom.dcmwrite(stream, sample, enforce_file_format=True)
    wire = stream.getvalue()
    restored = pydicom.dcmread(BytesIO(wire))
    assert wire[128:132] == b"DICM"
    assert restored.file_meta.TransferSyntaxUID == ExplicitVRLittleEndian
    assert (restored.PatientID, restored.Rows, restored.Columns, restored.PixelData) == (
        "synthetic-control",
        2,
        3,
        sample.PixelData,
    )
    print(
        json.dumps(
            {
                "pydicom_version": pydicom.__version__,
                "python_version": sys.version.split()[0],
                "schema": "explicit-vr-little-endian",
                "dicom_bytes": len(wire),
                "dicom_sha256": hashlib.sha256(wire).hexdigest(),
                "verified_shape": [2, 3],
                "synthetic_data": True,
                "outbound_data_sources_used": False,
            }
        )
    )


if __name__ == "__main__":
    main()
