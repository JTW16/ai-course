from .gemma_client import GemmaClient
from .parser import process_events

def extract_schedules(image_bytes_list, current_date, api_key=None):
    """
    The main function required by SPEC.md Step 1.
    Input: List of image bytes, current date string (e.g., '2026-11-16 (Sun)')
    Output: List of 5 (or fewer) parsed event dictionaries.
    """
    client = GemmaClient(api_key=api_key)
    
    prompt = (
        "Read the conversation in these images and extract scheduled events. "
        "Focus on the final agreed-upon details. "
        "If no event is found, return {'events': []}. "
        "Format the output as a JSON object with an 'events' key containing a list of objects."
    )
    
    try:
        # 1. Call Gemma 4
        raw_text = client.extract_raw_text(image_bytes_list, prompt, current_date)
        
        # 2. Parse and validate
        events = process_events(raw_text)
        
        return events
    except Exception as e:
        print(f"Error during extraction: {e}")
        return []