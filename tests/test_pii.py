
import pytest

from common.pii import (
    mask_pii,
    mask_emails,
    mask_phone_numbers,
    mask_employee_ids,
)


def test_email_is_masked():
    text = "Contact eraf@gmail.com"
    assert mask_emails(text) == "Contact [EMAIL]"


def test_official_email_is_preserved():
    text = "Contact hr@northwind.example"
    assert mask_emails(text) == text


def test_email_matching_is_case_insensitive():
    text = "Contact HR@NORTHWIND.EXAMPLE"
    assert mask_emails(text) == text


def test_phone_number_is_masked():
    text = "Call 9876543210"
    assert mask_phone_numbers(text) == "Call [PHONE]"


def test_phone_with_country_code_is_masked():
    text = "Call +91 9876543210"
    assert mask_phone_numbers(text) == "Call [PHONE]"


def test_employee_id_is_masked():
    text = "Employee ID: NW-12345"
    assert mask_employee_ids(text) == "Employee ID: [EMPLOYEE_ID]"


def test_employee_id_matching_is_case_insensitive():
    text = "Employee ID: nw-12345"
    assert mask_employee_ids(text) == "Employee ID: [EMPLOYEE_ID]"


def test_all_pii_is_masked_together():
    text = (
        "Email: eraf@gmail.com, "
        "Phone: 9876543210, "
        "ID: NW-12345"
    )

    expected = (
        "Email: [EMAIL], "
        "Phone: [PHONE], "
        "ID: [EMPLOYEE_ID]"
    )

    assert mask_pii(text) == expected


def test_official_emails_remain_visible():
    text = (
        "HR: hr@northwind.example, "
        "IT: it@northwind.example"
    )

    assert mask_pii(text) == text


def test_none_returns_empty_string():
    assert mask_pii(None) == ""


def test_non_string_input_raises_error():
    with pytest.raises(TypeError):
        mask_pii(12345)


def test_normal_text_remains_unchanged():
    text = "I cannot access my company laptop."

    assert mask_pii(text) == text





def test_phone_with_country_code_and_hyphen():
    text = "Call +91-9876543210"
    assert mask_phone_numbers(text) == "Call [PHONE]"


def test_phone_with_spaces():
    text = "Call +91 98765 43210"
    assert mask_phone_numbers(text) == "Call [PHONE]"


def test_phone_with_hyphen_without_country_code():
    text = "Call 98765-43210"
    assert mask_phone_numbers(text) == "Call [PHONE]"
