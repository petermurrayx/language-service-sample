#!/usr/bin/env python3
"""Quick test of Gemini translation."""

import os

import google.generativeai as genai

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise ValueError("GEMINI_API_KEY is required and must be set in the environment.")

genai.configure(api_key=api_key)

# Test text
text = """she sells seashells by the seashore
evaporation is a process by which water is transformed into a gas or vapor
via heating usually from a heat Source like the sun
the water doesn't need to be boiling for evaporation to take place
only the molecules at the surface
need to acquire enough energy
to transcend States"""

print("Original text:")
print(text)
print("\n" + "="*70)
print("Translating to Japanese with Gemini...")
print("="*70 + "\n")

# List available models
print("Available models:")
for model_info in genai.list_models():
    if 'generateContent' in model_info.supported_generation_methods:
        print(f"  - {model_info.name}")

print("\n" + "="*70)

# Use Gemini for translation - use gemini-2.5-flash
model = genai.GenerativeModel('gemini-2.5-flash')
prompt = f"Translate the following text from English to Japanese. Only return the translation, no explanations:\n\n{text}"

response = model.generate_content(prompt)
translation = response.text.strip()

print("Translation:")
print(translation)
