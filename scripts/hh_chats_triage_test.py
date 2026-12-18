import importlib.util
import sys

P = "/data/.hermes/profiles/orchestrator/scripts/hh_chats_preflight.py"
spec = importlib.util.spec_from_file_location("cpf", P)
m = importlib.util.module_from_spec(spec)
sys.modules["cpf"] = m
spec.loader.exec_module(m)

cases = [
    ("Ваше резюме на рассмотрении. Если навыки и опыт подойдут, мы свяжемся с вами.", "ack"),
    ("Заполните, пожалуйста, анкету: {{GOOGLE_DOC_URL}}", "form"),
    ("Выберите удобное время: https://calendar.app.google/abc", "calendar"),
    ("Пишите мне в телеграм @recruiter_handle", "contact"),
    ("Спасибо за отклик! Ваше резюме кажется нам интересным. Пожалуйста, напишите в тг @recruiter_handle Рощупкин Федор", "contact"),
    ("Когда вам удобно созвониться?", "question"),
    ("Спасибо за интерес к вакансии!", "ack"),
]

bad = 0
for txt, want in cases:
    links = m.classify_links(m.employer_links([{"p": "emp", "txt": txt}], "me"))
    need, kind, reason = m.triage(txt, links)
    ok = (kind == want) if want != "question" else (kind in ("question", "contact"))
    print(f"{'OK ' if ok else 'FAIL'} {kind:8} needs={need!s:5} want={want:8} | {txt[:58]}")
    bad += 0 if ok else 1

# cooldown: same ts + fresh notified_at => silent, stale => repeat
from datetime import datetime, timedelta, timezone
now = datetime.now(timezone.utc)
for label, hours in (("fresh", 1), ("stale", 13)):
    at = (now - timedelta(hours=hours)).isoformat(timespec="seconds")
    handled = {"ts": "t1", "notified_at": at}
    skip = handled.get("ts") == "t1" and handled.get("notified_at") and (
        now - datetime.fromisoformat(at)) < timedelta(hours=m.REMIND_HOURS)
    want_skip = label == "fresh"
    print(f"{'OK ' if skip == want_skip else 'FAIL'} cooldown {label}: skip={skip}")
    bad += 0 if skip == want_skip else 1

print("CHATS_TEST_FAILURES", bad)
