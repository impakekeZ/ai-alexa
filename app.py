import os
import json
import urllib.request
import urllib.error
from flask import Flask, request, jsonify

app = Flask(__name__)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL_NAME = "gemini-helium"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_NAME}:generateContent"

def ask_gemini(prompt_text):
    payload = {
        "system_instruction": {
            "parts": [{"text": "You are a helpful voice assistant on an Echo Spot. Keep answers short, conversational, and plain text only—no markdown, bullet points, or emojis."}]
        },
        "contents": [{"parts": [{"text": prompt_text}]}]
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=7) as res:
        data = json.loads(res.read().decode("utf-8"))
        return data["candidates"][0]["content"]["parts"][0]["text"]

def build_response(text, should_end=False, reprompt="Anything else?"):
    resp = {
        "outputSpeech": {"type": "PlainText", "text": text},
        "shouldEndSession": should_end,
    }
    if not should_end and reprompt:
        resp["reprompt"] = {"outputSpeech": {"type": "PlainText", "text": reprompt}}
    return jsonify({"version": "1.0", "response": resp})

@app.route("/alexa", methods=["POST"])
def alexa_webhook():
    event = request.get_json(silent=True) or {}
    req = event.get("request", {})
    req_type = req.get("type")

    if req_type == "LaunchRequest":
        return build_response("Helium is ready. What do you want to ask?", False, "Go ahead, I'm listening.")

    if req_type == "IntentRequest":
        intent = req.get("intent", {})
        name = intent.get("name")

        if name == "AskHeliumIntent":
            query = intent.get("slots", {}).get("query", {}).get("value")
            if not query:
                return build_response("I didn't catch that. What did you want to ask?", False, "Try asking again.")
            try:
                answer = ask_gemini(query)
            except urllib.error.HTTPError as e:
                print("GEMINI HTTP ERROR:", e.code, e.read().decode("utf-8", errors="ignore"))
                answer = f"Gemini returned error code {e.code}."
            except Exception as e:
                print("GEMINI ERROR:", repr(e))
                answer = "Sorry, I couldn't reach Helium right now."
            return build_response(answer, False, "Anything else?")

        if name in ("AMAZON.CancelIntent", "AMAZON.StopIntent"):
            return build_response("Later!", True)

        if name == "AMAZON.HelpIntent":
            return build_response("Just ask me a question starting with ask, tell me, or what is.", False)

        # Keep the session open for FallbackIntent or anything unrecognized
        return build_response("I didn't catch that intent. Try saying, ask, followed by your question.", False)

    if req_type == "SessionEndedRequest":
        return build_response("", True)

    return build_response("Say your question again.", False)
