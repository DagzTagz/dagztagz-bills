import pytest

from dagztagz_bills.guards import SensitiveDataError, check_text


@pytest.mark.parametrize("text", [
    "SSN 123-45-6789",
    "123456789",
    "acct 1234567890123",
    "card 4111 1111 1111 1111",
    "routing 021000021",
    "acct 1234-5678-9012",
])
def test_refuses(text):
    with pytest.raises(SensitiveDataError):
        check_text("notes", text)


@pytest.mark.parametrize("text", [
    None, "", "confirm due date", "ends in 4321", "due 2026-12-12", "paid 12/12/2026",
    "case 26-SC-1234", "$1,234,567.89", "call 555-1234",
])
def test_allows(text):
    check_text("notes", text)
