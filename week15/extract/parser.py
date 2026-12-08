import json
import re
from datetime import datetime

def parse_gemma_response(raw_text):
    """
    Extracts JSON from the raw text response and parses it.
    Handles cases where the JSON is wrapped in markdown code blocks.
    """
    # 1. Try to find JSON inside ```json ... ``` or ``` ... ```
    json_pattern = r"```(?:json)?\s*(\{.*?\})\s*```"
    match = re.search(json_pattern, raw_text, re.DOTALL)
    
    if match:
        json_str = match.group(1)
    else:
        # 2. Fallback: try to find the first '{' and last '}'
        start_idx = raw_text.find('{')
        end_idx = raw_text.rfind('}')
        if start_idx != -1 and end_idx != -1:
            json_str = raw_text[start_idx:end_idx+1]
        else:
            raise ValueError("No JSON found in the response.")

    try:
        data = json.loads(json_str)
        return data
    except json.JSONDecodeError as e:
        raise ValueError(f"Failed to parse JSON: {e}")

def validate_and_clean_event(event):
    """
    Validates and cleans individual event fields (date, time).
    Returns a cleaned dict with valid or null values.
    """
    cleaned = {
        "title": event.get("title"),
        "date": event.get("date"),
        "time": event.get("time"),
        "place": event.get("place"),
        "note": event.get("note", "")
    }

    # Validate Date: YYYY-MM-DD
    if cleaned["date"]:
        try:
            datetime.strptime(cleaned["date"], "%Y-%m-%d")
        except ValueError:
            cleaned["date"] = None

    # Validate Time: HH:MM (24h)
    if cleaned["time"]:
        try:
            # Check if it's exactly HH:MM format
            if not re.match(r"^\d{2}:\d{2}$", str(cleaned["time"])):
                raise ValueError
            datetime.strptime(cleaned["time"], "%H:%M")
        except ValueError:
            cleaned["time"] = None

    return cleaned

def process_events(raw_text):
    """
    Main orchestration for parsing the raw text into a list of clean events.
    """
    data = parse_gemma_response(raw_text)
    events = data.get("events", [])
    
    if not isinstance(events, list):
        return []

    processed_events = []
    for event in events:
        if isinstance(event, dict):
            processed_events.append(validate_and_clean_event(event))
            
    return processed_events