
from google.genai import types
from src.agent import client, MODEL
from src.schemas import PatchProposal

print("Testing model:", MODEL)

response = client.models.generate_content(
    model=MODEL,
    contents=(
        "Return a proposed fix for calculator.py. "
        "The fix should raise ValueError when dividing by zero. "
        "Use file_path calculator.py, explain the fix, "
        "and suggest pytest tests/test_calculator.py."
    ),
    config=types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=PatchProposal,
        temperature=0,
        max_output_tokens=1000,
    ),
)

print("Raw response:", response.text)
print("Parsed response:", response.parsed)
