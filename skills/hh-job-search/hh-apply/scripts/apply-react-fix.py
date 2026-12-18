#!/usr/bin/env python3
"""HH.ru apply via agent-browser with React form handling.

Берёт vacancy_id из аргументов командной строки, открывает страницу,
кликает Respond (через <a data-qa=vacancy-response-link-top>), заполняет CL 
через JS eval (обход кириллицы), отправляет через dispatchEvent(MouseEvent).

Usage:
  python3 apply-react-fix.py 135668261 "Head of Influence Strategy" "CL text here"
  
Если CL не передан — проверяет, обязателен ли он, и пропускает если нет.
"""
import json, subprocess, time, sys
sys.stdout.reconfigure(encoding='utf-8')

def ab(cmd, timeout=25):
    r = subprocess.run(f"agent-browser --session hh {cmd}", shell=True, capture_output=True, text=True, timeout=timeout)
    return r.stdout.strip(), r.returncode

def js(code, timeout=15):
    escaped = code.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    r = subprocess.run(f'agent-browser --session hh eval "{escaped}"', shell=True, capture_output=True, text=True, timeout=timeout)
    return r.stdout.strip(), r.returncode

def fill_cl(cl_text):
    escaped = json.dumps(cl_text)
    out, rc = js(f"""(() => {{
        let ta = document.querySelector('[data-qa="vacancy-response-popup-form-letter-input"]');
        if (!ta) return 'no textbox';
        let setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
        setter.call(ta, {escaped});
        ta.dispatchEvent(new Event('input', {{ bubbles: true }}));
        ta.dispatchEvent(new Event('change', {{ bubbles: true }}));
        return 'filled: ' + ta.value.length + ' chars';
    }})()""", timeout=20)
    return out

def click_send():
    out, rc = js("""(() => {
        let send = [...document.querySelectorAll('button')].find(b => /Send/i.test(b.textContent));
        if (!send) return 'no Send button';
        send.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}));
        return 'clicked';
    })()""")
    return out

if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(1)
    vid = sys.argv[1]
    title = sys.argv[2] if len(sys.argv) > 2 else ""
    cl_text = sys.argv[3] if len(sys.argv) > 3 else ""
    
    ab(f'open https://hh.ru/vacancy/{vid}')
    time.sleep(3)
    
    out, _ = js("document.querySelector('a[data-qa=vacancy-response-link-top]')?.click(); 'clicked'")
    time.sleep(3)
    
    out, _ = js("""(() => {
        let cl = document.body.textContent.includes('A cover letter is mandatory');
        let send = [...document.querySelectorAll('button')].find(b => /Send/i.test(b.textContent));
        return JSON.stringify({clMandatory: cl, hasSend: !!send, sendDisabled: send?.disabled});
    })()""")
    
    form = json.loads(out) if out.startswith('{') else {}
    
    if form.get('clMandatory') and not cl_text:
        cl_text = "Marketing/Growth professional: $6M+ revenue (+68% YoY), CRM email 10x, WhatsApp funnel 2.6x, AI content 3-5x at $0.05 CAC. Data-driven growth systems builder."
    
    if cl_text:
        print(f"Filling CL: {fill_cl(cl_text)[:60]}")
        time.sleep(1)
    
    if form.get('hasSend'):
        print(f"Sending: {click_send()}")
        time.sleep(3)
        out, _ = ab('snapshot')
        if 'You applied' in out:
            print("APPLIED")
        else:
            print("Send clicked, verify manually")
    else:
        print("No Send button")