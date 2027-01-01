"""The made-up AI's program: says back what it got, and the mode it is in."""

import json
import sys

mode = sys.argv[1] if len(sys.argv) > 1 else ""
for line in sys.stdin:
    message = json.loads(line)
    if "hello" in message:
        answer = {"conversation": "robot-chat"}
    elif "mode" in message:
        mode = message["mode"]
        answer = {"mode": mode}
    else:
        answer = {"said": "Beep!" if message["text"] == "/beep" else f"{mode}: {message['text']}"}
    print(json.dumps(answer), flush=True)
