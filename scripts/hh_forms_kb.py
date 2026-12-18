#!/usr/bin/env python3
"""Слой знаний для анкет: темы вместо правил «одна формулировка → один ответ».

Идея: вопрос матчится не по точным ключевым словам, а по СМЫСЛУ (тема + алиасы
формулировок). Ответ хранится на уровне темы, а не вопроса, поэтому переписанный
вопрос не плодит второй ответ, а просто добавляет алиас.

CLI:
  python3 scripts/hh_forms_kb.py match "Ниши за последние 2 года"
  python3 scripts/hh_forms_kb.py learn state/forms/growth-manager.json [...]
  python3 scripts/hh_forms_kb.py report
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KB = ROOT / "state/forms/knowledge.json"
LOG = ROOT / "state/forms/questions_log.jsonl"

ACCEPT = 0.40   # выше — уверенно та же тема
PROPOSE = 0.26  # между порогами — кандидат в алиасы, показываем на ревью

STOP = {
    "и", "в", "во", "на", "с", "со", "по", "о", "об", "от", "до", "для", "как", "что",
    "какой", "какая", "какие", "каким", "каких", "чем", "вы", "вас", "ваш", "ваша",
    "ваши", "у", "к", "из", "или", "ли", "бы", "не", "это", "то", "при", "же",
    "the", "a", "an", "of", "in", "on", "for", "to", "with", "you", "your", "and",
    "or", "is", "are", "was", "were", "do", "did", "how", "what", "which", "please",
}

TRIM = ("ыми", "ими", "ого", "его", "ому", "ему", "ая", "яя", "ое", "ее", "ые", "ие",
        "ой", "ый", "ий", "ам", "ям", "ах", "ях", "ом", "ем", "ов", "ев", "ии", "ия",
        "ий", "ей", "ью", "ию", "а", "я", "о", "е", "ы", "и", "у", "ю", "ь")


def norm(text: str) -> str:
    text = (text or "").lower().replace("ё", "е")
    text = re.sub(r"[^0-9a-zа-я]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def stem(word: str) -> str:
    for suf in TRIM:
        if len(word) - len(suf) >= 3 and word.endswith(suf):
            return word[: -len(suf)]
    return word


def tokens(text: str) -> set[str]:
    return {stem(w) for w in norm(text).split() if w not in STOP and len(w) > 1}


def trigrams(text: str) -> set[str]:
    s = " " + norm(text).replace(" ", "_") + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def dice(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return 2 * len(a & b) / (len(a) + len(b))


def similarity(question: str, variant: str) -> float:
    """Смесь посимвольной похожести и совпадения основ слов.

    Символьная часть ловит перестановку слов и смену окончаний, словарная —
    общий смысл при другой формулировке.
    """
    char = dice(trigrams(question), trigrams(variant))
    word = dice(tokens(question), tokens(variant)) if tokens(question) and tokens(variant) else 0.0
    return round(0.6 * char + 0.4 * word, 4)


def load() -> dict:
    if KB.exists():
        return json.loads(KB.read_text(encoding="utf-8"))
    return {"version": 3, "policy": "ask", "topics": [], "stats": {}}


def save(data: dict) -> None:
    KB.parent.mkdir(parents=True, exist_ok=True)
    KB.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def topics(data: dict) -> list[dict]:
    return [t for t in data.get("topics", []) if isinstance(t, dict)]


def match(question: str, data: dict | None = None) -> dict:
    """{topic, score, alias, verdict: hit|propose|none}."""
    data = data or load()
    best = {"topic": None, "score": 0.0, "alias": None, "verdict": "none"}
    q = (question or "").strip()
    if len(norm(q)) < 4:
        return best
    # вопрос в чате бывает длинным и составным: сравниваем и целиком, и по частям,
    # иначе общий смысл тонет в лишних словах и тема не находится
    parts = [q]
    for clause in re.split(r"[?;:,.]|\s+[—-]\s+", q):
        clause = clause.strip()
        if len(norm(clause)) >= 12:
            parts.append(clause)
    for t in topics(data):
        for alias in [t.get("title", "")] + list(t.get("aliases") or []):
            score = max(similarity(part, alias) for part in parts)
            if score > best["score"]:
                best = {"topic": t.get("id"), "score": score, "alias": alias, "verdict": "none"}
    if best["topic"] is None:
        return best
    if best["score"] >= ACCEPT:
        best["verdict"] = "hit"
    elif best["score"] >= PROPOSE:
        best["verdict"] = "propose"
    return best


NUM_ONLY_HINTS = ("только цифр", "только число", "числом, без", "number only", "digits only", "число без")


def wants_number(title: str, field: dict | None = None) -> bool:
    """Поле не принимает текст: тогда и только тогда называем цифры."""
    field = field or {}
    kind = str(field.get("type") or field.get("kind") or "").lower()
    if kind in ("number", "numeric", "integer", "currency", "input_number"):
        return True
    t = (title or "").lower()
    return any(h in t for h in NUM_ONLY_HINTS)

def answer_for(field: dict, data: dict | None = None) -> dict | None:
    """Ответ из темы с учётом формата поля: выбор — по точному тексту варианта."""
    data = data or load()
    title = (field.get("title") or "").strip()
    if not title:
        return None
    hit = match(title, data)
    if hit["verdict"] != "hit":
        return None
    topic = next((t for t in topics(data) if t.get("id") == hit["topic"]), None)
    if not topic:
        return None
    answers = topic.get("answers") or {}
    opts = [str(o) for o in (field.get("options") or [])]
    if opts:
        mapping = answers.get("choice") or {}
        for opt in opts:
            n_opt = norm(opt)
            for key, val in mapping.items():
                n_key = norm(key)
                n_val = norm(val)
                if n_opt in (n_key, n_val):
                    return {"type": "choice", "value": opt, "topic": topic["id"], "score": hit["score"]}
                # вариант в форме длиннее нашего ключа: «Utilities (VPN, privacy…)» ~ «Utilities»
                if len(n_key) >= 4 and (n_opt.startswith(n_key) or n_key in n_opt):
                    return {"type": "choice", "value": opt, "topic": topic["id"], "score": hit["score"]}
        # вариант-диапазон: текст нельзя, значит выбираем ближайший к нашим цифрам
        allowed = set()
        for f in topic_facts(topic):
            for key, v in (f.get("numbers") or {}).items():
                allowed.update(n for n in numbers_in(str(v)))
        floor = max((float(n.replace(",", ".")) for n in allowed if n), default=None)
        best_opt, best_rank = None, 0
        for opt in opts:
            vals = [float(n.replace(",", ".")) for n in numbers_in(opt) if n]
            if not vals or floor is None:
                continue
            if max(vals) < floor:          # вариант целиком ниже нашего минимума
                continue
            rank = 1                        # диапазон, где наш минимум внутри
            if any(v == floor for v in vals):
                rank = 3 if opt.strip().lower().startswith(("от", "from")) or len(vals) == 1 else 2
            if rank > best_rank:
                best_opt, best_rank = opt, rank
        if best_opt:
            return {"type": "choice", "value": best_opt, "topic": topic["id"],
                    "score": hit["score"], "why": "поле-выбор, взяли вариант с нашими цифрами"}
        return {"type": "missing", "topic": topic["id"], "score": hit["score"],
                "why": "вариант не сопоставлен с темой"}
    if wants_number(title, field) and answers.get("numbers"):
        return {"type": "text", "value": answers["numbers"], "topic": topic["id"],
                "score": hit["score"], "why": "поле без свободного текста — цифры"}
    for fmt in ("long", "short"):
        val = answers.get(fmt)
        if val:
            # кэш используем только если вопрос задан почти теми же словами,
            # иначе ответ пишется заново из фактов темы (свободная импровизация в рамках)
            best = 0.0
            for s in (topic.get("style_samples") or []):
                if isinstance(s, dict) and s.get("text"):
                    best = max(best, similarity(title, s.get("question") or ""))
                    if best >= 0.75 or topic.get("reuse_always"):
                        break
            if best >= 0.75 or topic.get("reuse_always"):
                return {"type": "text", "value": val, "topic": topic["id"], "score": hit["score"]}
            return {"type": "compose", "topic": topic["id"], "question": title,
                    "score": hit["score"], "why": f"формулировка отличается (похожесть {round(best, 2)}), нужен свежий ответ"}
    return {"type": "missing", "topic": topic["id"], "score": hit["score"], "why": "в теме нет готового ответа"}


NUM_RE = re.compile(r"\d+(?:[ \u00a0]\d{3})*(?:[.,]\d+)?\s*(?:%|тыс\.?|млн|млрд|k|K|M|м(?![а-яёА-ЯЁ]))?")


def _num(s: str) -> str:
    """Нормализуем число для сверки: 12 000 / 12,000 / 12k → 12000/12k-вид."""
    s = s.replace("\u00a0", "").replace(" ", "").replace(",", ".")
    m = re.match(r"^(\d+(?:\.\d+)?)(%|k|K|м|M|тыс\.?|млн)?$", s)
    if not m:
        return s.lower()
    val, unit = m.group(1), (m.group(2) or "").lower().replace("тыс.", "k").replace("тыс", "k").replace("млн", "m")
    if unit == "м":
        unit = "k"
    try:
        f = float(val)
    except ValueError:
        return s.lower()
    if f == int(f):
        val = str(int(f))
    else:
        val = ("%g" % f)
    return val + unit


def numbers_in(text: str) -> set[str]:
    return {_num(m.group(0).strip()) for m in NUM_RE.finditer(text or "") if m.group(0).strip()}


SSOT = Path("/data/.hermes/shared/profile/facts.json")


def load_ssot() -> dict:
    """Факты о кандидате из единственного источника правды. Пустой словарь, если файла нет."""
    try:
        return json.loads(SSOT.read_text(encoding="utf-8")).get("facts") or {}
    except Exception:
        return {}


def ssot_fact(fact_id: str, ssot: dict | None = None) -> dict | None:
    f = (ssot if ssot is not None else load_ssot()).get(fact_id)
    if not isinstance(f, dict):
        return None
    if f.get("valid_to"):
        return None
    return {"id": fact_id, "text": f.get("value") or f.get("text") or "",
            "numbers": f.get("numbers") or {}, "source": f.get("source"),
            "as_of": f.get("as_of")}


def topic_facts(topic: dict, ssot: dict | None = None) -> list[dict]:
    """Факты темы: ссылки на SSOT + устаревшие локальные копии (facts), пока не переехали."""
    out = []
    for fid in (topic.get("fact_refs") or []):
        f = ssot_fact(fid, ssot)
        if f:
            out.append(f)
    out.extend(f for f in (topic.get("facts") or []) if isinstance(f, dict))
    return out


def compose_pack(question: str, data: dict | None = None) -> dict:
    """Всё, что нужно для свободного ответа: тема, факты, рамки, примеры тона, формат.

    Ответ НЕ берётся отсюда готовым — он пишется заново под формулировку вопроса,
    но только из этих фактов и внутри этих рамок.
    """
    data = data or load()
    hit = match(question, data)
    topic = next((t for t in topics(data) if t.get("id") == hit.get("topic")), None)
    pack = {"question": question, "verdict": hit.get("verdict"), "topic": hit.get("topic"),
            "score": hit.get("score"), "facts": [], "bounds": {}, "samples": [],
            "allowed_numbers": [], "format": "text"}
    if not topic:
        return pack
    pack["intent"] = topic.get("intent")
    pack["bounds"] = topic.get("bounds") or {}
    pack["facts"] = [{"id": f.get("id"), "text": f.get("text"), "numbers": f.get("numbers") or {},
                      "source": f.get("source"), "as_of": f.get("as_of")}
                     for f in topic_facts(topic, load_ssot())]
    samples = topic.get("style_samples") or []
    pack["samples"] = [s.get("text") for s in samples[-3:]]
    nums = set()
    for f in pack["facts"]:
        nums |= set(str(v) for v in (f.get("numbers") or {}).values())
        nums |= numbers_in(f.get("text") or "")
    pack["allowed_numbers"] = sorted(nums)
    pack["format"] = "choice" if topic.get("answers", {}).get("choice") else "text"
    pack["ready_cache"] = bool(topic.get("answers") or {})
    return pack


def all_facts(ssot: dict) -> dict:
    """Все факты SSOT: числа из любого из них допустимы в ответе."""
    facts = ssot.get("facts") if isinstance(ssot.get("facts"), (dict, list)) else ssot
    if isinstance(facts, dict):
        return facts
    return {f.get("id"): f for f in (facts or []) if isinstance(f, dict)}


def check_text(topic_id: str, text: str, data: dict | None = None) -> dict:
    """Страж чисел: в свободно написанном ответе допускаются только числа из фактов темы."""
    data = data or load()
    topic = next((t for t in topics(data) if t.get("id") == topic_id), None)
    if not topic:
        return {"ok": False, "error": f"unknown topic {topic_id}"}
    allowed = set()
    ssot = load_ssot()
    for f in topic_facts(topic, ssot):
        allowed |= set(str(v) for v in (f.get("numbers") or {}).values())
        allowed |= numbers_in(f.get("text") or "")
    # верное число из соседнего факта — не выдумка: в SSOT лежит всё, что можно говорить
    for f in all_facts(ssot).values():
        allowed |= set(str(v) for v in (f.get("numbers") or {}).values())
        allowed |= numbers_in(f.get("value") or f.get("text") or "")
    allowed_norm = {_num(a) for a in allowed}
    used = numbers_in(text)
    unknown = sorted(used - allowed_norm)
    words = len((text or "").split())
    bounds = topic.get("bounds") or {}
    problems = []
    if unknown:
        problems.append(f"числа не из фактов: {', '.join(unknown)}")
    if bounds.get("max_words") and words > bounds["max_words"]:
        problems.append(f"длиннее рамки: {words} слов > {bounds['max_words']}")
    if bounds.get("min_words") and words < bounds["min_words"]:
        problems.append(f"короче рамки: {words} слов < {bounds['min_words']}")
    for bad in bounds.get("forbidden") or []:
        if bad and norm(bad) in norm(text):
            problems.append(f"запрещённая формулировка: {bad}")
    return {"ok": not problems, "topic": topic_id, "words": words,
            "numbers_used": sorted(used), "numbers_unknown": unknown, "problems": problems}


def save_answer(topic_id: str, question: str, text: str, data: dict | None = None,
                as_cache: bool = True) -> dict:
    """Сохранить удачную формулировку как пример тона (и кэш для быстрого пути)."""
    data = data or load()
    topic = next((t for t in topics(data) if t.get("id") == topic_id), None)
    if not topic:
        return {"ok": False, "error": f"unknown topic {topic_id}"}
    chk = check_text(topic_id, text, data)
    if not chk["ok"]:
        return {"ok": False, "error": "text rejected by guard", "problems": chk["problems"]}
    samples = [s for s in (topic.get("style_samples") or []) if isinstance(s, dict)]
    # Дубль — это та же ФОРМУЛИРОВКА вопроса, а не тот же текст ответа.
    # Раньше сверялся text: второй и третий заход с тем же ответом затирал question
    # предыдущего примера, и у темы оставалось одно-единственное написание —
    # поэтому «Сколько всего сотрудников было у вас в подчинении?» уходило кандидату
    # (answer_for: «похожесть 0.38») при готовом ответе в базе.
    dup = next((s for s in samples
                if question and similarity(question, s.get("question") or "") >= 0.95), None)
    if dup is None and not question:
        dup = next((s for s in samples if similarity(text, s.get("text", "")) >= 0.85), None)
    rec = {"question": question, "text": text, "at": datetime.now(timezone.utc).date().isoformat()}
    if dup:
        dup.update(rec)
        result = {"ok": True, "updated_sample": True}
    else:
        samples.append(rec)
        topic["style_samples"] = samples[-5:]
        result = {"ok": True, "added_sample": True, "samples": len(topic["style_samples"])}
    if as_cache:
        topic.setdefault("answers", {})
        topic["answers"]["long" if len(text) > 200 else "short"] = text
        topic["as_of"] = rec["at"]
    save(data)
    return result


def log_question(question: str, verdict: str, topic: str | None, score: float,
                 form: str = "", role: str = "") -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    import datetime as _dt
    rec = {"at": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "question": question.strip(), "verdict": verdict, "topic": topic,
           "score": score, "form": form, "role": role}
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


IDENT_PAT = ("имя", "фамили", "telegram", "телеграм", "резюме", "hh.ru", "linkedin",
             "на какую роль", "почта", "email", "телефон")


def is_identity_question(title: str) -> bool:
    low = norm(title)
    return any(p in low for p in IDENT_PAT)


def remember_role(role: str) -> None:
    """Название роли — не вопрос и не тема: запоминаем, чтобы не попадало в gaps."""
    role = (role or "").strip()
    if not role:
        return
    data = load()
    roles = list(data.get("roles") or [])
    if norm(role) not in {norm(r) for r in roles}:
        roles.append(role)
        data["roles"] = roles
        save(data)


def learn_dump(path: Path, role: str = "") -> dict:
    """Собрать заголовки вопросов из дампа формы и предложить им темы."""
    data = load()
    report = {"file": str(path), "questions": 0, "hits": [], "proposals": [], "gaps": [], "skipped": 0}
    try:
        dump = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return report
    seen = set()
    for sec in dump.get("sections", []):
        for f in sec.get("fields", []):
            title = (f.get("title") or "").strip()
            if not title or norm(title) in seen or len(norm(title)) < 5:
                continue
            seen.add(norm(title))
            if is_identity_question(title) or norm(title) in {norm(r) for r in data.get("roles", [])}:
                report["skipped"] += 1
                continue
            report["questions"] += 1
            hit = match(title, data)
            if hit["verdict"] == "hit":
                report["hits"].append((title, hit["topic"], hit["score"]))
            elif hit["verdict"] == "propose":
                report["proposals"].append((title, hit["topic"], hit["score"]))
                log_question(title, "propose", hit["topic"], hit["score"], str(path), role)
            else:
                report["gaps"].append(title)
                log_question(title, "none", None, hit["score"], str(path), role)
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["match", "learn", "report", "compose", "check", "save"])
    ap.add_argument("arg", nargs="?", default="")
    ap.add_argument("--topic", default="")
    ap.add_argument("--question", default="")
    ap.add_argument("--text", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    data = load()

    if args.cmd == "compose":
        pack = compose_pack(args.question or args.arg, data)
        print(json.dumps(pack, ensure_ascii=False, indent=1))
        return 0 if pack.get("topic") else 4

    if args.cmd == "check":
        res = check_text(args.topic, args.text or args.arg, data)
        print(json.dumps(res, ensure_ascii=False, indent=1) if args.json
              else ("CHECK ok" if res.get("ok") else f"CHECK failed: {'; '.join(res.get('problems') or [])}"))
        return 0 if res.get("ok") else 5

    if args.cmd == "save":
        res = save_answer(args.topic, args.question or args.arg, args.text, data)
        print(json.dumps(res, ensure_ascii=False))
        return 0 if res.get("ok") else 5

    if args.cmd == "match":
        hit = match(args.arg, data)
        print(json.dumps(hit, ensure_ascii=False) if args.json
              else f"{hit['verdict']} topic={hit['topic']} score={hit['score']} alias={hit['alias']!r}")
        return 0

    if args.cmd == "learn":
        rep = learn_dump(Path(args.arg), role="")
        print(f"KB_LEARN questions={rep['questions']} hits={len(rep['hits'])} "
              f"proposals={len(rep['proposals'])} gaps={len(rep['gaps'])} skipped_identity={rep['skipped']}")
        for title, topic, score in rep["proposals"]:
            print(f"  PROPOSE topic={topic} score={score} {title[:80]}")
        for title in rep["gaps"]:
            print(f"  GAP     {title[:80]}")
        return 0

    # report: покрытие, почти-дубли алиасов, темы без ответов
    print(f"KB topics={len(topics(data))}")
    for t in topics(data):
        aliases = list(t.get("aliases") or [])
        ready = bool((t.get("answers") or {}).get("choice") or (t.get("answers") or {}).get("long")
                     or (t.get("answers") or {}).get("short"))
        print(f"  {t.get('id'):24s} aliases={len(aliases):2d} answered={'yes' if ready else 'no '} "
              f"{(t.get('title') or '')[:64]}")
        for i, a in enumerate(aliases):
            for b in aliases[i + 1:]:
                s = similarity(a, b)
                if s >= 0.85:
                    print(f"    DUPLICATE-ALIAS {s} {a[:50]!r} ~ {b[:50]!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
