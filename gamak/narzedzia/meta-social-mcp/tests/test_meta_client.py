from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import httpx

from meta_client import MetaGraphClient, MetaProfile, load_credentials, sanitize_payload


class MetaClientTests(unittest.TestCase):
    def test_sanitize_payload_redacts_token_and_paging_url(self) -> None:
        token = "secret-token-value"
        payload = {
            "access_token": token,
            "paging": {"next": f"https://example.test/?access_token={token}&after=x"},
        }
        clean = sanitize_payload(payload, (token,))
        serialized = json.dumps(clean)
        self.assertNotIn(token, serialized)
        self.assertIn("<redacted>", serialized)

    def test_load_credentials_never_exposes_secret_in_profile_listing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "credentials.json"
            path.write_text(
                json.dumps(
                    {
                        "api_version": "v25.0",
                        "profiles": {
                            "gamak": {
                                "page_id": "123",
                                "page_name": "GAMAK",
                                "page_access_token": "very-secret",
                                "instagram_business_account_id": "456",
                                "instagram_username": "gamak",
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            version, profiles = load_credentials(path)
            client = MetaGraphClient(version, profiles)
            try:
                listing = json.dumps(client.list_profiles())
            finally:
                client.close()
            self.assertNotIn("very-secret", listing)
            self.assertIn("gamak", listing)

    def test_api_error_does_not_return_token(self) -> None:
        profile = MetaProfile(
            slug="gamak",
            page_id="123",
            page_name="GAMAK",
            page_access_token="top-secret-token",
        )

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                400,
                json={
                    "error": {
                        "message": "Bad token top-secret-token",
                        "code": 190,
                    }
                },
            )

        client = MetaGraphClient(
            "v25.0",
            {"gamak": profile},
            transport=httpx.MockTransport(handler),
        )
        try:
            with self.assertRaises(Exception) as caught:
                client.facebook_page_info("gamak")
        finally:
            client.close()
        self.assertNotIn("top-secret-token", str(caught.exception))
        self.assertIn("<redacted>", str(caught.exception))

    def test_local_photo_upload_is_multipart_and_unpublished(self) -> None:
        profile = MetaProfile(
            slug="daniel-ai",
            page_id="123",
            page_name="Daniel Klimczak AI",
            page_access_token="top-secret-token",
            instagram_business_account_id="456",
        )
        observed: dict[str, object] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            observed["url"] = str(request.url)
            observed["content_type"] = request.headers.get("content-type")
            observed["body"] = request.content
            return httpx.Response(200, json={"id": "photo-1"})

        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "post.jpg"
            image.write_bytes(b"fake-jpeg")
            client = MetaGraphClient(
                "v25.0",
                {"daniel-ai": profile},
                transport=httpx.MockTransport(handler),
            )
            try:
                result = client.facebook_upload_unpublished_photo("daniel-ai", image)
            finally:
                client.close()

        self.assertEqual("photo-1", result["id"])
        self.assertIn("/123/photos", str(observed["url"]))
        self.assertIn("multipart/form-data", str(observed["content_type"]))
        self.assertIn(b"published", observed["body"])
        self.assertIn(b"false", observed["body"])

    def test_instagram_prepare_does_not_publish_container(self) -> None:
        profile = MetaProfile(
            slug="daniel-ai",
            page_id="123",
            page_name="Daniel Klimczak AI",
            page_access_token="token",
            instagram_business_account_id="456",
        )
        requested_paths: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requested_paths.append(request.url.path)
            if request.method == "POST":
                return httpx.Response(200, json={"id": "container-1"})
            return httpx.Response(200, json={"status_code": "FINISHED"})

        client = MetaGraphClient(
            "v25.0",
            {"daniel-ai": profile},
            transport=httpx.MockTransport(handler),
        )
        try:
            creation_id = client.instagram_prepare_image(
                "daniel-ai", "https://example.test/post.jpg", "Treść"
            )
        finally:
            client.close()

        self.assertEqual("container-1", creation_id)
        self.assertNotIn("/v25.0/456/media_publish", requested_paths)


if __name__ == "__main__":
    unittest.main()
