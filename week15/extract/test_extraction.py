import unittest
from unittest.mock import MagicMock, patch
from .parser import parse_gemma_response, validate_and_clean_event, process_events
from .main import extract_schedules

class TestExtraction(unittest.TestCase):

    def test_parse_gemma_response_with_markdown(self):
        raw_text = """Here is the result:
```json
{"events": [{"title": "Test", "date": "2026-01-01", "time": "12:00", "place": "Seoul", "note": ""}]}
```
"""
        result = parse_gemma_response(raw_text)
        self.assertEqual(result["events"][0]["title"], "Test")

    def test_parse_gemma_response_no_markdown(self):
        raw_text = '{"events": [{"title": "No Markdown", "date": "2026-01-01", "time": "12:00", "place": "Seoul", "note": ""}]}'
        result = parse_gemma_response(raw_text)
        self.assertEqual(result["events"][0]["title"], "No Markdown")

    def test_validate_and_clean_event_valid(self):
        event = {"title": "Meeting", "date": "2026-12-08", "time": "14:30", "place": "Office", "note": "Important"}
        cleaned = validate_and_clean_event(event)
        self.assertEqual(cleaned["date"], "2026-12-08")
        self.assertEqual(cleaned["time"], "14:30")

    def test_validate_and_clean_event_invalid_format(self):
        event = {"title": "Bad Format", "date": "26-12-08", "time": "2:30 PM", "place": "Office", "note": ""}
        cleaned = validate_and_clean_event(event)
        self.assertIsNone(cleaned["date"])
        self.assertIsNone(cleaned["time"])

    def test_process_events_empty(self):
        raw_text = '{"events": []}'
        result = process_events(raw_text)
        self.assertEqual(result, [])

    @patch('extract.gemma_client.GemmaClient.extract_raw_text')
    def test_extract_schedules_integration(self, mock_extract):
        # Mock the API response
        mock_extract.return_value = '{"events": [{"title": "Mock Event", "date": "2026-12-08", "time": "10:00", "place": "Cafe", "note": "Mocked"}]}'
        
        image_bytes = b"fake_image_data"
        events = extract_schedules([image_bytes], "2026-12-08")
        
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "Mock Event")
        self.assertEqual(events[0]["date"], "2026-12-08")

if __name__ == "__main__":
    unittest.main()