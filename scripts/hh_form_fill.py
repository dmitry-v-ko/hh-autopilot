#!/usr/bin/env python3
"""Заполнение внешних анкет (Google Forms) из переписки hh.ru.

Процесс v2:
  1. открыть форму, дождаться рендера;
  2. выбрать роль (перерисовывает секцию, поэтому строго первым);
  3. заполнить блок «кто я» из skills/hh-job-search/config.yaml реальным
     вводом (fill), затем ПРОЧИТАТЬ значения обратно и сверить;
  4. ответить на остальные вопросы из банка ответов state/forms/answers.json;
  5. пройти секции вперёд, собирая вопросы и неотвеченное;
  6. --submit: отправить только если не осталось обязательных без ответа,
     иначе вернуть 3 и список того, что нужно от кандидата.

Чего НЕ делает: не выдумывает цифры. Вопросы про MRR, бюджеты, винрейт, CAC
и опыт, которого нет в профиле, попадают в missing и уходят кандидату.

Использование:
  python3 scripts/hh_form_fill.py --url <form-url> --role "Growth Manager" \
      [--section 2] [--submit] [--out state/forms/<slug>.json] [--dump-only]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
PROFILE = Path(os.environ.get("HH_FORM_PROFILE", ROOT / ".chrome-hh-chats"))
AB = "/usr/local/bin/agent-browser"
CONFIG = ROOT / "skills/hh-job-search/config.yaml"
ANSWERS = ROOT / "state/forms/answers.json"
SUBMISSIONS = ROOT / "state/forms/submissions.jsonl"

# Причина отказа open_form(): живёт на уровне модуля, а не только в ветках,
# где она присваивается. `main()` читает её сразу после `open_form() == 0`,
# и если все три попытки ушли в retry (страница не отрисовалась, браузер занят),
# присваивания не происходит — без этой строки прогон падал NameError на разборе
# отказа вместо того, чтобы записать причину в очередь (2026-12-14).
OPEN_FAIL_REASON = ""

sys.path.insert(0, str(ROOT / "scripts")) if str(ROOT / "scripts") not in sys.path else None
try:
    import hh_session
except Exception:
    hh_session = None
try:
    from hh_log import log as jlog
except Exception:            # журнал не должен ломать прогон
    def jlog(msg, *a, **k):
        print(msg, flush=True)

sys.path.insert(0, str(ROOT / "scripts"))
def write_answers_copy(report: dict, session: str = "", exit_code: int | None = None) -> Path | None:
    """Текстовая версия анкеты рядом с логом. Жёсткое правило: JSON перезаписывается, текст — нет.

    Код выхода пишется в файл: без него прогон с пустой страницей и прогон,
    где не хватило ответов, выглядят в журнале одинаково.
    """
    try:
        import hh_answers_log
        path = hh_answers_log.write_transcript(report, session, exit_code=exit_code)
        jlog(f"HH_ANSWERS out={path}")
        return path
    except Exception as exc:  # noqa: BLE001
        jlog(f"HH_ANSWERS FAILED {exc}")
        return None


def measure_after_run(copy_path: Path | None, report: dict) -> None:
    """Замер процесса сразу после анкеты — не ждём недельного крона.

    Пишет точку в logs/selfimprove/scores.jsonl и одну строку в вывод прогона.
    Очередь разрывов не трогает: это работа ежедневного крона, иначе каждый
    прогон переписывал бы одну и ту же запись.
    """
    try:
        from selfimprove import after_run
    except Exception as exc:  # noqa: BLE001 — замер не имеет права ломать прогон
        jlog(f"HH_MEASURE SKIP {exc}")
        return
    run = copy_path.stem if copy_path else ""
    row = after_run.record("hh-forms", run=run, extra={
        "submitted": bool(report.get("submitted")),
        "missing": len(report.get("missing") or []),
        "repairs": len(report.get("repairs") or []),
    })
    if row:
        jlog(f"HH_MEASURE score={row['score']} threshold={row['threshold']} run={run}")


try:  # слой знаний: темы вместо пар «вопрос-ответ»
    import hh_forms_kb as kb
except Exception:  # noqa: BLE001 — без слоя знаний форма работает по старому банку
    kb = None


def ab(*args: str, timeout: int = 180) -> str:
    """Позвать agent-browser; при отказе вернуть причину, а не пустоту."""
    cmd = [AB, "--profile", str(PROFILE), *args]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    out = (res.stdout or "").strip()
    err = (res.stderr or "").strip().splitlines()
    reason = next((l for l in err if l.startswith("HH_BROWSER_")), "")
    if not out and reason:
        jlog(f"HH_BROWSER_DENIED cmd={args[0]} reason={reason}")
        return reason
    return out


def ev(expr: str):
    """Evaluate JS and unwrap agent-browser's JSON-in-a-string answer."""
    raw = ab("eval", expr)
    if not raw:
        return None
    try:
        val = json.loads(raw)
    except json.JSONDecodeError:
        return raw
    if isinstance(val, str):
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            return val
    return val


def candidate() -> dict:
    """Плоские поля из блока candidate: без зависимости от YAML.

    ВАЖНО: ключи в конфиге идут с отступом 2 пробела внутри candidate:,
    поэтому старый regex с \\s{4} не находил ничего и анкета уходила с пустым
    именем (проверено 2026-11-23). Читаем только сам блок до positioning:.
    """
    out: dict[str, str] = {}
    if not CONFIG.exists():
        return out
    text = CONFIG.read_text(encoding="utf-8")
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip() == "candidate:"), None)
    if start is None:
        return out
    for line in lines[start + 1:]:
        if line.strip() and not line.startswith(" "):
            break
        if line.strip().startswith("positioning:"):
            break
        m = re.match(r'\s+(name|phone|email|telegram|linkedin):\s*"([^"]*)"', line)
        if m:
            out[m.group(1)] = m.group(2)
    for key in ("ai_only", "cmo_plus_ai"):
        m = re.search(rf"\n  {key}:\s*\"([^\"]+)\"", text)
        if m:
            out[f"portfolio_{key}"] = m.group(1)
    return out


def identity_values(person: dict, resume: str) -> list[str]:
    return [
        person.get("name", ""),
        person.get("telegram", ""),
        f"https://hh.ru/resume/{resume}" if resume else "",
        ("https://" + person["linkedin"]) if person.get("linkedin") else "",
    ]


DUMP_JS = """
(() => {
  const items = [...document.querySelectorAll('div[role="listitem"]')];
  return items.map((it, idx) => {
    const head = it.querySelector('div[role="heading"]');
    const title = head ? head.innerText.replace(/\\s*\\*\\s*$/, "").trim() : "";
    const hint = [...it.querySelectorAll("div")]
      .map(d => d.innerText || "")
      .find(t => t && t !== title && t.length < 200 && !t.includes("\\n")) || "";
    const radios = [...it.querySelectorAll('[role="radio"],[role="checkbox"]')]
      .map(o => o.getAttribute("data-value") || o.getAttribute("aria-label") || "");
    const inputs = [...it.querySelectorAll("input,textarea")]
      .map(e => e.type || e.tagName.toLowerCase());
    const groups = [...it.querySelectorAll('div[role="radiogroup"]')];
    const rows = groups.length > 1 ? groups.map(g => {
      const rs = [...g.querySelectorAll('[role="radio"],[role="checkbox"]')];
      const on = rs.find(x => x.getAttribute("aria-checked") === "true");
      const levels = rs.map(x => x.getAttribute("data-value") || "").filter(Boolean);
      const al = (rs[0] && (rs[0].getAttribute("aria-label") || "")) || "";
      const lvl = levels.find(v => v && al.includes(v)) || "";
      const name = (lvl ? al.replace(lvl, "").trim().replace(/[,.:;]+$/, "").trim() : al.trim());
      return {row: name, levels: levels, chosen: on ? (on.getAttribute("data-value") || "") : ""};
    }) : [];
    return {
      idx,
      title,
      required: /\\*/.test(head ? head.innerText : ""),
      grid: rows.length,
      rows: rows,
      hint,
      options: radios.filter(Boolean),
      inputs: inputs.filter(t => t !== "hidden"),
      value: ([...it.querySelectorAll("input,textarea")].find(e => (e.type || "") !== "hidden") || {}).value || "",
      chosen: ([...it.querySelectorAll('[role="radio"],[role="checkbox"]')]
        .filter(o => o.getAttribute("aria-checked") === "true")
        .map(o => o.getAttribute("data-value") || o.getAttribute("aria-label") || ""))[0] || "",
    };
  });
})()
"""

MARK_JS = """
(() => {
  const items = [...document.querySelectorAll('div[role="listitem"]')];
  items.forEach((it, i) => {
    const el = it.querySelector("input,textarea");
    if (el && !el.disabled) el.setAttribute("data-hh-f", String(i));
  });
  return items.length;
})()
"""


def mark_fields() -> int:
    """Помечает поля индексом вопроса.

    nth-of-type(n) не совпадает с порядком listitem на форме Google: значение
    уезжало в чужое поле (проверено 2026-11-23). Свой атрибут однозначен.
    """
    n = ev(MARK_JS)
    return n if isinstance(n, int) else 0


def fill_text(idx: int, value: str) -> bool:
    """Реальный ввод: JS-установка value в Google Forms не держится."""
    if not value:
        return False
    mark_fields()
    ab("fill", f'[data-hh-f="{idx}"]', value, timeout=120)
    return True


def choose_option(idx: int, option: str) -> str:
    """Клик по варианту внутри вопроса: pointer-последовательность + click."""
    payload = json.dumps({"idx": idx, "opt": option}, ensure_ascii=False)
    res = ev(
        """
      (() => {
        const {idx, opt} = %s;
        const it = [...document.querySelectorAll('div[role="listitem"]')][idx];
        if (!it) return "no-item";
        const o = [...it.querySelectorAll('[role="radio"],[role="checkbox"],[data-answer-value]')]
          .find(x => ((x.getAttribute("data-value") || x.getAttribute("aria-label") || "").trim() === opt)
                  || ((x.innerText || "").trim() === opt));
        if (!o) return "no-option";
        const b = o.getBoundingClientRect();
        for (const t of ["pointerover", "pointerdown", "pointerup"]) {
          o.dispatchEvent(new PointerEvent(t, {bubbles: true, cancelable: true, view: window,
            clientX: b.x + b.width / 2, clientY: b.y + b.height / 2}));
        }
        o.click();
        return "clicked";
      })()
    """
        % payload
    )
    return str(res)


MATRIX = ROOT / "state/forms/skills_matrix.json"


def checked_options(idx: int) -> list[str]:
    """Что в этом вопросе реально отмечено — читаем со страницы, а не из своих намерений."""
    raw = ev(
        """
      (() => {
        const it = [...document.querySelectorAll('div[role="listitem"]')][%d];
        if (!it) return JSON.stringify([]);
        return JSON.stringify([...it.querySelectorAll('[role="checkbox"],[role="radio"]')]
          .filter(o => o.getAttribute("aria-checked") === "true")
          .map(o => o.getAttribute("data-value") || o.getAttribute("aria-label") || ""));
      })()
    """
        % idx
    )
    return raw if isinstance(raw, list) else []


def choose_multi(idx: int, options: list[str]) -> dict:
    """Отметить несколько вариантов одного вопроса и прочитать, что удержалось.

    Google Forms перерисовывает список после каждого клика, поэтому «отметить
    разом» нельзя: кликаем по одному и в конце сверяемся со страницей.
    """
    clicked, failed = [], []
    for opt in options:
        res = choose_option(idx, opt)
        (clicked if res == "clicked" else failed).append(opt if res == "clicked" else {"option": opt, "res": res})
        time.sleep(0.4)
    checked = checked_options(idx)
    missed = [o for o in clicked if o not in checked]
    return {"clicked": clicked, "failed": failed, "checked": checked, "missed": missed}


def payload_map(path: str | None) -> dict[int, dict]:
    """Ответы под конкретную форму: idx -> {type: text|choice|multi, value}.

    Банк ответов отвечает на повторяющиеся вопросы, но разовая анкета под роль
    требует своих текстов; держим их отдельным файлом, чтобы прогон был
    повторяемым, а не набитым руками в браузере.
    """
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        jlog(f"HH_FORM payload_missing path={p}")
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        jlog(f"HH_FORM payload_broken path={p} err={exc}")
        return {}
    out: dict[int, dict] = {}
    for item in data.get("fields") or []:
        idx = item.get("idx")
        if isinstance(idx, int):
            out[idx] = item
    jlog(f"HH_FORM payload={p} fields={len(out)}")
    return out



def _norm(text: str) -> str:
    return re.sub(r"[^a-zа-я0-9]+", " ", (text or "").lower()).strip()


def matrix_levels() -> dict[str, str]:
    """Оценки строк таблиц (навык → уровень). Один файл, без выдумывания."""
    if not MATRIX.exists():
        return {}
    try:
        data = json.loads(MATRIX.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    rows = data.get("skills") if isinstance(data, dict) else data
    return {_norm(k): v for k, v in (rows or {}).items() if v}


def choose_grid_row(idx: int, row_i: int, level: str) -> str:
    """Отметить уровень в конкретной строке таблицы.

    Клик по всей таблице как по одному вопросу выбирал лишь одну строку из
    двадцати четырёх, и форма молча не отправлялась (2026-12-01).
    """
    payload = json.dumps({"idx": idx, "row": row_i, "opt": level}, ensure_ascii=False)
    res = ev(
        """
      (() => {
        const {idx, row, opt} = %s;
        const it = [...document.querySelectorAll('div[role="listitem"]')][idx];
        if (!it) return "no-item";
        const gs = [...it.querySelectorAll('div[role="radiogroup"]')];
        const g = gs[row];
        if (!g) return "no-row";
        const o = [...g.querySelectorAll('[role="radio"],[role="checkbox"]')]
          .find(x => ((x.getAttribute("data-value") || "") === opt)
                  || ((x.innerText || "").trim() === opt));
        if (!o) return "no-option";
        const b = o.getBoundingClientRect();
        for (const t of ["pointerover", "pointerdown", "pointerup"]) {
          o.dispatchEvent(new PointerEvent(t, {bubbles: true, cancelable: true, view: window,
            clientX: b.x + b.width / 2, clientY: b.y + b.height / 2}));
        }
        o.click();
        return "clicked";
      })()
    """
        % payload
    )
    return str(res)


def fill_grid(f: dict, chosen: list, missing: list) -> None:
    """Заполнить таблицу целиком; строки без данных — одним списком кандидату."""
    levels = matrix_levels()
    title = (f.get("title") or "").strip()
    rows = f.get("rows") or []
    set_rows, no_data = [], []
    for i, r in enumerate(rows):
        name = (r.get("row") or "").strip()
        want = levels.get(_norm(name)) or ""
        if not want:
            no_data.append(name)
            continue
        got = choose_grid_row(f["idx"], i, want)
        if got == "clicked":
            set_rows.append(f"{name}: {want}")
        else:
            no_data.append(name)
            jlog(f"HH_FORM grid_row_failed row={name[:40]!r} level={want!r} res={got}")
    if set_rows:
        chosen.append({"idx": f["idx"], "field": title[:60],
                       "value": f"{len(set_rows)}/{len(rows)} строк",
                       "rows": set_rows, "topic": "skills_matrix"})
    if no_data and f.get("required"):
        missing.append({"idx": f["idx"], "field": title[:120],
                        "why": f"нет оценки для строк: {', '.join(no_data[:8])}"
                               f"{' и ещё ' + str(len(no_data) - 8) if len(no_data) > 8 else ''}",
                        "rows_missing": no_data, "topic": "skills_matrix"})


def answers_bank() -> list[dict]:
    """Банк ответов: правила «ключевые слова → тип → значение»."""
    if not ANSWERS.exists():
        return []
    try:
        data = json.loads(ANSWERS.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    rules = data.get("rules") if isinstance(data, dict) else data
    return [r for r in (rules or []) if isinstance(r, dict)]


IDENTITY_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("name", ("зовут", "ваше имя", "фамили", "фио", "ф. и. о")),
    ("telegram", ("telegram", "телеграм", "мессенджер", "имя пользователя", "ник в")),
    ("resume", ("резюме", "hh.ru")),
    ("linkedin", ("linkedin",)),
    ("phone", ("телефон", "мобильн", "номер для связи")),
]


def identity_field(low: str, person: dict, vals: list[str], resume: str) -> str | None:
    """Поле «кто я» по смыслу заголовка: имя, телеграм, резюме, linkedin, телефон.

    Порядок важен: «Имя пользователя в мессенджере» — это телеграм, а не имя,
    поэтому телефон и мессенджер проверяются раньше короткого «имя».
    """
    for key, words in IDENTITY_PATTERNS:
        if not any(w in low for w in words):
            continue
        if key == "name":
            return person.get("name") or ""
        if key == "telegram":
            return person.get("telegram") or ""
        if key == "resume":
            return f"https://hh.ru/resume/{resume}" if resume else ""
        if key == "linkedin":
            return ("https://" + person["linkedin"]) if person.get("linkedin") else ""
        if key == "phone":
            return person.get("phone") or ""
    return None


def pick_answer(field: dict, rules: list[dict]) -> dict | None:
    """Первое правило, чьи ключевые слова есть в заголовке вопроса."""
    title = (field.get("title") or "").lower()
    for r in rules:
        words = [str(w).lower() for w in (r.get("match") or [])]
        if words and all(w in title for w in words):
            if r.get("type") == "choice":
                opts = [o for o in field.get("options") or []]
                val = next((o for o in opts if o.lower() == str(r.get("value", "")).lower()), None)
                if val:
                    return {"type": "choice", "value": val}
                continue
            return {"type": "text", "value": r.get("value", "")}
    return None


def advance() -> str:
    """Кнопка «Далее» внизу секции."""
    return str(
        ev(
            """
      (() => {
        const b = [...document.querySelectorAll('div[role="button"],button')]
          .find(x => ["Далее", "Next", "Продолжить"].includes((x.innerText || "").trim()));
        if (!b) return "no-next";
        const r = b.getBoundingClientRect();
        for (const t of ["pointerover", "pointerdown", "pointerup"]) {
          b.dispatchEvent(new PointerEvent(t, {bubbles: true, cancelable: true, view: window,
            clientX: r.x + r.width / 2, clientY: r.y + r.height / 2}));
        }
        b.click();
        return "next-clicked";
      })()
    """
        )
    )


def submit() -> str:
    return str(
        ev(
            """
      (() => {
        const b = [...document.querySelectorAll('div[role="button"],button')]
          .find(x => ["Отправить", "Submit", "Send"].includes((x.innerText || "").trim()));
        if (!b) return "no-submit-button";
        const r = b.getBoundingClientRect();
        for (const t of ["pointerover", "pointerdown", "pointerup"]) {
          b.dispatchEvent(new PointerEvent(t, {bubbles: true, cancelable: true, view: window,
            clientX: r.x + r.width / 2, clientY: r.y + r.height / 2}));
        }
        b.click();
        return "submit-clicked";
      })()
    """
        )
    )


LOGIN_HINTS = ("войдите в аккаунт", "вход в аккаунт", "чтобы открыть google формы",
               "sign in", "signin")


def login_wall() -> str:
    """Форма заполнена, но приём ответов требует входа в Google: это не наш отказ, а внешний."""
    res = ev(
        """
      (() => {
        const u = location.href || "";
        const t = ((document.body && document.body.innerText) || "").toLowerCase();
        const g = u.indexOf("accounts.google.com") >= 0 || u.indexOf("/signin") >= 0;
        const h = /войдите в аккаунт|вход в аккаунт|чтобы открыть google формы|sign in/.test(t);
        return JSON.stringify({url: u, title: document.title || "", hit: g || h});
      })()
    """
    )
    data = res if isinstance(res, dict) else {}
    if not data.get("hit"):
        return ""
    return (str(data.get("title") or "login") + " " + str(data.get("url") or "")).strip()[:200]


def has_submit() -> bool:
    """Есть ли на странице кнопка отправки — значит, это последняя страница формы."""
    return bool(
        ev(
            """(() => [...document.querySelectorAll('div[role="button"],button')]
                 .some(x => ["Отправить", "Submit", "Send"].includes((x.innerText || "").trim())))()"""
        )
    )


CONFIRM_HINTS = ("ответ записан", "ваш ответ", "ответы получены", "записано", "спасибо",
                 "your response has been recorded", "thanks for submitting", "form submitted")


def confirmation() -> dict:
    """Текст, которым форма подтверждает приём, — дословно. Без него отправка не считается."""
    raw = ev(
        """
      (() => {
        const t = (document.body && document.body.innerText) || "";
        const clean = t.split("\\n").map(x => x.trim()).filter(Boolean);
        const bad = /обязательн|ошибк|не принят|требуется|required|error|cannot be/i;
        const keep = clean.filter(l => /записан|получен|спасибо|принят|recorded|submitted|thanks/i.test(l) && !bad.test(l));
        return JSON.stringify({head: clean.slice(0, 12), hit: keep.slice(0, 6), url: location.href});
      })()
    """
    )
    data = raw if isinstance(raw, dict) else {}
    lines = [l for l in (data.get("hit") or []) if l]
    text = " | ".join(lines) or ""
    ok = any(h in text.lower() for h in CONFIRM_HINTS)
    return {"ok": ok, "text": text, "url": data.get("url") or "", "head": data.get("head") or []}


ERR_JS = """
(() => {
  const out = [];
  document.querySelectorAll('div[role="listitem"]').forEach(it => {
    const lines = (it.innerText || "").split("\\n").map(x => x.trim()).filter(Boolean);
    const title = lines[0] || "";
    const bad = it.querySelector('[aria-invalid="true"]');
    const err = lines.slice(1).filter(l => /обязательн|укажите|выберите|неверн|ошиб|required|choose|invalid|enter a/i.test(l) && l.length < 200);
    if (bad || err.length) out.push({title, error: err[0] || "поле помечено как некорректное"});
  });
  return JSON.stringify(out);
})()
"""


def page_errors() -> list[dict]:
    """Что страница считает ошибкой: только то, что видно рядом с полем."""
    raw = ev(ERR_JS)
    return raw if isinstance(raw, list) else []


def repair(tries: list[dict], fields: list[dict]) -> dict:
    """Починить то, на что ругается форма, ответами из банка и базы тем."""
    import hh_forms_kb as kbm

    fixed, gave_up = [], []
    for item in tries:
        title = (item.get("title") or "").strip()
        target = next((f for f in fields if (f.get("title") or "").strip() == title), None)
        if not target:
            gave_up.append({"title": title, "why": "поле не найдено на странице"})
            continue
        idx = target.get("idx")
        ans = kbm.answer_for(target)
        if not ans or ans.get("type") == "missing":
            gave_up.append({"title": title, "why": "нет ответа в базе"})
            continue
        if ans.get("type") == "choice":
            res = choose_option(idx, ans["value"])
            (fixed if res == "ok" else gave_up).append(
                {"title": title, "set": ans["value"], "res": res} if res == "ok"
                else {"title": title, "why": f"вариант не выставился: {res}"})
        else:
            if fill_text(idx, ans["value"]):
                fixed.append({"title": title, "set": ans["value"][:60], "res": "ok"})
            else:
                gave_up.append({"title": title, "why": "поле не приняло текст"})
    return {"fixed": fixed, "gave_up": gave_up}

def open_form(url: str) -> int:
    """Открыть форму, дожидаясь браузера: занятый профиль — не повод сдаваться."""
    global OPEN_FAIL_REASON
    OPEN_FAIL_REASON = ""          # причина отказа относится к этому открытию, не к прошлому
    for attempt in (1, 2, 3):
        out = ab("open", url, timeout=300)
        if out.startswith("HH_BROWSER_"):
            OPEN_FAIL_REASON = out
            jlog(f"HH_FORM open_blocked attempt={attempt} reason={out}")
            time.sleep(20)
            continue
        ready = wait_ready(limit=6)
        if ready:
            jlog(f"HH_FORM open attempt={attempt} fields={ready}")
            return ready
        wall = login_wall()
        if wall:
            OPEN_FAIL_REASON = "login_required"
            jlog(f"HH_FORM open_wall reason=login_required page={wall!r}")
            return 0
        title = ev("document.title")
        jlog(f"HH_FORM open_retry attempt={attempt} title={title!r} url={ev('location.href')!r}")
        time.sleep(5)
    return 0


def wait_ready(limit: int = 25) -> int:
    for _ in range(limit):
        n = ev('document.querySelectorAll(\'div[role="listitem"]\').length') or 0
        if isinstance(n, int) and n > 0:
            return n
        time.sleep(1.5)
    return 0


def read_fields_ready(url: str, sec: int) -> list[dict]:
    """Поля страницы; пустое чтение перечитываем, а на первой странице — переоткрываем форму.

    2026-11-30: страница обнулилась уже после open (16:56:26 — 0 полей при живых 8),
    прогон ушёл в exit 4 «форма снята без сабмита», хотя через 36 секунд та же ссылка
    отдала 8 вопросов (16:57:02, logs/hh-forms/2026-11-30.log). Пустой дамп — это
    «ещё не отрисовалось», а не «полей нет». На первой странице заполнять было нечего,
    поэтому переоткрытие там ничего не стирает; со второй — нельзя, оно сбросит введённое.
    """
    fields: list[dict] = []
    for attempt in range(1, 7):
        fields = ev(DUMP_JS) or []
        if fields:
            return fields
        if attempt == 1:
            n = ev('document.querySelectorAll(\'div[role="listitem"]\').length')
            jlog(f"HH_FORM section={sec} wait_fields listitems={n}")
        time.sleep(2.0)
    if sec != 1:
        return []
    for reopen in range(1, 3):
        out = ab("open", url, timeout=300)
        if out.startswith("HH_BROWSER_"):
            jlog(f"HH_FORM section={sec} reopen_blocked attempt={reopen} reason={out}")
            return []
        wait_ready(10)
        fields = ev(DUMP_JS) or []
        if fields:
            jlog(f"HH_FORM section={sec} reopen={reopen} fields={len(fields)}")
            return fields
        time.sleep(3.0)
    return []


def stuck_required(fields: list[dict]) -> list[dict]:
    """Обязательные поля без ответа на странице, которая не ушла дальше.

    «Далее» не пропускает страницу, пока на ней есть обязательное поле без ответа.
    Раньше цикл в этом месте просто выходил: missing оставался пустым, прогон
    выглядел как «всё отвечено, но кнопки Отправить нет» — exit 4 и жалоба
    «форма снята без сабмита» (logs/hh-forms/answers/2026-11-25/20261125T162442Z-…).
    Теперь прогон называет поля, которые его держат.
    """
    out = []
    for f in fields or []:
        if not f.get("required"):
            continue
        if (f.get("chosen") or f.get("value") or "").strip():
            continue
        out.append({"idx": f.get("idx"),
                    "field": (f.get("title") or "").strip()[:120],
                    "why": "форма не перешла дальше: обязательное поле без ответа"})
    return out


def submit_with_repair(report: dict, attempts: int = 3) -> dict:
    """Отправить, самой разобрать ответ страницы, починить и отправить снова."""
    res = submit()
    time.sleep(3)
    report["submitted"] = res == "submit-clicked"
    jlog(f"HH_FORM submit={res}")
    conf = {"ok": False, "text": "", "url": ""}
    for attempt in range(1, attempts + 1):
        if not report["submitted"]:
            break
        wall = login_wall()
        if wall:
            report["blocked_reason"] = "login_required"
            jlog(f"HH_FORM LOGIN_REQUIRED stop repair {wall}")
            break
        conf = confirmation()
        if conf["ok"]:
            break
        errs = page_errors()
        jlog(f"HH_FORM retry={attempt} page_says={conf['text'][:120] or 'no receipt'} errors={len(errs)}")
        if attempt == attempts:
            break
        time.sleep(2)
        if errs:
            rep = repair(errs, ev(DUMP_JS) or [])
            report.setdefault("repairs", []).append(rep)
            jlog(f"HH_FORM repair fixed={len(rep['fixed'])} left={len(rep['gave_up'])}")
            if not rep["fixed"]:
                break
        res = submit()
        time.sleep(3)
        report["submitted"] = res == "submit-clicked"
    if not report["submitted"]:
        return conf
    conf = confirmation()
    report["confirmation"] = {"text": conf["text"], "url": conf["url"], "at": report.get("dumped_at")}
    report["submitted"] = bool(conf["ok"])
    if conf["ok"]:
        jlog(f"HH_FORM confirmed text={conf['text'][:160]}")
    else:
        flagged = [x.get("title") for x in page_errors()]
        jlog(f"HH_FORM SUBMIT_UNCONFIRMED page_said={conf['text'][:200] or 'nothing'} flagged={flagged[:6]}")
        jlog(f"HH_FORM SUBMIT_DIAGNOSIS repairs={report.get('repairs')}")
    return conf

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--role")
    ap.add_argument("--resume", default="37a93509ff0ef862850039ed1f357444756342")
    ap.add_argument("--sections", type=int, default=0,
                    help="сколько секций пройти вперёд (0 = все, пока есть «Далее»/«Отправить»)")
    ap.add_argument("--submit", action="store_true", help="отправить, если всё обязательное заполнено")
    ap.add_argument("--out")
    ap.add_argument("--dump-only", action="store_true")
    ap.add_argument("--force", action="store_true", help="игнорировать journal отправленных анкет")
    ap.add_argument("--answers", help="JSON с ответами под эту форму: {fields: [{idx, type: text|choice|multi, value}]}")
    args = ap.parse_args()

    slug_hint = re.sub(r"[^a-z0-9]+", "-", (args.role or "form").lower()).strip("-")

    # Стена входа Google снимается только человеком: до его входа форма не открывается
    # вовсе. Повтор тратит лиз и пишет ещё один прогон-неудачу (2026-11-27..29 — пять
    # подряд `login_required` на одной ссылке). Показываем отметку и не открываем страницу.
    if not args.force:
        try:
            import hh_forms_queue
            row = hh_forms_queue._state().get(args.url) or {}
        except Exception:  # noqa: BLE001
            row = {}
        if row.get("status") == "login_required":
            jlog(f"HH_FORM LOGIN_WALL_PENDING url={args.url} — нужен один вход кандидата "
                 f"(снять отметку: hh_forms_queue.py reopen --url {args.url})")
            return 6

    session = hh_session.start(args.url, args.role or "", slug_hint) if hh_session else ""
    if session:
        jlog(f"HH_SESSION start={session} url={args.url} role={args.role}")
    if not args.force and SUBMISSIONS.exists():
        for line in SUBMISSIONS.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("url") == args.url:
                jlog(f"HH_FORM_ALREADY_SUBMITTED at={rec.get('at')} url={args.url}")
                return 0

    # Стена входа Google снимается только человеком: до его входа форма не открывается
    # вовсе. Повтор тратит лиз и пишет ещё один прогон-неудачу (2026-11-27..29 — пять
    # подряд `login_required` на одной ссылке). Показываем отметку и не открываем страницу.
    if not args.force:
        try:
            import hh_forms_queue
            row = hh_forms_queue._state().get(args.url) or {}
        except Exception:  # noqa: BLE001
            row = {}
        if row.get("status") == "login_required":
            jlog(f"HH_FORM LOGIN_WALL_PENDING url={args.url} — нужен один вход кандидата "
                 f"(снять отметку: hh_forms_queue.py reopen --url {args.url})")
            return 6

    if open_form(args.url) == 0:
        # Форму не открыли. Разделяем два разных отказа: браузер не наш (лиз),
        # и страница реально не готова. Второй случай лечится ожиданием,
        # первый — нет, и повторный eval только добавит мусора в журнал.
        reason = str(OPEN_FAIL_REASON or "")
        browser_blocked = reason.startswith("HH_BROWSER_")
        # Стена входа в Google — не наш отказ и не повод для повторов: пока человек
        # не вошёл руками, любая попытка упрётся в эту же страницу.
        login_blocked = reason == "login_required"
        if browser_blocked:
            jlog(f"HH_FORM_BLOCKED reason={reason} url={args.url}")
        elif login_blocked:
            jlog(f"HH_FORM LOGIN_WALL url={args.url} — нужен ручной вход в Google")
        else:
            jlog(f"HH_FORM_NOT_READY url={args.url} title={ev('document.title')}")
        if session:
            hh_session.finish(session, 6 if login_blocked else (5 if browser_blocked else 2), None,
                              {"mode": "blocked", "reason": reason[:200],
                               "missing": 0, "submitted": False, "repairs": 0})
            # Попытка без страницы — тоже запись: иначе оценка процесса не увидит провал.
            try:
                import hh_answers_log
                blocked_path = hh_answers_log.write_blocked(session, args.url, args.role or "", reason)
                jlog(f"HH_ANSWERS out={blocked_path}")
            except Exception as exc:  # noqa: BLE001
                jlog(f"HH_ANSWERS FAILED {exc}")
            # Повтор живёт в очереди форм, а не в отдельном списке переделок.
            try:
                import hh_forms_queue
                hh_forms_queue.mark(args.url, "login_required" if login_blocked else "blocked",
                                    note=(reason or "")[:200])
                jlog("HH_QUEUE " + ("login_required" if login_blocked else "blocked"))
            except Exception as exc:  # noqa: BLE001
                jlog(f"HH_QUEUE FAILED {exc}")
            jlog(f"HH_SESSION done={session} exit={6 if login_blocked else (5 if browser_blocked else 2)}")
        if login_blocked:
            # Метка стены: очередь не должна долбить её каждые полчаса.
            (ROOT / "state/forms/login_wall.json").write_text(
                json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "url": args.url, "reason": "google_signin"}, ensure_ascii=False),
                encoding="utf-8")
        return 6 if login_blocked else (5 if browser_blocked else 2)

    person = candidate()
    vals = identity_values(person, args.resume)
    report = {"url": args.url, "role": args.role, "dumped_at": None, "sections": [], "missing": [], "submitted": False}

    # Сколько страниц в форме — знает только форма: идём вперёд, пока есть «Далее»,
    # и останавливаемся там, где уже есть «Отправить». Гадать числом больше не нужно.
    auto = args.sections <= 0
    pages_max = 12 if auto else max(1, args.sections)
    progress = ROOT / "state/forms" / f"{slug_hint}.progress.json"
    resumed_from = 0
    try:
        prev = json.loads(progress.read_text(encoding="utf-8"))
        if prev.get("url") == args.url and int(prev.get("page_reached") or 0):
            resumed_from = int(prev["page_reached"])
            jlog(f"HH_FORM resume from page={resumed_from} (прошлый заход оборвался)")
    except Exception:  # noqa: BLE001
        pass
    prev_sig = None
    for sec in range(1, pages_max + 1):
        # страница может отрендериться позже, чем появятся listitem: не сдаваться
        # после одного пустого чтения и переоткрыть форму на первой странице
        # (2026-11-30: fields=0 при живых 8 вопросах — exit 4 вместо отправки)
        fields = read_fields_ready(args.url, sec)
        if not fields:
            jlog(f"HH_FORM section={sec} empty_page url={ev('location.href')!r}")
            report["incomplete"] = f"empty_page:{sec}"
            break
        sig = tuple((f.get("title") or "").strip() for f in fields if (f.get("title") or "").strip())
        if sec > 1 and sig and sig == prev_sig:
            stuck = stuck_required(fields)
            report["dumped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            report["sections"].append({"section": sec, "fields": fields})
            report["missing"].extend(stuck)
            report["stalled"] = {"section": sec, "fields": len(fields), "required_empty": len(stuck)}
            jlog(f"HH_FORM section={sec} next=stalled-same-page "
                 f"(страница не ушла дальше: обязательных без ответа {len(stuck)})")
            break
        prev_sig = sig
        report["dumped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        report["sections"].append({"section": sec, "fields": fields})

        if args.dump_only:
            break

        # 0) роль выбираем ПЕРВОЙ: смена роли перерисовывает секцию и стирает поля
        if sec == 1 and args.role:
            role_field = next((f for f in fields if args.role in (f.get("options") or [])), None)
            if role_field:
                status = choose_option(role_field["idx"], args.role)
                jlog(f"HH_FORM role_select={status} filled=[]")
                if kb is not None:
                    kb.remember_role(args.role)
                time.sleep(2.0)
                fields = ev(DUMP_JS) or []

        filled, chosen, missing = [], [], []
        rules = answers_bank()
        payload = payload_map(args.answers)
        for f in fields:
            title = (f.get("title") or "").strip()
            if not title:
                continue
            # 0) ответ под эту конкретную форму: сильнее банка ответов, потому что
            # разовая анкета под роль требует своих текстов и диапазонов.
            pl = payload.get(f["idx"])
            if pl:
                kind = str(pl.get("type") or "text").lower()
                if kind == "text":
                    val = str(pl.get("value") or "")
                    if fill_text(f["idx"], val):
                        filled.append({"idx": f["idx"], "field": title[:60], "value": val,
                                       "source": "payload"})
                    elif f.get("required"):
                        missing.append({"idx": f["idx"], "field": title[:120],
                                        "why": "поле не приняло текст (payload)"})
                    continue
                if kind in ("choice", "multi"):
                    want = pl.get("value")
                    opts = want if isinstance(want, list) else [str(want or "")]
                    if kind == "multi":
                        res = choose_multi(f["idx"], opts)
                        if res["clicked"]:
                            chosen.append({"idx": f["idx"], "field": title[:60],
                                           "value": res["checked"], "source": "payload"})
                        if f.get("required") and (res["missed"] or res["failed"] or not res["checked"]):
                            missing.append({"idx": f["idx"], "field": title[:120],
                                            "why": f"чекбоксы не отметились: {res['missed'] or res['failed']}",
                                            "options": f.get("options") or []})
                        continue
                    status = choose_option(f["idx"], opts[0])
                    if status == "clicked" and opts[0] in checked_options(f["idx"]):
                        chosen.append({"idx": f["idx"], "field": title[:60], "value": opts[0],
                                       "source": "payload"})
                    elif f.get("required"):
                        missing.append({"idx": f["idx"], "field": title[:120],
                                        "why": f"вариант не выставился ({status}): {opts[0][:60]}",
                                        "options": f.get("options") or []})
                    continue
            # 1) блок «кто я» — по смыслу заголовка, а не по позиции
            ident = None
            low = title.lower()
            ident = identity_field(low, person, vals, args.resume)
            if ident is not None and not f.get("options"):
                if fill_text(f["idx"], ident):
                    filled.append({"idx": f["idx"], "field": title[:60], "value": ident})
                elif f.get("required"):
                    missing.append({"idx": f["idx"], "field": title[:120], "why": "нет данных в профиле (необязательное поле пустое)"})
                continue
            # 1a) таблица (много строк-вопросов в одном поле): заполняем по строкам
            if f.get("grid") or f.get("rows"):
                fill_grid(f, chosen, missing)
                continue
            # 2) роль уже выбрана — не считаем её неотвеченной
            if f.get("options") and args.role and args.role in (f.get("options") or []):
                if f.get("chosen"):
                    chosen.append({"idx": f["idx"], "field": title[:60], "value": f["chosen"]})
                continue
            # 3) банк ответов
            ans = pick_answer(f, rules)
            if ans is None and kb is not None:
                cand = kb.answer_for(f)
                if cand and cand.get("type") in ("choice", "text"):
                    ans = cand
                elif cand and cand.get("type") == "compose" and f.get("required"):
                    jlog(f"HH_FORM COMPOSE_NEEDED topic={cand['topic']} question={title[:90]}")
                    missing.append({"idx": f["idx"], "field": title[:120],
                                    "why": f"нужен свежий ответ (тема {cand['topic']})",
                                    "options": f.get("options") or [], "topic": cand["topic"],
                                    "compose": True})
                    continue
            if ans:
                if ans["type"] == "choice":
                    status = choose_option(f["idx"], ans["value"])
                    if status == "clicked":
                        chosen.append({"idx": f["idx"], "field": title[:60], "value": ans["value"], "topic": ans.get("topic")})
                    elif f.get("required"):
                        missing.append({"idx": f["idx"], "field": title[:120], "why": f"вариант не найден: {status}", "topic": ans.get("topic")})
                else:
                    if fill_text(f["idx"], ans["value"]):
                        filled.append({"idx": f["idx"], "field": title[:60], "value": ans["value"], "topic": ans.get("topic")})
                continue
            # единственный вариант (согласие, акцепт условий) — не выбор, а факт формы
            if f.get("options") and len(f["options"]) == 1:
                only = f["options"][0]
                status = choose_option(f["idx"], only)
                if status == "clicked":
                    chosen.append({"idx": f["idx"], "field": title[:60], "value": only,
                                   "topic": "form_single_option"})
                    continue

            if f.get("required"):
                why, topic = "нет данных в профиле", None
                if kb is not None:
                    hit = kb.match(title)
                    topic = hit.get("topic")
                    why = {"hit": f"тема {topic} без ответа",
                           "propose": f"возможно тема {topic} ({hit.get('score')})"}.get(hit.get("verdict"),
                                                                                       "нет данных в профиле")
                    kb.log_question(title, hit.get("verdict", "none"), topic, hit.get("score", 0.0),
                                    args.url, args.role or "")
                missing.append({"idx": f["idx"], "field": title[:120], "why": why, "options": f.get("options") or [], "topic": topic})

        # проверка: значения реально держатся в форме
        after = ev(DUMP_JS) or []
        mism = []
        for item in filled:
            got = (after[item["idx"]].get("value") if item["idx"] < len(after) else "") or ""
            if got.strip() != str(item["value"]).strip():
                mism.append({"field": item["field"], "want": item["value"][:60], "got": got[:60]})
        report.setdefault("sections_state", []).append(
            {"section": sec, "filled": filled, "chosen": chosen, "missing": missing, "mismatches": mism}
        )
        report["missing"].extend(missing)
        jlog(f"HH_FORM section={sec} fields={len(fields)} filled={len(filled)} chosen={len(chosen)} "
              f"missing={len(missing)} verify_mismatch={len(mism)}")

        report["page_reached"] = sec
        try:
            progress.parent.mkdir(parents=True, exist_ok=True)
            progress.write_text(json.dumps({"url": args.url, "role": args.role,
                                            "page_reached": sec, "at": report["dumped_at"]},
                                           ensure_ascii=False), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass

        if auto and has_submit():
            jlog(f"HH_FORM section={sec} last-page=submit-button")
            break
        if auto or sec < pages_max:
            step = advance()
            jlog(f"HH_FORM section={sec} next={step}")
            if step != "next-clicked":
                break
            time.sleep(2.5)
            if wait_ready(10) == 0:
                jlog("HH_FORM_NOT_READY after_next")
                break

    seen, uniq = set(), []
    for m in report["missing"]:
        key = (m["field"], m["why"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(m)
    report["missing"] = uniq

    if args.submit and not report["missing"]:
        conf = submit_with_repair(report)
        if report["submitted"]:
            SUBMISSIONS.parent.mkdir(parents=True, exist_ok=True)
            with SUBMISSIONS.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"at": report["dumped_at"], "url": args.url, "role": args.role,
                                     "submitted": True, "confirmation": conf["text"],
                                     "repairs": report.get("repairs") or [],
                                     "answered": sum(len(s.get("filled") or []) + len(s.get("chosen") or [])
                                                     for s in (report.get("sections_state") or []))}, ensure_ascii=False) + "\n")
    elif args.submit:
        jlog(f"HH_FORM submit=blocked missing={len(report['missing'])}")

    if args.submit and not report.get("submitted") and not report["missing"]:
        wall = login_wall()
        if wall:
            report["blocked_reason"] = "login_required"
            jlog(f"HH_FORM LOGIN_REQUIRED {wall}")
            try:
                import hh_forms_queue
                hh_forms_queue.mark(args.url, "login_required", note=wall[:200])
                jlog("HH_QUEUE login_required")
            except Exception as exc:  # noqa: BLE001
                jlog(f"HH_QUEUE FAILED {exc}")
    if report.get("submitted"):
        try:
            progress.unlink()
        except Exception:  # noqa: BLE001
            pass

    slug = re.sub(r"[^a-z0-9]+", "-", (args.role or "form").lower()).strip("-")
    # Реально ушедшие значения лежат в sections_state: переносим их в снимок полей,
    # иначе текстовая копия показывает «пусто» при отправленной анкете (баг 2026-11-30).
    for st in report.get("sections_state") or []:
        snapshot = next((s for s in report["sections"] if s["section"] == st["section"]), None)
        if not snapshot:
            continue
        for item in (st.get("filled") or []) + (st.get("chosen") or []):
            idx = item.get("idx")
            if isinstance(idx, int) and 0 <= idx < len(snapshot["fields"]):
                snapshot["fields"][idx]["value"] = item["value"]
    report["answered"] = sum(len(s.get("filled") or []) + len(s.get("chosen") or [])
                             for s in (report.get("sections_state") or []))
    # Код выхода считается до записи журнала: он и есть отличие «не хватило ответов»
    # (3) от «страница не дала работать» (4/5/6) в тексте анкеты.
    if report.get("blocked_reason") == "login_required":
        code = 6
    elif report["missing"]:
        code = 3
    elif args.submit and not report.get("submitted"):
        code = 4          # форма не подтвердила приём — успехом не считаем
    else:
        code = 0
    out = Path(args.out) if args.out else ROOT / "state/forms" / f"{slug}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    report["exit_code"] = code
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    jlog(f"HH_FORM out={out}")
    # Текстовая копия анкеты — жёсткое правило, не опция: JSON перезаписывается, текст остаётся.
    copy_path = write_answers_copy(report, session or "", exit_code=code)
    measure_after_run(copy_path, report)
    for m in report["missing"]:
        print(f"  MISSING [{m['why']}] {m['field']}")
    if session:
        hh_session.finish(session, code, out, {"missing": len(report["missing"]),
                                               "submitted": bool(report.get("submitted")),
                                               "repairs": len(report.get("repairs") or []),
                                               "mode": "submit" if args.submit else "dump"})
        jlog(f"HH_SESSION done={session} exit={code}")
    return code

if __name__ == "__main__":
    sys.exit(main())
