import json
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

from app import app, cover_crop


@pytest.fixture()
def client():
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


# ---------------------------------------------------------------------------
# GET /
# ---------------------------------------------------------------------------
class TestIndex:
    def test_returns_html(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        assert b"Everyday Things" in resp.data


# ---------------------------------------------------------------------------
# POST /generate
# ---------------------------------------------------------------------------
class TestGenerate:
    def test_missing_key_returns_401(self, client):
        resp = client.post("/generate")
        assert resp.status_code == 401
        data = resp.get_json()
        assert "error" in data

    @patch("app.OpenAI")
    def test_success(self, mock_openai_cls, client):
        fake_items = [
            {
                "name": "Crack in the sidewalk",
                "description": "A small fracture telling a long story.",
                "search_keyword": "cracked sidewalk",
            }
        ]
        mock_response = MagicMock()
        mock_response.output_text = json.dumps(fake_items)
        mock_client = MagicMock()
        mock_client.responses.create.return_value = mock_response
        mock_openai_cls.return_value = mock_client

        resp = client.post(
            "/generate",
            headers={"X-OpenAI-Key": "sk-test"},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data) == 1
        assert data[0]["name"] == "Crack in the sidewalk"

        mock_client.responses.create.assert_called_once()
        call_kwargs = mock_client.responses.create.call_args.kwargs
        assert call_kwargs["model"] == "gpt-5"


# ---------------------------------------------------------------------------
# POST /fetch-images
# ---------------------------------------------------------------------------
class TestFetchImages:
    def test_missing_key_returns_401(self, client):
        resp = client.post(
            "/fetch-images",
            json=[{"name": "x", "description": "x", "search_keyword": "x"}],
        )
        assert resp.status_code == 401

    @patch("app.cover_crop")
    @patch("app.http_requests")
    def test_success(self, mock_requests, mock_crop, client, tmp_path):
        # Mock Unsplash search response
        unsplash_resp = MagicMock()
        unsplash_resp.json.return_value = {
            "results": [
                {
                    "urls": {"regular": "https://example.com/photo.jpg"},
                    "user": {
                        "name": "Test User",
                        "links": {"html": "https://unsplash.com/@test"},
                    },
                }
            ]
        }
        # Mock image download response
        img_resp = MagicMock()
        img_resp.content = b"\xff\xd8\xff\xe0fake-jpeg-bytes"

        mock_requests.get.side_effect = [unsplash_resp, img_resp]

        items = [
            {
                "name": "Morning dew",
                "description": "Tiny worlds on every blade.",
                "search_keyword": "morning dew grass",
            }
        ]

        resp = client.post(
            "/fetch-images",
            json=items,
            headers={"X-Unsplash-Key": "test-key"},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data) == 1
        assert data[0]["credit"] == "Test User"
        assert data[0]["image_url"] == "/static/images/0.jpg"

    @patch("app.http_requests")
    def test_no_unsplash_results(self, mock_requests, client):
        unsplash_resp = MagicMock()
        unsplash_resp.json.return_value = {"results": []}
        mock_requests.get.return_value = unsplash_resp

        items = [
            {
                "name": "Nothing",
                "description": "Void.",
                "search_keyword": "xyznoexist",
            }
        ]

        resp = client.post(
            "/fetch-images",
            json=items,
            headers={"X-Unsplash-Key": "test-key"},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data[0]["image_url"] is None


# ---------------------------------------------------------------------------
# POST /verify-keys
# ---------------------------------------------------------------------------
class TestVerifyKeys:
    def test_empty_keys(self, client):
        resp = client.post("/verify-keys")
        data = resp.get_json()
        assert data["openai"] is False
        assert data["unsplash"] is False

    @patch("app.http_requests")
    @patch("app.OpenAI")
    def test_valid_keys(self, mock_openai_cls, mock_requests, client):
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        unsplash_resp = MagicMock()
        unsplash_resp.status_code = 200
        mock_requests.get.return_value = unsplash_resp

        resp = client.post(
            "/verify-keys",
            headers={
                "X-OpenAI-Key": "sk-test",
                "X-Unsplash-Key": "test-key",
            },
        )
        data = resp.get_json()
        assert data["openai"] is True
        assert data["unsplash"] is True

    @patch("app.http_requests")
    @patch("app.OpenAI")
    def test_invalid_openai_key(self, mock_openai_cls, mock_requests, client):
        mock_client = MagicMock()
        mock_client.models.list.side_effect = Exception("Invalid key")
        mock_openai_cls.return_value = mock_client

        unsplash_resp = MagicMock()
        unsplash_resp.status_code = 200
        mock_requests.get.return_value = unsplash_resp

        resp = client.post(
            "/verify-keys",
            headers={
                "X-OpenAI-Key": "sk-bad",
                "X-Unsplash-Key": "test-key",
            },
        )
        data = resp.get_json()
        assert data["openai"] is False
        assert data["unsplash"] is True


# ---------------------------------------------------------------------------
# cover_crop
# ---------------------------------------------------------------------------
class TestCoverCrop:
    def _make_image(self, tmp_path, width, height):
        path = tmp_path / "input.jpg"
        img = Image.new("RGB", (width, height), color="red")
        img.save(path, "JPEG")
        return path

    def test_wide_image_cropped_to_portrait(self, tmp_path):
        src = self._make_image(tmp_path, 1920, 1080)
        dst = tmp_path / "out.jpg"
        cover_crop(src, dst, 1080, 1920)
        result = Image.open(dst)
        assert result.size == (1080, 1920)

    def test_tall_image_cropped_to_portrait(self, tmp_path):
        src = self._make_image(tmp_path, 800, 2400)
        dst = tmp_path / "out.jpg"
        cover_crop(src, dst, 1080, 1920)
        result = Image.open(dst)
        assert result.size == (1080, 1920)

    def test_square_image(self, tmp_path):
        src = self._make_image(tmp_path, 2000, 2000)
        dst = tmp_path / "out.jpg"
        cover_crop(src, dst, 1080, 1920)
        result = Image.open(dst)
        assert result.size == (1080, 1920)

    def test_already_correct_ratio(self, tmp_path):
        src = self._make_image(tmp_path, 1080, 1920)
        dst = tmp_path / "out.jpg"
        cover_crop(src, dst, 1080, 1920)
        result = Image.open(dst)
        assert result.size == (1080, 1920)

    def test_output_is_jpeg(self, tmp_path):
        src = self._make_image(tmp_path, 1920, 1080)
        dst = tmp_path / "out.jpg"
        cover_crop(src, dst, 1080, 1920)
        result = Image.open(dst)
        assert result.format == "JPEG"
