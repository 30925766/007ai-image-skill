import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import generate_007ai_image as image_generator


class ModelCatalogTests(unittest.TestCase):
    def setUp(self):
        self.local_models = {"local-only": {"id": "local-only"}}

    def call_with_payload(self, payload):
        response = io.BytesIO(json.dumps(payload).encode("utf-8"))
        return patch.object(
            image_generator.urllib.request,
            "urlopen",
            return_value=response,
        )

    def test_syncs_models_from_current_split_categories(self):
        payload = {
            "GPT-image-异步": {
                "models": [{"name": "gptimage2.6_gr"}],
            },
            "NanoBanana-异步": {
                "models": [{"name": "nanobanana2.1_gr"}],
            },
        }

        with self.call_with_payload(payload):
            models = image_generator.sync_remote_models(self.local_models)

        self.assertEqual(set(models), {"gptimage2.6_gr", "nanobanana2.1_gr"})
        self.assertEqual(models["gptimage2.6_gr"]["family"], "gpt-image-2")
        self.assertEqual(models["nanobanana2.1_gr"]["family"], "nano-banana")

    def test_supports_legacy_aggregate_category(self):
        payload = {"图片异步": {"models": [{"name": "gptimage2.6_gr"}]}}

        with self.call_with_payload(payload):
            models = image_generator.sync_remote_models(self.local_models)

        self.assertEqual(set(models), {"gptimage2.6_gr"})

    def test_empty_or_malformed_catalog_falls_back_to_local(self):
        for payload in ({"GPT-image-异步": {"models": []}}, []):
            with self.subTest(payload=payload), self.call_with_payload(payload):
                self.assertIs(
                    image_generator.sync_remote_models(self.local_models),
                    self.local_models,
                )

    def test_remote_model_keeps_local_verified_adapter(self):
        local = {
            "gptimage2.5_zy": {
                "id": "gptimage2.5_zy",
                "request_schema": "flat-aspect-ratio",
                "verification_status": "verified",
            }
        }
        payload = {"GPT-image-异步": {"models": [{"name": "gptimage2.5_zy"}]}}

        with self.call_with_payload(payload):
            models = image_generator.sync_remote_models(local)

        self.assertEqual(models["gptimage2.5_zy"]["request_schema"], "flat-aspect-ratio")
        self.assertEqual(models["gptimage2.5_zy"]["verification_status"], "verified")


class ModelAdapterTests(unittest.TestCase):
    def test_gpt_image_25_uses_flat_payload_and_no_resolution(self):
        model = {
            "id": "gptimage2.5_zy",
            "api_model": "gptimage2.5_zy",
            "request_schema": "flat-aspect-ratio",
            "fixed_image_size": "1K",
        }

        payload = image_generator.build_async_payload(model, "logo", "1:1", None)

        self.assertEqual(payload, {
            "model": "gptimage2.5_zy",
            "prompt": "logo",
            "aspect_ratio": "1:1",
        })
        self.assertNotIn("metadata", payload)
        self.assertNotIn("resolution", payload)

    def test_gpt_image_2_and_26_send_resolution_and_gif_rules(self):
        model = {
            "id": "gptimage2_zy",
            "api_model": "gptimage2_zy",
            "request_schema": "flat-aspect-ratio",
            "allowed_image_sizes": ["1K", "2K", "4K"],
        }
        payload = image_generator.build_async_payload(model, "landscape", "16:9", None, image_size="2K")
        self.assertEqual(payload["resolution"], "2K")
        self.assertEqual(payload["aspect_ratio"], "16:9")

        gif_model = {
            "id": "gptimage2.6_zy",
            "api_model": "gptimage2.6_zy",
            "request_schema": "flat-aspect-ratio",
            "allowed_image_sizes": ["1K", "2K", "4K"],
            "allowed_output_formats": ["gif"],
        }
        gif_payload = image_generator.build_async_payload(
            gif_model, "animate", "1:1", None, output_format="gif"
        )
        self.assertEqual(gif_payload["output_format"], "gif")

    def test_unverified_models_are_blocked_before_submission(self):
        model = {
            "id": "gptimage2.7_new",
            "api_model": "gptimage2.7_new",
            "request_schema": "unverified",
        }

        with self.assertRaisesRegex(RuntimeError, "适配尚未验证"):
            image_generator.build_async_payload(model, "unknown", "1:1", None)


if __name__ == "__main__":
    unittest.main()
