import pytest

from app.services.data_backup import BACKUP_VERSION, validate_backup_payload


def test_validate_backup_rejects_wrong_version():
    with pytest.raises(ValueError, match="Phiên bản"):
        validate_backup_payload({"version": 99, "tables": {}})


def test_validate_backup_requires_all_tables():
    with pytest.raises(ValueError, match="users"):
        validate_backup_payload({"version": BACKUP_VERSION, "tables": {}})
