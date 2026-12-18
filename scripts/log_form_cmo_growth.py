import json, datetime, pathlib
p = pathlib.Path("/data/.hermes/profiles/orchestrator/state/forms/submissions.jsonl")
rec = {
    "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    "url": "{{FORM_URL}}",
    "role": "CMO / Head of Growth (AI Companionship)",
    "submitted": True,
    "confirmation": "Ответ записан.",
    "repairs": [],
    "answered": 9,
    "account": "{{GOOGLE_EMAIL}}",
    "contact_email": "{{HH_EMAIL}}",
    "telegram": "{{TELEGRAM}}",
    "grid_rows": 24,
    "crypto": "Да",
}
with p.open("a", encoding="utf-8") as f:
    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
print("appended:", rec["at"], rec["role"])
print("total lines:", sum(1 for _ in p.open(encoding="utf-8")))
