import json
import unittest
from unittest.mock import MagicMock, patch

import httpx
from openai import OpenAI
from streamlit.testing.v1 import AppTest

import app


class GrokTests(unittest.TestCase):
    def test_tool_round_trip(self):
        requests = []

        def handle(request):
            body = json.loads(request.content)
            requests.append(body)
            if len(requests) == 1:
                message = {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": "check_eligibility", "arguments": "{}"},
                    }],
                }
                reason = "tool_calls"
            else:
                message = {"role": "assistant", "content": "יש לברר בעירייה."}
                reason = "stop"
            return httpx.Response(200, json={
                "id": "response",
                "object": "chat.completion",
                "created": 0,
                "model": app.MODEL,
                "choices": [{"index": 0, "message": message, "finish_reason": reason}],
            })

        client = OpenAI(
            api_key="test-key",
            base_url="https://api.x.ai/v1",
            http_client=httpx.Client(transport=httpx.MockTransport(handle)),
        )
        answers = {"גיל": 70, "אחוז נכות": "לא ידוע"}
        with patch.object(app, "OpenAI", return_value=client):
            self.assertEqual(app.ask_grok("test-key", answers), "יש לברר בעירייה.")

        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[0]["tool_choice"]["function"]["name"], "check_eligibility")
        self.assertEqual(requests[1]["tool_choice"], "none")
        tool_message = requests[1]["messages"][-1]
        self.assertEqual(tool_message["tool_call_id"], "call_1")
        result = json.loads(tool_message["content"])
        self.assertEqual(result["answers"], answers)
        self.assertEqual(result["rules"], json.loads(app.RULES_PATH.read_text(encoding="utf-8")))
        self.assertTrue(all(
            track["required_documents"] == ["לא אומת – לבדוק בטופס העירוני"]
            for track in result["rules"]["tracks"]
        ))

    def test_invalid_rules_are_rejected(self):
        with patch.object(app, "RULES_PATH") as path:
            path.open.return_value.__enter__.return_value.read.return_value = '{"tracks": []}'
            with self.assertRaises(ValueError):
                app.check_eligibility({})

    def test_missing_tool_call_is_rejected(self):
        client = MagicMock()
        client.chat.completions.create.return_value.choices[0].message.tool_calls = []
        with patch.object(app, "OpenAI", return_value=client):
            with self.assertRaises(ValueError):
                app.ask_grok("test-key", {})
        self.assertEqual(client.chat.completions.create.call_count, 1)


class FormTests(unittest.TestCase):
    def test_consent_required_before_request(self):
        with patch.dict("os.environ", {"XAI_API_KEY": "test-key"}), patch("openai.OpenAI") as client:
            ui = AppTest.from_file("app.py").run()
            ui.button[0].click().run()
            self.assertFalse(ui.exception)
            self.assertTrue(ui.error)
            client.assert_not_called()

    def test_missing_key_is_reported(self):
        with patch.dict("os.environ", {"XAI_API_KEY": ""}), patch("dotenv.load_dotenv"), patch("streamlit.secrets", {}):
            ui = AppTest.from_file("app.py").run()
            ui.checkbox[0].check()
            ui.button[0].click().run()
            self.assertFalse(ui.exception)
            self.assertTrue(ui.error)

    def test_submit_renders_result(self):
        client = MagicMock()
        call = client.chat.completions.create.return_value.choices[0].message
        call.tool_calls = [MagicMock(
            id="call_1", function=MagicMock(name="check_eligibility", arguments="{}")
        )]
        call.tool_calls[0].function.name = "check_eligibility"
        call.model_dump.return_value = {"role": "assistant", "tool_calls": []}
        final = MagicMock()
        final.choices[0].message.content = "יש לברר בעירייה."
        final.choices[0].finish_reason = "stop"
        client.chat.completions.create.side_effect = [
            client.chat.completions.create.return_value, final
        ]
        with patch.dict("os.environ", {"XAI_API_KEY": "test-key"}), patch("openai.OpenAI", return_value=client):
            ui = AppTest.from_file("app.py").run()
            ui.number_input[0].set_value(70)
            ui.checkbox[0].check()
            ui.button[0].click().run()
            self.assertFalse(ui.exception)
            self.assertFalse(ui.error)
            self.assertTrue(any("יש לברר בעירייה." in item.value for item in ui.markdown))


if __name__ == "__main__":
    unittest.main()
