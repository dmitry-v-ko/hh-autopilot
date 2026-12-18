#!/usr/bin/env python3
"""Fix: Respond is <a> tag, not <button>. Handle remaining vacancies."""
import json, subprocess, time, sys
sys.stdout.reconfigure(encoding='utf-8')

def ab(cmd, timeout=25):
    r = subprocess.run(f"agent-browser --session hh {cmd}", shell=True, capture_output=True, text=True, timeout=timeout)
    return r.stdout.strip(), r.returncode

def js(code, timeout=15):
    escaped = code.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    r = subprocess.run(f'agent-browser --session hh eval "{escaped}"', shell=True, capture_output=True, text=True, timeout=timeout)
    return r.stdout.strip(), r.returncode

vacancies = [
    (136035183, "Креативный продюсер / AI Growth"),
    (135515154, "AI Engineer"),
    (136010736, "Head of B2B Marketing"),
    (136046765, "AI Marketing Engineer"),
    (135668261, "Head of Influence Strategy"),
    (135990248, "Маркетолог по развитию и росту / Marketing & Growth Lead"),
]

for vid, title in vacancies:
    print(f"\n{'='*50}")
    print(f"[{vid}] {title}")
    
    ab(f'open https://hh.ru/vacancy/{vid}')
    time.sleep(3)
    
    # Find Respond via <a data-qa*=vacancy-response>
    out, _ = js("""(() => {
        let links = [...document.querySelectorAll('a[data-qa*=vacancy-response]')];
        if (links.length > 0) { links[0].click(); return 'clicked Respond'; }
        let contact = [...document.querySelectorAll('a,button')].find(el => el.textContent.trim() === 'Contact');
        if (contact) { contact.click(); return 'clicked Contact'; }
        // Check vacancy state
        let btns = [...document.querySelectorAll('a,button')].map(b => b.textContent.trim()).filter(t => t.length > 2 && t.length < 40);
        return JSON.stringify(btns);
    })()""")
    print(f"  Action: {out[:100]}")
    if 'clicked' not in out:
        print(f"  ⏭️ No Respond/Contact")
        continue
    
    time.sleep(3)
    
    # Check form
    out, _ = js("""(() => {
        let ta = document.querySelector('[data-qa="vacancy-response-popup-form-letter-input"]');
        let send = [...document.querySelectorAll('button')].find(b => /Send/i.test(b.textContent));
        let clMand = document.body.textContent.includes('A cover letter is mandatory');
        return JSON.stringify({textbox: !!ta, send: !!send, sendDisabled: send?send.disabled:null, cl: clMand});
    })()""")
    print(f"  Form: {out}")
    try: f = json.loads(out)
    except: continue
    
    if f.get("send"):
        # Fill CL if needed
        if f.get("cl"):
            cl = "Growth/Marketing professional: $6M+ revenue (+68% YoY), CRM email 10x, WhatsApp funnel 2.6x, AI content 3-5x at $0.05 CAC. Building growth systems with measurable business results."
            out, _ = js(f"""(() => {{
                let ta = document.querySelector('[data-qa="vacancy-response-popup-form-letter-input"]');
                if (!ta) return 'no textbox';
                let setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                setter.call(ta, {json.dumps(cl)});
                ta.dispatchEvent(new Event('input', {{ bubbles: true }}));
                return 'filled: ' + ta.value.length + ' chars';
            }})()""")
            print(f"  CL: {out[:60]}")
            time.sleep(1)
        
        # Click Send
        out, _ = js("""(() => {
            let send = [...document.querySelectorAll('button')].find(b => /Send/i.test(b.textContent));
            if (!send || send.disabled) return 'no Send';
            send.click(); return 'clicked';
        })()""")
        print(f"  Send: {out[:50]}")
        time.sleep(3)
        
        out, _ = ab('snapshot')
        if 'You applied' in out:
            print(f"  ✅ APPLIED!")
        else:
            url_out, _ = js("window.location.href")
            print(f"  URL: {url_out[:80]}")
    else:
        print(f"  No Send button")

print("\n\nDone. Results above.")