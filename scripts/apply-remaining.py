#!/usr/bin/env python3
"""HH.ru favorites - apply to remaining vacancies with ALL edge cases handled"""
import json, subprocess, time, re, sys, os

sys.stdout.reconfigure(encoding='utf-8')

def ab(cmd, timeout=30):
    full_cmd = f"agent-browser --session hh {cmd}"
    try:
        r = subprocess.run(full_cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        out = r.stdout.strip()
        return out, r.returncode
    except subprocess.TimeoutExpired:
        return "TIMEOUT", 124

def js(code, timeout=15):
    """Run JS eval with better error handling"""
    escaped = code.replace('"', '\\"')
    out, rc = ab(f'eval "{escaped}"', timeout=timeout)
    return out, rc

def click_button_by_text(text, timeout=10):
    """Click button matching text via JS"""
    out, _ = js(f"""(() => {{
        let btns = [...document.querySelectorAll('button')];
        let target = btns.find(b => b.textContent.trim().toLowerCase().includes('{text.lower()}'));
        if (target) {{ target.click(); return 'clicked'; }}
        // Try accessibility tree ref
        let all = btns.map((b,i) => b.textContent.trim().substring(0,30));
        return JSON.stringify(all);
    }})()""", timeout=timeout)
    return out

def get_send_button():
    """Check if Send button exists and its state"""
    out, _ = js("""(() => {
        let btns = [...document.querySelectorAll('button')];
        let send = btns.find(b => /Send|Отправить/i.test(b.textContent));
        if (!send) return JSON.stringify({exists: false});
        let rect = send.getBoundingClientRect();
        return JSON.stringify({
            exists: true,
            disabled: send.disabled || send.classList.contains('disabled'),
            text: send.textContent.trim().substring(0,30),
            visible: rect.width > 0 && rect.height > 0,
            y: Math.round(rect.top)
        });
    })()""")
    return out

def fill_cl_textbox(text, timeout=20):
    """Fill CL textbox via JS - handles Russian text"""
    escaped = json.dumps(text)  # proper JSON escaping
    out, rc = js(f"""(() => {{
        let ta = document.querySelector('[data-qa="vacancy-response-popup-form-letter-input"]');
        if (!ta) return 'no textbox found';
        // React-friendly value setting
        let nativeInputValueSetter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
        nativeInputValueSetter.call(ta, {escaped});
        ta.dispatchEvent(new Event('input', {{ bubbles: true }}));
        ta.dispatchEvent(new Event('change', {{ bubbles: true }}));
        return 'filled: ' + ta.value.length + ' chars';
    }})()""", timeout=timeout)
    return out

def scroll_to_bottom():
    ab("eval 'window.scrollTo(0, document.body.scrollHeight)'")

def has_cl_mandatory():
    out, _ = ab('snapshot')
    return 'mandatory' in out.lower() and 'cover' in out.lower()

def click_respond_js():
    """Click Respond button via JS (more reliable than snapshot refs)"""
    out, _ = js("""(() => {
        let btns = [...document.querySelectorAll('button')];
        // Try exact match first
        let r = btns.find(b => b.textContent.trim() === 'Respond');
        if (!r) r = btns.find(b => /^(Respond|Откликнуться)$/i.test(b.textContent.trim()));
        if (!r) r = btns.find(b => /^\\s*(Respond|Откликнуться)\\s*$/i.test(b.textContent));
        if (r) { r.click(); return 'clicked: ' + r.textContent.trim(); }
        return 'not found. buttons: ' + btns.map(b => b.textContent.trim().substring(0,25)).join(' | ');
    })()""")
    return out

# ===== VACANCIES TO HANDLE =====
vacancies = [
    # (id, title, cl_text or None if no CL needed)
    (136035183, "Креативный продюсер / AI Growth", None),
    (135515154, "AI Engineer", None),
    (136010736, "Head of B2B Marketing", None),
    (135467441, "CPO / Head of Growth (владелец системы роста)", "AI-first Growth Lead. Built growth system to $6M+ (+68% YoY). {{CLIENT_BRAND}} WhatsApp funnel 2.6x conversion, CRM email 10x. AI Decision Framework for 15+ PMs. Applying growth systems thinking from AI funnels to product analytics."),
    (136046765, "AI Marketing Engineer / инженер AI-маркетинга: лидогенерация, email-outbound, CRM (B2B)", "AI Marketing Engineer with hands-on growth results: $6M+ revenue (+68% YoY), CRM email 10x conversion, {{CLIENT_BRAND}} WhatsApp funnel 2.6x, AI content 3-5x at $0.05 CAC. Built lead gen systems with measurable ROI across B2B and B2C."),
    (135668261, "Head of Influence Strategy", "AI-first CMO: grew business to $6M+ (+68% YoY), ROAS +97% for beer brand, WhatsApp funnel 2.6x for beauty retail. Built influencer/community marketing as part of integrated growth system. Strategy backed by data and measurable business result."),
    (135990248, "Маркетолог по развитию и росту / Marketing & Growth Lead", "Growth Marketing Lead: built system to $6M+ revenue (+68% YoY). {{CLIENT_BRAND}} WhatsApp funnel 2.6x, CRM email 10x, AI content 3-5x at $0.05 CAC. Data-driven growth with AI automation across all funnel stages."),
    (135762921, "Владелец продукта, маркетолог (Product owner, CMO)", "Product-minded CMO: grew business to $6M+ (+68% YoY). Built AI Decision Framework for 15+ PMs, CRM email 10x, WhatsApp funnel 2.6x. Combining product thinking with growth execution for measurable outcomes."),
]

results = []

for vid, title, cl_text in vacancies:
    print(f"\n{'='*60}")
    print(f"[{vid}] {title}")
    print(f"{'='*60}")
    
    # Open vacancy
    out, rc = ab(f'open https://hh.ru/vacancy/{vid}')
    if rc != 0 or 'Vacancy' not in out:
        print(f"  ❌ Open failed: {out[:80]}")
        results.append({"id": vid, "title": title, "status": "error", "reason": "open failed"})
        continue
    time.sleep(3)
    
    # Check page state
    url_out, _ = js("window.location.href")
    print(f"  URL: {url_out}")
    
    # Try clicking Respond via JS
    respond_result = click_respond_js()
    print(f"  Respond click: {respond_result[:100]}")
    
    if 'not found' in respond_result.lower():
        results.append({"id": vid, "title": title, "status": "skipped", "reason": f"no Respond button: {respond_result[:80]}"})
        continue
    
    time.sleep(3)
    
    # Check if CL is mandatory
    if cl_text:
        # Fill CL
        print(f"  CL mandatory. Filling...")
        fill_result = fill_cl_textbox(cl_text)
        print(f"  CL fill: {fill_result[:100]}")
        time.sleep(1)
    else:
        # Check if CL is mandatory anyway
        cl_mandatory = has_cl_mandatory()
        if cl_mandatory:
            print(f"  ⚠️ CL is mandatory but none provided! Using generic...")
            generic_cl = f"Marketing/Growth professional with $6M+ revenue impact (+68% YoY). AI-automated funnels, CRM 10x, WhatsApp 2.6x conversion. Data-driven results."
            fill_result = fill_cl_textbox(generic_cl)
            print(f"  CL fill: {fill_result[:80]}")
            time.sleep(1)
    
    # Scroll to find Send
    scroll_to_bottom()
    time.sleep(1)
    
    # Find Send button
    send_info = get_send_button()
    print(f"  Send button: {send_info[:100]}")
    
    if '"exists": true' not in send_info:
        results.append({"id": vid, "title": title, "status": "error", "reason": f"no Send btn after respond: {send_info[:60]}"})
        continue
    
    # Parse send info
    try:
        si = json.loads(send_info)
    except:
        si = {"exists": False}
    
    if si.get("disabled"):
        print(f"  Send disabled. Checking why...")
        results.append({"id": vid, "title": title, "status": "error", "reason": "Send disabled after CL fill"})
        continue
    
    if si.get("y", 0) > 100:
        # Need to scroll to button
        out, _ = js(f"window.scrollTo(0, {si['y'] - 50})")
        time.sleep(1)
    
    # Click Send via JS
    click_result, _ = js("""(() => {
        let btns = [...document.querySelectorAll('button')];
        let send = btns.find(b => /Send|Отправить/i.test(b.textContent));
        if (!send) return 'not found';
        send.click();
        return 'clicked';
    })()""")
    print(f"  Send click: {click_result}")
    time.sleep(3)
    
    # Verify
    out, _ = ab('snapshot')
    if 'You applied' in out:
        print(f"  ✅ APPLIED!")
        results.append({"id": vid, "title": title, "status": "applied", "reason": ""})
    else:
        # Check URL
        url_out, _ = js("window.location.href")
        if f'/vacancy/{vid}' in url_out:
            # Back on vacancy page - might have applied
            if 'You applied' in out:
                results.append({"id": vid, "title": title, "status": "applied", "reason": ""})
            else:
                results.append({"id": vid, "title": title, "status": "error", "reason": f"back on vacancy, no confirmation. URL: {url_out[:60]}"})
        else:
            results.append({"id": vid, "title": title, "status": "error", "reason": f"unexpected URL: {url_out[:60]}"})

print(f"\n\n{'='*60}")
print(f"FINAL RESULTS")
print(f"{'='*60}")
for r in results:
    icon = "✅" if r['status']=='applied' else ("⏭️" if r['status']=='skipped' else "❌")
    reason = f" — {r['reason'][:80]}" if r.get('reason') else ""
    print(f"{icon} [{r['id']}] {r['title'][:50]}: {r['status']}{reason}")

applied = sum(1 for r in results if r['status'] == 'applied')
skipped = sum(1 for r in results if r['status'] == 'skipped')  
errors = sum(1 for r in results if r['status'] == 'error')
print(f"\nTotal: {len(results)} | Applied: {applied} | Skipped: {skipped} | Errors: {errors}")
print(json.dumps(results, ensure_ascii=False, indent=2))