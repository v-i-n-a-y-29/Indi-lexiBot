"""
main.py — CLI entry point for Indi-lexiBot.

Run from the backend directory (or repo root):
    python src/main.py
    python backend/src/main.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from rag_chain import ask


def main():
    print("=" * 55)
    print("   Indi-lexiBot — Indian Legal Research Assistant")
    print("=" * 55)
    print("Domains: Consumer Protection | Harassment | Traffic")
    print("Type 'exit' or 'quit' to stop.\n")

    while True:
        try:
            question = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not question:
            continue

        if question.lower() in ("exit", "quit"):
            print("Goodbye!")
            break

        print("\nSearching legal documents...")
        try:
            ask(question, stream=True)
        except Exception as exc:
            error_text = str(exc)
            if "PERMISSION_DENIED" in error_text or "API key was reported as leaked" in error_text:
                print("\nAssistant:\n")
                print("Google API access failed: your API key is invalid or has been revoked as leaked.")
                print("Create a new key in Google AI Studio and update GOOGLE_API_KEY in your .env file.")
            else:
                print("\nAssistant:\n")
                print(f"Request failed: {exc}")
        print("\n" + "-" * 55 + "\n")


if __name__ == "__main__":
    main()
