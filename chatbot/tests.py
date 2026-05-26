import json
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase


class ChatViewTests(TestCase):
    @patch("chatbot.views.client.chat.completions.create")
    def test_chat_post_returns_reply(self, mock_create):
        mock_create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Test reply"))]
        )

        response = self.client.post(
            "/api/chat/",
            data=json.dumps({"message": "Hello"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"reply": "Test reply"})

    def test_chat_get_returns_status_message(self):
        response = self.client.get("/api/chat/")
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(
            response.content,
            {"message": "API is working. Use POST request."},
        )
