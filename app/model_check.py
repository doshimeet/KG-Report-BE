"""Says whether the AI model can be used from this computer: python -m app.model_check

It sends one short test question and no data. It prints names of settings and the kind of error, never a value.
"""
import sys

from app import gateway, model
from app.errors import Failure
from app.settings import settings


def main() -> int:
    active = model.mode()
    if active == "off":
        print("No AI model is set up. In .env.local:")
        print("\n".join(f"  - {line}" for line in gateway.problems()))
        return 1
    if active in ("gateway", "apim") and (missing := gateway.problems()):
        print("The settings are not complete. In .env.local:\n" + "\n".join(f"  - {line}" for line in missing))
        return 1
    print(f"Mode {active}, model {model.name()}. Asking a test question ...")
    try:
        model.ask('Answer with this JSON object and nothing else: {"ok": true}', "Test", 30)
    except Failure as error:
        print("It did not work: " + (model.reason(error.__cause__) if error.__cause__ else error.message))
        return 1
    print("The AI model answers from this computer.")
    if not model.private():
        print("The chat and the form do not use it yet: set MODEL_IS_PRIVATE=true only when it is the company's own.")
    return 0


if __name__ == "__main__":
    # Settings are read from .env.local when app.settings is imported.
    assert settings
    sys.exit(main())
