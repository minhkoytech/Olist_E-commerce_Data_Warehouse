import extract
import pytest


@pytest.fixture
def folder(raw, tmp_path, monkeypatch):
    for key, name in extract.FILES.items():
        raw[key].to_csv(tmp_path / name, index=False)
    monkeypatch.setattr(extract, "RAW_DATA_DIR", str(tmp_path))
    return tmp_path


def test_zip_codes_are_text(folder):
    customers = extract.extract_all()["customers"]
    assert customers["customer_zip_code_prefix"].iloc[0] == "01037"


def test_all_files_present(folder):
    assert extract.validate_extracted_data(extract.extract_all())


@pytest.mark.parametrize("key", extract.FILES)
def test_a_missing_file_stops_the_pipeline(folder, key):
    """Nạp lại là thay toàn bộ, nên thiếu một file mà vẫn chạy thì sẽ xóa mất dữ liệu đang có."""
    (folder / extract.FILES[key]).unlink()
    assert not extract.validate_extracted_data(extract.extract_all())


def test_an_unreadable_file_stops_the_pipeline(folder):
    (folder / extract.FILES["order_reviews"]).write_bytes(b"")
    assert not extract.validate_extracted_data(extract.extract_all())
