#!/usr/bin/env python3
"""HH переписки: выход из отказных чатов + поиск вопросов работодателей.

Детерминированный preflight для cron-джобы «HH переписки». Ничего не решает
сам про содержание переписки: он только
  1) выходит из чатов, где работодатель отказал, — но лишь внутри окна
     последних WINDOW_DAYS суток (старые отказы остаются как есть);
  2) собирает переписки, где последним писал работодатель и это не отказ,
     чтобы модель прочитала их и нашла вопросы/анкеты, требующие ответа.

Состояние: state/hh_chats_state.json (что уже покинуто и что уже показано).
Вывод: /tmp/hh_chats_report.txt для агента; при отсутствии вопросов печатает
{"wakeAgent": false}, и джоба не тратит модель.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hh_chat_answer as CHAT_PIPELINE  # тот же банк, что у анкет
import hh_forms_queue as FORMS_QUEUE  # очередь анкет: чат может её пополнить

ROOT = Path("/data/.hermes/profiles/orchestrator")
LEASE_HELPER = ROOT / "scripts" / "hh_browser_lease.py"
WATCHDOG = ROOT / "scripts" / "hh-session-watchdog.sh"
PROFILE = ROOT / ".chrome-hh-chats"
STATE_PATH = ROOT / "state" / "hh_chats_state.json"
REPORT_PATH = ROOT / "state" / "hh_chats_report_latest.json"
AGENT_CONTEXT = Path("/tmp/hh_chats_report.txt")
BASE = "https://chatik.hh.ru/chatik/api"
WINDOW_DAYS = 14
REMIND_HOURS = int(os.getenv("HH_CHATS_REMIND_HOURS", "4"))
TELEGRAM_HANDLE = re.compile(r"(?<![\w.])@[A-Za-z][A-Za-z0-9_]{3,}")
MAX_LEAVE_PER_RUN = 6
THREAD_MESSAGES = 6
VAC_CACHE_PATH = ROOT / "state" / "hh_vacancy_archive.json"
VAC_TTL_HOURS = int(os.getenv("HH_VACANCY_TTL_HOURS", "12"))

ENV = dict(os.environ)
ENV.update(
    {
        "HH_BROWSER_LEASE_STATE": "/tmp/hermes-hh-browser-lease-chats.json",
        "HH_BROWSER_LEASE_LOCK": "/tmp/hermes-hh-browser-lease-chats.lock",
        "HOME": str(ROOT / "home"),
    }
)

AB = ["/usr/local/bin/agent-browser", "--profile", str(PROFILE)]

JS_FETCH_CHATS = """
(async () => {
  const cut = Date.parse(%CUT%);
  let from = null, out = [], guard = 0, found = null, oldStreak = 0, pages = 0;
  while (guard++ < 200) {
    const url = "%BASE%/chats" + (from !== null ? "?from=" + from : "");
    const r = await fetch(url, {headers: {"Accept": "application/json"}, credentials: "include"});
    if (!r.ok) return JSON.stringify({error: "chats_http_" + r.status});
    const j = await r.json();
    const c = j.chats;
    found = c.found;
    pages++;
    let pageHasFresh = false;
    for (const it of c.items) {
      const ts = Date.parse(((it.lastMessage || {}).creationTime) || it.lastActivityTime || 0);
      if (ts >= cut) pageHasFresh = true;
      if (!(ts >= cut)) continue;
      const lm = it.lastMessage || {};
      const wt = lm.workflowTransition || {};
      out.push({
        id: it.id,
        unread: it.unreadCount || 0,
        unk: (it.resources && it.resources.UNKNOWN) || [],
        leave: ((it.operations || {}).allowed || []).includes("LEAVE_CHAT"),
        st: wt.applicantState || null,
        activity: it.lastActivityTime || null,
        last: {
          id: lm.id || null,
          p: lm.participantId || null,
          me: it.currentParticipantId || null,
          t: lm.creationTime || null,
          txt: (lm.text || "").slice(0, 1200),
          type: lm.type || null
        }
      });
    }
    oldStreak = pageHasFresh ? 0 : oldStreak + 1;
    // Список упорядочен по свежести (с локальными перестановками на границах
    // страниц), поэтому двух подряд страниц целиком старше окна достаточно.
    if (oldStreak >= 2) break;
    if (c.nextFrom === null || c.nextFrom === undefined) break;
    from = c.nextFrom;
  }
  return JSON.stringify({found: found, pages: pages, scanned: out.length, items: out});
})()
"""

JS_FETCH_THREADS = """
(async () => {
  const ids = %IDS%;
  const out = {};
  for (const id of ids) {
    try {
      const r = await fetch("%BASE%/chat_data?chatId=" + id + "&reason=connect&do_not_track_session_events=false",
        {headers: {"Accept": "application/json"}, credentials: "include"});
      const j = await r.json();
      const c = j.chat || {};
      const msgs = ((c.messages || {}).items || []).map(m => ({
        p: m.participantId || null,
        t: m.creationTime || null,
        txt: (m.text || "").slice(0, 1600),
        type: m.type || null
      }));
      out[id] = {
        ok: r.ok,
        me: c.currentParticipantId || null,
        ops: (c.operations || {}).allowed || [],
        left: !((c.operations || {}).allowed || []).includes("LEAVE_CHAT"),
        display: j.display || null,
        unread: c.unreadCount || 0,
        vac: (((c.resources || {}).VACANCY) || [None])[0],
        messages: msgs.slice(-%MSGS%)
      };
    } catch (e) {
      out[id] = {ok: false, error: String(e).slice(0, 200)};
    }
  }
  return JSON.stringify(out);
})()
"""

JS_UI_MENU = """(() => {
  const b = [...document.querySelectorAll("button")].find(
    e => /^menu$/i.test((e.getAttribute("aria-label") || e.innerText || "").trim())
  );
  if (!b) return "no_menu";
  b.click();
  return "menu";
})()"""

JS_UI_LEAVE_ITEM = """(() => {
  const b = document.querySelector("[data-qa=chatik-chat-leave-chat]");
  if (!b) return "no_leave_item";
  b.click();
  return "leave_item";
})()"""

JS_UI_LEAVE_CONFIRM = """(() => {
  const b = document.querySelector("[data-qa=chatik-leave-chat-confirm-button]");
  if (!b) return "no_confirm";
  b.click();
  return "confirmed";
})()"""

JS_UI_LEFT_MARK = """(() => {
  const t = (document.body.innerText || "").toLowerCase();
  return (t.includes("left the chat") || t.includes("вышел из чата")) ? "left" : "unknown";
})()"""


def die(msg: str, code: int = 1) -> None:
    print(msg)
    print(json.dumps({"wakeAgent": False}))
    sys.exit(code)


# --- link / intent detection -------------------------------------------------
# Чат работодателя почти всегда содержит либо приглашение «резюме на
# рассмотрении» (действий не требуется), либо просьбу что-то сделать: открыть
# анкету, выбрать слот собеседования, написать в мессенджер. Модель не должна
# вычитывать весь список, чтобы это понять, — тип действия считается здесь.

URL_RE = re.compile(r"https?://[^\s<>\"'()\[\]]+")

FORM_HOSTS = (
    "docs.google.com/forms",
    "forms.gle",
    "forms.yandex",
    "forms.office.com",
    "forms.office",
    "typeform.com",
    "talantix.ru",
    "anketolog.ru",
    "jotform.com",
    "airtable.com/shr",
    "notion.site",
    "surveymonkey",
    "forms.heyform",
    "tally.so",
)
CALENDAR_HOSTS = (
    "calendar.app.google",
    "calendly.com",
    "cal.com",
    "calendar.google.com",
    "meet.google.com",
    "zoom.us",
)
CONTACT_HOSTS = ("t.me", "wa.me", "telegram.me")

FORM_WORDS = (
    "заполните",
    "заполнить",
    "анкет",
    "опрос",
    "форму",
    "форме",
    "form",
)
ACTION_WORDS = (
    "напишите",
    "свяжитесь",
    "позвоните",
    "ответьте",
    "пришлите",
    "укажите",
    "выберите",
    "подтвердите",
    "пройдите",
    "забронируйте",
    "выберите время",
    "когда вам удобно",
    "собеседован",
    "тестовое задание",
)
ACK_WORDS = (
    "резюме на рассмотрении",
    "резюме находится на этапе рассмотрения",
    "рассмотрим ваше резюме",
    "рассмотрим его более детально",
    "вернемся к вам с ответом",
    "вернёмся к вам с ответом",
    "если навыки и опыт подойдут",
    "мы свяжемся с вами",
    "спасибо за отклик",
    "спасибо за интерес",
)


def employer_links(msgs, me) -> list[str]:
    """Unique http(s) links written by the employer, in thread order."""
    seen, out = set(), []
    for m in msgs:
        if not m.get("p") or m.get("p") == me:
            continue
        for url in URL_RE.findall(m.get("txt") or ""):
            url = url.rstrip(".,;:!?)»")
            if url not in seen:
                seen.add(url)
                out.append(url)
    return out


def classify_links(urls) -> dict:
    forms, calendars, contacts, other = [], [], [], []
    for url in urls:
        low = url.lower()
        if any(h in low for h in FORM_HOSTS) or "/forms/" in low:
            forms.append(url)
        elif any(h in low for h in CALENDAR_HOSTS):
            calendars.append(url)
        elif any(h in low for h in CONTACT_HOSTS):
            contacts.append(url)
        else:
            other.append(url)
    return {"forms": forms, "calendars": calendars, "contacts": contacts, "other": other}


def triage(text: str, links: dict) -> tuple[bool, str, str]:
    """Decide whether the employer's last message needs action.

    Returns (needs_action, kind, reason). kind is one of
    form | calendar | contact | question | ack.
    """
    low = (text or "").lower()
    if links["forms"]:
        return True, "form", "ссылка на анкету"
    if links["calendars"]:
        return True, "calendar", "ссылка на слот собеседования"
    if links["contacts"]:
        return True, "contact", "просят написать в мессенджер"
    handle = TELEGRAM_HANDLE.search(text or "")
    if handle:
        # «напишите в тг @recruiter_handle» — ссылки нет, но действие есть
        return True, "contact", f"просят написать в телеграм {handle.group(0)}"
    if any(w in low for w in FORM_WORDS) and "?" in text:
        return True, "question", "просят заполнить форму без ссылки"
    if any(w in low for w in ACTION_WORDS):
        return True, "question", "прямая просьба в тексте"
    if "?" in text:
        return True, "question", "вопрос работодателя"
    if any(w in low for w in ACK_WORDS):
        return False, "ack", "уведомление, ответа не требует"
    return False, "ack", "нет вопроса и ссылки"


def run(cmd, timeout=180, env=None):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env or ENV)


def browser(js: str, timeout=120, attempts: int = 3):
    """Run JS in the HH chats profile and return parsed JSON payload."""
    proc = None
    for attempt in range(attempts):
        proc = run(AB + ["eval", js], timeout=timeout)
        out = (proc.stdout or "").strip()
        if proc.returncode == 0 and out:
            break
        err = (proc.stderr or "").strip()[:400]
        # CDP can report Runtime.evaluate timeout while the page is still busy
        # after navigation; a short pause plus retry is enough.
        if "CDP command timed out" in err and attempt + 1 < attempts:
            time.sleep(5)
            continue
        raise RuntimeError(f"browser_eval_failed rc={proc.returncode} {err}")
    else:
        raise RuntimeError("browser_eval_failed_after_retries")
    if proc.returncode != 0 or not out:
        raise RuntimeError(f"browser_eval_failed rc={getattr(proc, 'returncode', '?')}")
    try:
        value = json.loads(out)
    except json.JSONDecodeError:
        raise RuntimeError(f"browser_eval_not_json {out[:300]}")
    if isinstance(value, str):
        value = json.loads(value)
    return value


def js_chats(cut_iso: str) -> str:
    return JS_FETCH_CHATS.replace("%CUT%", json.dumps(cut_iso)).replace("%BASE%", BASE)


def js_threads(ids) -> str:
    return (
        JS_FETCH_THREADS.replace("%IDS%", json.dumps(ids))
        .replace("%MSGS%", str(THREAD_MESSAGES))
        .replace("%BASE%", BASE)
    )


def load_state() -> dict:
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("not a dict")
    except (FileNotFoundError, json.JSONDecodeError, ValueError, OSError):
        data = {}
    data.setdefault("left", {})
    data.setdefault("reported", {})
    data.setdefault("handled", {})
    return data


def save_state(state: dict) -> None:
    state["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE_PATH)


def chat_title(display, fallback: str) -> tuple[str, str]:
    """Return (vacancy, company) from chat_data display payload when present."""
    vac = company = ""
    if isinstance(display, dict):
        for key in ("title", "vacancyName", "vacancyTitle"):
            if isinstance(display.get(key), str):
                vac = display[key]
                break
        for key in ("subtitle", "companyName", "employerName"):
            if isinstance(display.get(key), str):
                company = display[key]
                break
    return (vac or fallback, company)


def load_vac_cache() -> dict:
    try:
        return json.loads(VAC_CACHE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_vac_cache(cache: dict) -> None:
    try:
        VAC_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = VAC_CACHE_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(VAC_CACHE_PATH)
    except Exception as exc:  # never fail the run because of the cache
        print(f"vac_cache_save_failed={exc}")


def vacancy_archived(vacancy_ids, cache: dict) -> dict:
    """Map vacancy_id -> True/False for archived state, reading hh.ru публичную страницу.

    Признак архива — маркер `vacancy-archive-description` на странице вакансии.
    Результаты кэшируются на VAC_TTL_HOURS, чтобы не дёргать hh.ru каждые 4 часа.
    """
    import gzip
    import urllib.request
    from concurrent.futures import ThreadPoolExecutor

    now = datetime.now(timezone.utc)
    out: dict[str, bool] = {}
    todo = []
    for vid in {str(v) for v in vacancy_ids if v}:
        rec = cache.get(vid) or {}
        checked = rec.get("checked_at")
        fresh = False
        if checked:
            try:
                age = (now - datetime.fromisoformat(checked)).total_seconds() / 3600
                fresh = age < VAC_TTL_HOURS
            except Exception:
                fresh = False
        if fresh:
            out[vid] = bool(rec.get("archived"))
        else:
            todo.append(vid)

    def probe(vid: str) -> tuple[str, bool | None]:
        req = urllib.request.Request(
            f"https://hh.ru/vacancy/{vid}",
            headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"},
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                raw = resp.read()
            if raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            html = raw.decode("utf-8", "ignore")
            return vid, ("vacancy-archive-description" in html)
        except Exception:
            return vid, None

    if todo:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for vid, arch in pool.map(probe, todo[:60]):
                if arch is None:
                    continue
                out[vid] = arch
                cache[vid] = {"archived": arch, "checked_at": now.isoformat(timespec="seconds")}
        save_vac_cache(cache)
    return out


def short(text: str, limit: int = 900) -> str:
    text = (text or "").replace("\r", " ").strip()
    text = " ".join(text.split())
    return text[:limit] + ("…" if len(text) > limit else "")


def eval_raw(js: str, timeout=120) -> str:
    proc = run(AB + ["eval", js], timeout=timeout)
    return (proc.stdout or proc.stderr or "").strip()[:200]


def ui_leave(chat_id: str) -> tuple[bool, str]:
    """Leave one chat through the real UI: menu -> Leave the chat -> confirm.

    Returns (left, detail). Verification is done by the caller via chat_data,
    this function only reports what the interface answered.
    """
    step = "open"
    run(AB + ["open", f"https://hh.ru/chat/{chat_id}"], timeout=150)
    time.sleep(4)
    step = "menu"
    res = eval_raw(JS_UI_MENU)
    if '"menu"' not in res and "menu" not in res:
        return False, f"{step}:{res}"
    time.sleep(2)
    step = "leave_item"
    res = eval_raw(JS_UI_LEAVE_ITEM)
    if "leave_item" not in res:
        return False, f"{step}:{res}"
    time.sleep(2)
    step = "confirm"
    res = eval_raw(JS_UI_LEAVE_CONFIRM)
    if "confirmed" in res:
        time.sleep(4)
        mark = eval_raw(JS_UI_LEFT_MARK)
        return True, f"confirm_ok mark={mark}"
    # новый интерфейс HH выходит из чата сразу после клика по пункту меню,
    # подтверждения нет — проверяем факт выхода по chat_data, а не по диалогу
    info = (browser(js_threads([int(chat_id)]), timeout=180) or {}).get(chat_id) or {}
    if info.get("left"):
        mark = eval_raw(JS_UI_LEFT_MARK)
        return True, f"left_without_confirm mark={mark}"
    return False, f"{step}:{res}"


def main() -> None:
    now = datetime.now(timezone.utc)
    cut_dt = now - timedelta(days=WINDOW_DAYS)
    cut_iso = cut_dt.isoformat(timespec="milliseconds")
    state = load_state()

    lease = None
    for attempt in range(7):
        lease = run([sys.executable, str(LEASE_HELPER), "acquire", "chats", "--ttl", "1800", "--max-commands", "60"])
        if lease.returncode == 0 and (lease.stdout or "").strip():
            break
        if attempt < 6:
            time.sleep(20)
    token = (lease.stdout or "").strip().splitlines() if lease else []
    token = token[-1].strip() if token else ""
    if not lease or lease.returncode != 0 or not token:
        print("DEFERRED_BROWSER_BUSY")
        print(json.dumps({"wakeAgent": False}))
        return

    released = False

    def release():
        nonlocal released
        if not released:
            released = True
            run([sys.executable, str(LEASE_HELPER), "release", token], timeout=60)

    try:
        wd = run([str(WATCHDOG)], timeout=300)
        if wd.returncode != 0:
            print("HH_CHATS_AUTH_FAILED")
            print((wd.stdout or "")[-500:])
            die("HH_CHATS_SESSION_UNHEALTHY")

        run(AB + ["open", "https://hh.ru/chat"], timeout=180)
        chats = browser(js_chats(cut_iso), timeout=240)
        if "error" in chats:
            die(f"HH_CHATS_LIST_FAILED {chats['error']}")

        items = chats.get("items") or []
        leave_queue = []
        candidates = []

        # chat_data по всем живым чатам: нужен vacancy id, чтобы понять, ушла ли
        # вакансия в архив (архив — вторая причина выйти из чата)
        open_ids = [int(i["id"]) for i in items if str(i["id"]) not in state["left"]]
        threads_all = browser(js_threads(open_ids), timeout=420) if open_ids else {}
        vac_cache = load_vac_cache()
        vac_for = {cid: (info or {}).get("vac") for cid, info in threads_all.items()}
        arch_map = vacancy_archived(vac_for.values(), vac_cache)
        archived_chats = {
            cid for cid, vid in vac_for.items() if vid and arch_map.get(str(vid))
        }

        for it in items:
            last = it.get("last") or {}
            ts = last.get("t") or it.get("activity") or ""
            cid = str(it["id"])
            is_discard = ("discard_by_employer" in (it.get("unk") or [])) or it.get("st") == "DISCARD"
            if is_discard:
                if it.get("leave") and cid not in state["left"]:
                    leave_queue.append({**it, "_why": "discard"})
                continue
            # вакансия в архиве: отклики закрыты, чат никуда не ведёт
            if cid in archived_chats and it.get("leave") and cid not in state["left"]:
                leave_queue.append({**it, "_why": "vacancy_archived"})
                continue
            employer_last = bool(last.get("p")) and last.get("p") != last.get("me")
            if not employer_last:
                continue
            if cid in state["reported"] and state["reported"][cid] == ts:
                continue
            candidates.append(it)

        leave_queue.sort(key=lambda i: (i.get("last") or {}).get("t") or "", reverse=True)
        leave_batch = leave_queue[:MAX_LEAVE_PER_RUN]
        candidates.sort(key=lambda i: (i.get("last") or {}).get("t") or "", reverse=True)

        left_now = []
        leave_failed = []
        threads = {}
        why_for = {str(i["id"]): i.get("_why", "discard") for i in leave_batch}
        if leave_batch:
            ids = [int(i["id"]) for i in leave_batch]
            pre = {str(cid): (threads_all.get(str(cid)) or {}) for cid in ids}
            attempts = []
            dry = os.getenv("HH_CHATS_DRY_RUN") == "1"
            for it in leave_batch:
                cid = str(it["id"])
                if dry:
                    vac_d, comp_d = chat_title((pre.get(cid) or {}).get("display"), "")
                    print(f"HH_DRY_LEAVE chat={cid} why={why_for.get(cid)} vacancy={short(vac_d, 80)} company={short(comp_d, 40)}")
                    attempts.append((cid, False, "dry_run"))
                    continue
                ok, detail = ui_leave(cid)
                attempts.append((cid, ok, detail))
            post = browser(js_threads(ids), timeout=240)
            for cid, ok, detail in attempts:
                info = post.get(cid) or {}
                if ok and info.get("left"):
                    vac, company = chat_title((pre.get(cid) or {}).get("display"), "")
                    msgs = (pre.get(cid) or {}).get("messages") or []
                    state["left"][cid] = {
                        "date": now.date().isoformat(),
                        "reason": why_for.get(cid, "discard"),
                        "vacancy": vac,
                        "company": company,
                        "last_message": (msgs[-1] or {}).get("txt", "")[:1500] if msgs else "",
                    }
                    left_now.append(
                        {"id": cid, "vacancy": vac, "company": company, "reason": why_for.get(cid, "discard")}
                    )
                else:
                    leave_failed.append({"id": cid, "detail": detail, "verified": bool(info.get("left"))})

        if candidates:
            ids_c = [int(i["id"]) for i in candidates]
            threads = {
                str(cid): threads_all[str(cid)]
                for cid in ids_c
                if threads_all.get(str(cid))
            }
            missing = [cid for cid in ids_c if str(cid) not in threads]
            if missing:
                threads.update(browser(js_threads(missing), timeout=300))

        lines = []
        questions = []
        quiet = 0
        for idx, it in enumerate(candidates, 1):
            cid = str(it["id"])
            info = threads.get(cid) or {}
            if info.get("ok") is False:
                continue
            msgs = info.get("messages") or []
            if not msgs:
                continue
            me = info.get("me")
            vac, company = chat_title(info.get("display"), "")
            ts = (it.get("last") or {}).get("t") or ""
            last_txt = msgs[-1].get("txt") or ""
            links = classify_links(employer_links(msgs, me))
            needs_action, kind, reason = triage(last_txt, links)

            handled = state.get("handled", {}).get(cid) or {}
            if needs_action and handled.get("ts") == ts and handled.get("notified_at"):
                # тот же вопрос уже доложен: повторяем не чаще REMIND_HOURS,
                # иначе один и тот же чат приходит 4 раза в сутки
                try:
                    last = datetime.fromisoformat(str(handled["notified_at"]))
                    if last.tzinfo is None:
                        last = last.replace(tzinfo=timezone.utc)
                    if (now - last) < timedelta(hours=REMIND_HOURS):
                        continue
                except ValueError:
                    pass
            if not needs_action:
                # уведомление «резюме на рассмотрении»: помечаем и не грузим
                # контекст модели, иначе каждый прогон перечитывает одно и то же
                state["reported"][cid] = ts
                quiet += 1
                continue

            # Анкета, которую человек уже закрыл (отменил) или которая отправлена,
            # не требует действия: блок «заполнить анкету» иначе приходит заново
            # каждые REMIND_HOURS по одному и тому же сообщению работодателя.
            if kind == "form" and links["forms"]:
                settled_status = (FORMS_QUEUE._state().get(links["forms"][0]) or {}).get("status")
                if settled_status in ("cancelled", "done"):
                    state["reported"][cid] = ts
                    print(f"HH_CHAT_FORM_SETTLED chat={cid} status={settled_status} url={links['forms'][0]}")
                    continue

            state["handled"][cid] = {
                "ts": ts,
                "notified_at": now.isoformat(timespec="seconds"),
                "kind": kind,
            }

            questions.append(
                {
                    "chat_id": cid,
                    "vacancy": vac,
                    "company": company,
                    "state": it.get("st"),
                    "unread": it.get("unread"),
                    "last_time": ts,
                    "kind": kind,
                    "reason": reason,
                    "links": links,
                    "thread": msgs,
                }
            )
            head = f"[{idx}] chat={cid} vacancy={vac or '—'} company={company or '—'} state={it.get('st')} unread={it.get('unread')} last={ts}"
            lines.append(head)
            if kind == "form":
                form_url = links["forms"][0] if links["forms"] else ""
                lines.append(f"    ДЕЙСТВИЕ: заполнить анкету → {form_url or 'ссылка на анкету в тексте выше'}")
                if form_url:
                    try:
                        row = FORMS_QUEUE.add(form_url, vac or company or "анкета", f"chat:{cid}")
                        lines.append(f"    В ОЧЕРЕДИ АНКЕТ: {row.get('status')} (третий раз не добавится)")
                    except Exception as exc:  # noqa: BLE001
                        lines.append(f"    В ОЧЕРЕДЬ АНКЕТ не добавлено: {exc}")
            elif kind == "calendar":
                slot = links["calendars"][0] if links["calendars"] else "ссылка на слот в тексте выше"
                lines.append(f"    ДЕЙСТВИЕ: выбрать слот собеседования → {slot}")
            elif kind == "contact":
                target = links["contacts"][0] if links["contacts"] else ""
                if not target:
                    handle = TELEGRAM_HANDLE.search(last_txt or "")
                    target = handle.group(0) if handle else ""
                lines.append(f"    ДЕЙСТВИЕ: написать работодателю → {target or 'в мессенджер, контакт в тексте выше'}")
            else:
                lines.append(f"    ДЕЙСТВИЕ: ответить на вопрос ({reason})")
                # вопросы в чате идут через тот же банк, что и пункты анкеты
                try:
                    plan = CHAT_PIPELINE.plan_for(cid, last_txt)
                    CHAT_PIPELINE.remember_asks(plan, vac or company)
                    plan_path = CHAT_PIPELINE.PLANS / f"{cid}.json"
                    CHAT_PIPELINE.PLANS.mkdir(parents=True, exist_ok=True)
                    plan_path.write_text(
                        __import__("json").dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
                    st = {k: sum(1 for i in plan["items"] if i["status"] == k)
                          for k in ("ready", "compose", "weak", "ask")}
                    lines.append(
                        f"    ПАКЕТ: вопросов={len(plan['items'])} готовых={st['ready']} "
                        f"собрать={st['compose']} слабых={st['weak']} спросить={st['ask']}")
                    for it in plan["items"][:4]:
                        lines.append(f"      Q{it['n']} {it['status']} тема={it['topic'] or '—'} "
                                     f"score={it['score']}")
                    if st["ask"]:
                        lines.append(f"    СПРОСИТЬ: {st['ask']} вопрос(ов) без фактов в банке "
                                     f"→ python3 scripts/hh_chat_answer.py ask")
                except Exception as exc:  # noqa: BLE001
                    lines.append(f"    ПАКЕТ не построен: {exc}")
            if links["other"]:
                lines.append("    прочие ссылки: " + " ".join(links["other"][:3]))
            for m in msgs:
                who = "РАБОТОДАТЕЛЬ" if m.get("p") and m.get("p") != me else "Я"
                lines.append(f"    {who} ({short(m.get('t') or '', 16)}): {short(m.get('txt'))}")
            lines.append("")

        save_state(state)

        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(
            json.dumps(
                {
                    "generated_at": now.isoformat(timespec="seconds"),
                    "window_days": WINDOW_DAYS,
                    "left_now": left_now,
                    "leave_failed": leave_failed,
                    "leave_pending": max(0, len(leave_queue) - len(leave_batch)),
                    "quiet": quiet,
                    "questions": questions,
                },
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )

        print(f"HH_CHATS_WINDOW days={WINDOW_DAYS} pages={chats.get('pages')} scanned={chats.get('scanned')} total={chats.get('found')}")
        print(f"HH_CHATS_LEFT count={len(left_now)} failed={len(leave_failed)} pending={max(0, len(leave_queue) - len(leave_batch))}")
        if leave_failed:
            for f in leave_failed[:5]:
                print(f"HH_CHATS_LEAVE_FAILED id={f['id']} detail={short(str(f.get('detail')), 120)} verified={f.get('verified')}")

        if not questions:
            print(f"HH_CHATS_QUESTIONS count=0 quiet={quiet}")
            print(json.dumps({"wakeAgent": False}))
            return

        AGENT_CONTEXT.write_text(
            "Переписки hh.ru, где последним писал работодатель (окно %d дней).\n"
            "Ниже только те, где нужно действие. Уведомления «резюме на рассмотрении» "
            "отфильтрованы (%d шт.) — их читать не надо.\n\n" % (WINDOW_DAYS, quiet)
            + "\n".join(lines),
            encoding="utf-8",
        )
        print(f"HH_CHATS_QUESTIONS count={len(questions)} quiet={quiet} context={AGENT_CONTEXT}")
        print("HH_CHATS_KINDS " + " ".join(f"{q['chat_id']}={q['kind']}" for q in questions))
        print(f"HH_CHATS_LEFT_IDS {','.join(x['id'] for x in left_now) if left_now else '-'}")
    except Exception as exc:  # noqa: BLE001 - preflight must never wedge the browser
        # без трейсбека такой сбой недиагностируем: печатаем кадр, где упало,
        # и складываем полный трейсбек рядом с остальными логами
        import traceback

        tb = traceback.format_exc()
        frames = [ln.strip() for ln in tb.splitlines() if ln.strip().startswith("File ")]
        where = frames[-1] if frames else "?"
        try:
            err_log = ROOT / "logs" / "hh_chats_preflight_error.log"
            err_log.parent.mkdir(parents=True, exist_ok=True)
            with err_log.open("a", encoding="utf-8") as fh:
                fh.write(f"=== {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n{tb}\n")
        except Exception:  # noqa: BLE001 - лог сбоя не должен валить сам сбой
            pass
        print(f"HH_CHATS_PREFLIGHT_ERROR {type(exc).__name__}: {short(str(exc), 300)} at {short(where, 200)}")
        print(json.dumps({"wakeAgent": False}))
        sys.exit(1)
    finally:
        release()


if __name__ == "__main__":
    main()
