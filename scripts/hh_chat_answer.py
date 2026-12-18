#!/usr/bin/env python3
"""Ответы в переписках hh.ru — тем же конвейером, что и пункты анкеты.

Одна база знаний (state/forms/knowledge.json + профиль фактов), один страж чисел.
Разница только в адаптере: анкета — поля формы, переписка — текст в чат.

    plan    --chat ID [--file PATH]   разбить последнее сообщение работодателя на вопросы,
                                      по каждому напечатать пакет: тема, факты, рамки, статус
    compose --chat ID --answers FILE  проверить ответы, собрать одно сообщение, напечатать его
    send    --chat ID --answers FILE  проверить, собрать и отправить в чат, запомнить как примеры

Статусы в plan:
    ready    — в банке есть готовый ответ (можно опираться на него)
    compose  — тема найдена, факты есть: ответ пишется заново из фактов
    ask      — темы/фактов нет: спрашивать у кандидата, не выдумывать

Файл ответов:
    {"answers": [{"n": 1, "topic": "growth.agency_scale", "text": "..."}]}
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import hh_forms_kb as KB  # noqa: E402

REPORT = ROOT / "state" / "hh_chats_report_latest.json"
PLANS = ROOT / "state" / "forms" / "chat_plans"
LOG = ROOT / "state" / "forms" / "chat_answers.jsonl"
ASKS = ROOT / "state" / "forms" / "ask_queue.jsonl"

NUM_RE = re.compile(r"(?<![\d/])(\d{1,2})\s*[-).:]\s+")
ASK_MAX = 180


def _ts() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def employer_message(chat_id: str, file: str = "") -> str:
    """Последнее сообщение в чате — по построению от работодателя."""
    if file:
        return Path(file).read_text(encoding="utf-8").strip()
    data = json.loads(REPORT.read_text(encoding="utf-8"))
    for q in data.get("questions") or []:
        if str(q.get("chat_id")) == str(chat_id):
            thread = q.get("thread") or []
            if not thread:
                return ""
            return (thread[-1].get("txt") or "").strip()
    return ""


GREET_RE = re.compile(
    r"^(?:(?:добрый|доброе|здравствуйте|привет|благодарим|спасибо)[^.!?\n]*[.!]?\s*)+", re.I)


def _clean(chunk: str) -> str:
    chunk = re.sub(r"^\s*\d{1,2}\s*[-).:]?\s*", "", chunk or "").strip()
    chunk = GREET_RE.sub("", chunk).strip(" \n\t-—")
    return chunk


def _split_by_question_marks(text: str) -> list[str]:
    """Один абзац, внутри два вопроса: режем по концам предложений с '?'."""
    if text.count("?") < 2:
        return [text]
    parts = [x.strip() for x in re.split(r"(?<=\?)\s+", text.strip()) if x.strip()]
    return parts or [text]


def split_questions(text: str) -> tuple[list[str], str]:
    """Разбить письмо на отдельные вопросы. Возвращает (вопросы, преамбула).

    hh вырезает номер первого пункта, поэтому список может начинаться с 2 или 3:
    тогда текст до первой цифры считается первым вопросом. Внутри пункта с двумя
    знаками вопроса — режем ещё раз.
    """
    text = (text or "").strip()
    if not text:
        return [], ""
    marks = [(int(m.group(1)), m.start(), m.end()) for m in NUM_RE.finditer(text)]
    runs: list[list[tuple[int, int, int]]] = []
    for mark in marks:
        if runs and mark[0] == runs[-1][-1][0] + 1:
            runs[-1].append(mark)
        else:
            runs.append([mark])
    runs = [r for r in runs if len(r) >= 2]
    chunks: list[str] = []
    preamble = ""
    if runs:
        run = max(runs, key=len)
        if run[0][0] >= 2:
            head = _clean(text[: run[0][1]])
            if len(head) >= 12:
                chunks.append(head)
            else:
                preamble = text[: run[0][1]].strip()
        for i, (_, _, mend) in enumerate(run):
            stop = run[i + 1][1] if i + 1 < len(run) else len(text)
            chunk = _clean(text[mend:stop])
            if len(chunk) >= 12:
                chunks.append(chunk)
    if len(chunks) < 2:
        chunks = [_clean(text)]
        preamble = ""
    out: list[str] = []
    for chunk in chunks:
        out.extend(_split_by_question_marks(chunk))
    out = [c for c in out if len(c) >= 12]
    return (out or [_clean(text)]), preamble


def plan_for(chat_id: str, message: str) -> dict:
    questions, preamble = split_questions(message)
    items = []
    for i, q in enumerate(questions, 1):
        pack = KB.compose_pack(q)
        topic = pack.get("topic") or ""
        has_facts = bool(pack.get("facts"))
        verdict = pack.get("verdict")
        # пороги те же, что в банке: hit >= ACCEPT, propose >= PROPOSE, иначе темы нет
        if verdict == "hit" and has_facts:
            status = "ready" if pack.get("ready_cache") else "compose"
        elif verdict == "propose" and has_facts:
            status = "weak"
        else:
            status = "ask"
        items.append({
            "n": i,
            "question": q,
            "topic": topic,
            "score": pack.get("score"),
            "status": status,
            "intent": pack.get("intent"),
            "facts": [{"id": f.get("id"), "text": f.get("text")} for f in (pack.get("facts") or [])],
            "bounds": pack.get("bounds") or {},
            "samples": pack.get("samples") or [],
            "allowed_numbers": pack.get("allowed_numbers") or [],
        })
    return {"chat_id": str(chat_id), "at": _ts(), "message": message,
            "preamble": preamble, "items": items}


def remember_asks(plan: dict, role: str = "") -> int:
    """Копить вопросы без ответа в банке: один список на все чаты, без дублей."""
    known = set()
    if ASKS.exists():
        for line in ASKS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    known.add(KB.norm(json.loads(line).get("question") or ""))
                except Exception:  # noqa: BLE001
                    continue
    added = 0
    with ASKS.open("a", encoding="utf-8") as fh:
        for it in plan["items"]:
            if it["status"] != "ask":
                continue
            key = KB.norm(it["question"])
            if key in known:
                continue
            known.add(key)
            fh.write(json.dumps({"at": _ts(), "chat_id": plan["chat_id"], "role": role,
                                 "question": it["question"], "topic_hint": it["topic"]},
                                ensure_ascii=False) + "\n")
            added += 1
    return added


def cmd_ask(args) -> int:
    if not ASKS.exists():
        print("ASK_QUEUE empty")
        return 0
    rows = [json.loads(l) for l in ASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [r for r in rows if not r.get("answered_at")]
    if not rows:
        print("ASK_QUEUE empty")
        return 0
    seen = set()
    out = []
    ssot = KB.load_ssot()
    topics = {t["id"]: t for t in KB.topics(KB.load())}
    covered = 0
    for r in rows:
        key = KB.norm(r.get("question") or "")
        if key in seen:
            continue
        seen.add(key)
        # вопрос уже закрыт банком — в список к кандидату он больше не идёт
        hit = KB.match(r.get("question") or "", KB.load())
        topic = topics.get(hit.get("topic") or "")
        if topic and KB.topic_facts(topic, ssot):
            covered += 1
            continue
        out.append(r)
    if args.short:
        for r in out[: args.limit]:
            q = re.sub(r"\s+", " ", r["question"])[:200]
            print(f"- {q}")
        print(f"ASK_QUEUE open={len(out)} covered_by_bank={covered}")
        return 0
    for r in out[: args.limit]:
        q = re.sub(r"\s+", " ", r["question"])[:400]
        print(f"[{r.get('chat_id')}] {r.get('role') or '—'}")
        print(f"   {q}")
    print(f"ASK_QUEUE open={len(out)} covered_by_bank={covered}")
    return 0


def cmd_plan(args) -> int:
    message = employer_message(args.chat, args.file)
    if not message:
        print(f"CHAT_PLAN empty chat={args.chat} — сообщения нет")
        return 3
    plan = plan_for(args.chat, message)
    PLANS.mkdir(parents=True, exist_ok=True)
    path = PLANS / f"{args.chat}.json"
    path.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    if not args.no_remember:
        remember_asks(plan, args.role)
    counts = {s: sum(1 for i in plan["items"] if i["status"] == s)
              for s in ("ready", "compose", "weak", "ask")}
    print(f"CHAT_PLAN chat={args.chat} questions={len(plan['items'])} "
          f"ready={counts['ready']} compose={counts['compose']} weak={counts['weak']} "
          f"ask={counts['ask']} file={path}")
    for it in plan["items"]:
        q = re.sub(r"\s+", " ", it["question"])[:ASK_MAX]
        print(f"Q{it['n']} {it['status']} topic={it['topic'] or '—'} score={it['score']}")
        print(f"   {q}")
        if it["status"] == "ask":
            print("   ASK: темы/фактов нет — спросить у кандидата, не выдумывать")
        elif it["status"] == "weak":
            print("   WEAK: тема похожа, но не точно — сверить факты перед ответом")
        else:
            for f in it["facts"][:4]:
                print(f"   факт: {re.sub(r'\\s+', ' ', f['text'])[:150]}")
    return 0 if counts["ask"] == 0 else 4


def load_answers(path: str, chat_id: str, plan: dict | None) -> tuple[list[dict], list[str]]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    answers = raw.get("answers") if isinstance(raw, dict) else raw
    problems = []
    if not isinstance(answers, list) or not answers:
        return [], ["answers: пусто"]
    by_n = {int(a.get("n") or 0): a for a in answers if isinstance(a, dict)}
    if plan:
        for it in plan["items"]:
            a = by_n.get(it["n"])
            has = bool(a and (a.get("text") or "").strip())
            # вопрос без фактов в банке не считается пропуском: он уходит кандидату
            if not has and it["status"] != "ask":
                problems.append(f"Q{it['n']} без ответа")
    return [by_n[k] for k in sorted(by_n)], problems


def verify(answers: list[dict], plan: dict | None) -> tuple[str, list[str]]:
    """Страж тот же, что и у анкеты: числа — только из фактов темы."""
    problem_list = []
    texts = []
    for a in answers:
        text = (a.get("text") or "").strip()
        topic = (a.get("topic") or "").strip()
        if not text:
            problem_list.append(f"Q{a.get('n')}: пустой текст")
            continue
        if topic:
            res = KB.check_text(topic, text)
            if not res.get("ok"):
                problem_list.extend(f"Q{a.get('n')}: {p}" for p in (res.get("problems") or ["check failed"]))
        texts.append(text)
    if len(texts) == 1:
        return texts[0], problem_list
    nums = [int(a.get("n") or 0) for a in answers if (a.get("text") or "").strip()]
    # нумеруем только если отвечаем подряд с первого пункта, иначе просто абзацы
    if nums and nums == list(range(1, len(nums) + 1)):
        body = "\n\n".join(f"{n}. {t}" for n, t in zip(nums, texts))
    else:
        body = "\n\n".join(texts)
    return body, problem_list


def cmd_compose(args) -> int:
    plan_path = PLANS / f"{args.chat}.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path.exists() else None
    answers, problems = load_answers(args.answers, args.chat, plan)
    body, check_problems = verify(answers, plan)
    problems += check_problems
    if problems:
        for p in problems:
            print(f"CHAT_CHECK problem: {p}")
        return 5
    out = PLANS / f"{args.chat}.out.txt"
    out.write_text(body + "\n", encoding="utf-8")
    print(body)
    print(f"\nCHAT_COMPOSE ok chars={len(body)} file={out}")
    if plan:
        open_q = [i for i in plan["items"]
                  if i["status"] == "ask" and not any(int(a.get("n") or 0) == i["n"] for a in answers)]
        if open_q:
            print("CHAT_PARTIAL ask=" + ",".join(str(i["n"]) for i in open_q)
                  + " (эти вопросы ждут кандидата)")
    return 0


def cmd_send(args) -> int:
    plan_path = PLANS / f"{args.chat}.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path.exists() else None
    answers, problems = load_answers(args.answers, args.chat, plan)
    body, check_problems = verify(answers, plan)
    problems += check_problems
    if problems:
        for p in problems:
            print(f"CHAT_CHECK problem: {p}")
        return 5
    if plan and not getattr(args, "allow_partial", False):
        open_q = [i["n"] for i in plan["items"]
                  if i["status"] == "ask"
                  and not any(int(a.get("n") or 0) == i["n"] for a in answers)]
        if open_q:
            print("CHAT_SEND_REFUSED partial ask=" + ",".join(str(n) for n in open_q)
                  + " — на эти вопросы нет фактов; отправлять половину ответа нельзя")
            return 6
    PLANS.mkdir(parents=True, exist_ok=True)
    out = PLANS / f"{args.chat}.out.txt"
    out.write_text(body + "\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "hh_chat_send.py"),
                           str(args.chat), str(out)], capture_output=True, text=True, timeout=900)
    tail = (proc.stdout or "").strip().splitlines()
    for line in tail[-4:]:
        print(line)
    if proc.returncode != 0:
        print(f"CHAT_SEND failed rc={proc.returncode}")
        return proc.returncode
    kb = KB.load()
    for a in answers:
        if not (a.get("topic") or "").strip():
            continue
        q = ""
        if plan:
            q = next((i["question"] for i in plan["items"] if i["n"] == a.get("n")), "")
        try:
            KB.save_answer(a["topic"], q, a["text"].strip(), kb)
        except Exception as exc:  # noqa: BLE001
            print(f"CHAT_SAVE skip topic={a['topic']}: {exc}")
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": _ts(), "chat_id": str(args.chat), "questions": len(answers),
                             "topics": [a.get("topic") for a in answers], "text": body},
                            ensure_ascii=False) + "\n")
    print(f"CHAT_SENT chat={args.chat} answers={len(answers)} chars={len(body)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "compose", "send", "ask"])
    ap.add_argument("--chat", default="")
    ap.add_argument("--file", default="", help="взять текст сообщения из файла, а не из отчёта")
    ap.add_argument("--answers", default="", help="JSON с готовыми ответами")
    ap.add_argument("--role", default="", help="вакансия, к которой относится чат")
    ap.add_argument("--no-remember", action="store_true", help="не пополнять список вопросов")
    ap.add_argument("--short", action="store_true", help="короткий список вопросов")
    ap.add_argument("--limit", type=int, default=40)
    args = ap.parse_args()
    if args.cmd == "ask":
        return cmd_ask(args)
    if not args.chat:
        print("нужен --chat ID")
        return 2
    if args.cmd == "plan":
        return cmd_plan(args)
    if not args.answers:
        print("нужен --answers FILE")
        return 2
    return cmd_compose(args) if args.cmd == "compose" else cmd_send(args)


if __name__ == "__main__":
    sys.exit(main())
