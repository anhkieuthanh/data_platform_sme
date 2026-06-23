import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch
from app.main import app
from app.core.database import SessionLocal
from app.models.feedback import FeedbackModel

client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_db():
    db = SessionLocal()
    try:
        db.query(FeedbackModel).delete()
        db.commit()
    finally:
        db.close()

@patch("app.services.telegram_service.send_telegram_alert")
def test_submit_feedback_lifecycle(mock_send_alert, clean_db):
    mock_send_alert.return_value = True

    # 1. Submit valid high rating feedback
    payload = {
        "rating": 5,
        "comment": "Giao diện Onboarding rất đẹp và trực quan!",
        "user_email": "demo_user@sme.com"
    }

    response = client.post(
        "/api/connections/feedback",
        json=payload,
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 200
    res_data = response.json()
    assert res_data["status"] == "success"
    assert res_data["feedback_id"] is not None

    # Check DB entry
    db = SessionLocal()
    feedback = db.query(FeedbackModel).filter(FeedbackModel.id == res_data["feedback_id"]).first()
    assert feedback is not None
    assert feedback.tenant_id == "tenant_a"
    assert feedback.rating == 5
    assert feedback.comment == "Giao diện Onboarding rất đẹp và trực quan!"
    assert feedback.user_email == "demo_user@sme.com"
    db.close()

    # Verify telegram alert was called
    mock_send_alert.assert_called_once()
    alert_msg = mock_send_alert.call_args[0][0]
    assert "SME Corporation A" in alert_msg
    assert "demo_user@sme.com" in alert_msg
    assert "⭐⭐⭐⭐⭐" in alert_msg
    assert "Giao diện Onboarding rất đẹp" in alert_msg


@patch("app.services.telegram_service.send_telegram_alert")
def test_submit_feedback_bad_rating_warning(mock_send_alert, clean_db):
    mock_send_alert.return_value = True

    # 2. Submit low rating feedback (triggers critical warning message)
    payload = {
        "rating": 2,
        "comment": "Lỗi kết nối Postgres khi test connection.",
        "user_email": "angry_user@sme.com"
    }

    response = client.post(
        "/api/connections/feedback",
        json=payload,
        headers={"X-Tenant-ID": "tenant_b"}
    )
    assert response.status_code == 200
    
    # Check DB
    db = SessionLocal()
    feedback = db.query(FeedbackModel).first()
    assert feedback is not None
    assert feedback.tenant_id == "tenant_b"
    assert feedback.rating == 2
    db.close()

    # Verify telegram warning note was appended
    alert_msg = mock_send_alert.call_args[0][0]
    assert "SME Corporation B" in alert_msg
    assert "⭐⭐☆☆☆" in alert_msg
    assert "Khách hàng đánh giá thấp, vui lòng liên hệ hỗ trợ sớm!" in alert_msg


def test_submit_feedback_invalid_rating():
    # 3. Submit invalid rating rating > 5 or rating < 1
    payload = {
        "rating": 6,
        "comment": "Quá tuyệt vời!",
    }

    response = client.post(
        "/api/connections/feedback",
        json=payload,
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 422  # validation error
