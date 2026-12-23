from pathlib import Path

from roadcount.web import create_app


def test_index_and_health(tmp_path):
    app = create_app(outputs_root=tmp_path)
    app.testing = True
    client = app.test_client()

    assert client.get("/healthz").get_json()["ok"] is True
    response = client.get("/")
    assert response.status_code == 200
    assert "RoadCount" in response.get_data(as_text=True)


def test_analyze_rejects_missing_and_bad_extension(tmp_path):
    app = create_app(outputs_root=tmp_path)
    app.testing = True
    client = app.test_client()

    r = client.post("/api/analyze", data={})
    assert r.status_code == 400 and r.get_json()["ok"] is False

    from io import BytesIO

    r = client.post(
        "/api/analyze",
        data={"video": (BytesIO(b"not a video"), "notes.txt")},
        content_type="multipart/form-data",
    )
    assert r.status_code == 400
    assert "仅支持" in r.get_json()["error"]


def test_media_path_validation(tmp_path):
    app = create_app(outputs_root=tmp_path)
    app.testing = True
    client = app.test_client()
    assert client.get("/media/not-a-job/counted.mp4").status_code == 404
