# agent-browser React HH отклик: Send button, CL fill, Resume selection

## Проблема: HH использует React-формы

Стандартный `agent-browser click @e4` или `element.click()` из JS не срабатывают на кнопках в React-поп-апе отклика. HH использует React SyntheticEvent, который требует dispatch MouseEvent.

## React Send button

### Способ 1: dispatchEvent MouseEvent (классический)
```js
let sendBtn = [...document.querySelectorAll('button')].find(b => /Send/i.test(b.textContent));
sendBtn.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}));
```
**Когда не работает:** React иногда игнорирует click, если форма ждёт валидации или кнопка не в фокусе. Если этот подход не сработал — переходи к способу 2.

### Способ 2: React onSubmit handler (direct call) — preferred (discovered 2026-08-13)
```js
var f = document.getElementById('RESPONSE_MODAL_FORM_ID');
var propsKey = Object.keys(f).find(k => k.startsWith('__reactProps'));
var props = f[propsKey];
if (props && props.onSubmit) {
    props.onSubmit({
        preventDefault: function(){},
        stopPropagation: function(){},
        target: f,
        type: 'submit',
        bubbles: true
    });
}
```
**Почему работает даже когда MouseEvent не срабатывает:** Этот подход вызывает React-обработчик onSubmit напрямую, минуя цепочку делегирования событий. React получает синтетический объект события напрямую.

**Когда использовать:** после того, как CL заполнен (через nativeInputValueSetter) и resume выбран, но MouseEvent click на кнопку не вызывает отправку.

### Способ 3: scrollIntoView + pointerdown + pointerup + mouseclick with coordinates
```js
var btn = [...document.querySelectorAll('button')].find(b => b.textContent.includes('Send application'));
if (btn) {
    btn.scrollIntoView({block:'center'});
    var r = btn.getBoundingClientRect();
    btn.dispatchEvent(new PointerEvent('pointerdown', {bubbles:true, clientX:r.x+50, clientY:r.y+10}));
    btn.dispatchEvent(new PointerEvent('pointerup', {bubbles:true, clientX:r.x+50, clientY:r.y+10}));
    btn.dispatchEvent(new MouseEvent('click', {bubbles:true, view:window, clientX:r.x+50, clientY:r.y+10}));
}
```
**Когда использовать:** когда способ 2 тоже не сработал (редкий кейс).

### data-qa атрибуты Send button
- Основной: `data-qa="vacancy-response-submit"`
- Альтернатива: `data-qa="vacancy-response-submit-popup"` (observed 2026-08-13)
- Поиск: `document.querySelector('[data-qa*="vacancy-response-submit"]')`

### Snapshot не показывает Send button, но button в DOM есть (observed 2026-08-13)
`agent-browser snapshot` может не показывать кнопку Send application, хотя она есть в DOM. Причины:
- Кнопка ниже viewport (scrollIntoView решает)
- Accessibility tree не индексирует элемент (но JS `querySelectorAll('button')` его находит)
- **Не полагайся на snapshot для поиска Send button** — всегда проверяй через JS:
  ```js
  [...document.querySelectorAll('button')].find(b => b.textContent.includes('Send'))
  ```

### Send button disabled?
1. **CL mandatory** — HH показывает "A cover letter is mandatory". После заполнения CL Send разблокируется
2. **React перерендер сбросил CL** — если кликал по resume dropdown, React мог сбросить CL. Перезаполни
3. **Не удалять disabled атрибут** — если Send disabled, React проигнорирует removeAttribute. Значит форма ждёт другого действия
4. **Snapshot показывает `[disabled]`** — можно проигнорировать и проверить через `sendBtn.disabled` в JS (иногда атрибут stale)

## Cover letter fill (кириллица)

### Проблема: `agent-browser fill` с кириллицей
Команда `agent-browser fill @e87 "текст на русском"` таймаутится (субпроцесс зависает). Кириллические символы не проходят через shell.

### Решение: JS eval с json.dumps() + nativeInputValueSetter + input + change
```python
import json
cl_text = "AI-first CMO: grew business to 6M+ (+68% YoY), ROAS +97%..."
eval_code = f'''
let ta = document.querySelector('[data-qa="vacancy-response-popup-form-letter-input"]');
let setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
setter.call(ta, {json.dumps(cl_text)});
ta.dispatchEvent(new Event('input', {{ bubbles: true }}));
ta.dispatchEvent(new Event('change', {{ bubbles: true }}));
'''
```

### Почему setter, а не прямая запись
- HH textarea контролируется React — `element.value = 'x'` React не видит
- React отслеживает через setter-ловушку на prototype
- Обход через `Object.getOwnPropertyDescriptor(...)` вызывает React-сеттер напрямую
- dispatchEvent('input') синхронизирует состояние формы
- **dispatchEvent('change') критически важен** — без него React показывает "Please enter cover letter" даже при заполненном поле (observed 2026-08-13)

### Employer questions fill (multiple textareas)
Когда на странице есть вопросы работодателя (несколько textareas), порядок в DOM:
1. Вопросы работодателя (0, 1, 2... в DOM-порядке следования вопросов)
2. Cover letter (обычно последняя textarea)

Заполнять ВСЕ textareas через nativeInputValueSetter:
```js
var tas = document.querySelectorAll('textarea');
tas.forEach(function(t, i) {
    var setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
    var answers = ['US, EU, CIS', 'Да, опыт есть...', '300-500K', '2-4 недели'];
    if (answers[i]) {
        setter.call(t, answers[i]);
        t.dispatchEvent(new Event('input', {bubbles:true}));
        t.dispatchEvent(new Event('change', {bubbles:true}));
    }
});
```

**Определить какой question к какому textarea относится:** используй `t.closest('[class*="question"]')` или пройди up по parentElement, ища текст вопроса. См. `references/employer-questions-form-schema.md`.

### "Please enter cover letter" validation error (observed 2026-08-13)
Если React показывает ошибку "Please enter cover letter" после заполнения CL:
- **Причина:** обычное `ta.value = 'text'` React не видит — используй nativeInputValueSetter
- **Вторая причина:** dispatchEvent('input') без 'change' — React может не обновить internal state
- **Третья причина:** после смены resume React сбросил CL — перезаполни заново

**Самый надёжный способ (доказано 2026-08-13):**
```python
import json
cl = "текст CL"
eval_code = f'''
var ta = document.querySelector('textarea');
var setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
setter.call(ta, {json.dumps(cl)});
ta.dispatchEvent(new Event('input', {{bubbles:true}}));
ta.dispatchEvent(new Event('change', {{bubbles:true}}));
'''
```
После этого вызови React onSubmit (способ 2 выше).

## Respond button — это `<a>`, не `<button>`

HH рендерит кнопку "Respond" как `<a data-qa="vacancy-response-link-top" class="magritte-button...">Respond</a>`, не как `<button>`. Поэтому:
- `document.querySelectorAll('button')` НЕ находит Respond
- Находить через `document.querySelector('a[data-qa=vacancy-response-link-top]')`
- Проверка: `document.querySelector('a[data-qa*=vacancy-response]')?.click()`

## Международные вакансии — Respond есть, с модалкой «Still apply»

| Признак | Respond? | Действие |
|---|---|---|
| "в Другой стране" | Есть | Кликнуть Respond → модалка «Still apply» → нажать «Still apply» |
| "in Cyprus" | Есть | То же самое |
| "in [страна не РФ]" | Есть | То же самое |
| "in Moscow" | Есть | Без модалки |
| "in Yekaterinburg" | Есть | Без модалки |

**Алгоритм:**
1. Найти Respond: `document.querySelector('a[data-qa*=vacancy-response]')?.click()`
2. Если появилась модалка «You are applying from another country»: найти и кликнуть «Still apply»
3. После модалки открывается стандартная форма отклика (без CL для международных)
4. Кликнуть Send через dispatchEvent

**Для международных CL-текстбокс обычно отсутствует** — только кнопка Send.

## Resume selection в React-попапе

Если HH показывает не то резюме:
1. Найди селектор: `[data-qa="vacancy-response-popup-form-resume-select"]`
2. Кликни — откроется dropdown
3. Найди опцию с CMO/Директор по маркетингу
4. Кликни на опцию

**Важно:** после смены резюме React может сбросить CL. Перезаполни заново.

## Полный рабочий скрипт

См. `/data/.hermes/profiles/orchestrator/scripts/apply-fix.py` — Python-обёртка для agent-browser eval. Объединяет все техники выше.

## История сессий

### 2026-08-11
- Первый batch (subagent via delegate_task): 10 из 17 отправлено
- Второй batch (ручной, через agent-browser + eval): ещё 4 отправлены с CL
- 3 международные — НЕ пропущены: Respond работает через модалку «Still apply». Все три отправлены.
- Скрипт `apply-favorites-batch.py` использовал snapshot ref click — не сработало на React-формах
- После перехода на `dispatchEvent(new MouseEvent('click'))` — заработало
- **Ключевое открытие:** employer questions (React textarea) — нужно использовать `nativeValueSetter` + `input` + `change` события, иначе React не видит значение, форма не отправляется

### 2026-08-13 — batch 23 вакансий
- 19 из 23 отправлено первым проходом (через JS eval + pointerdown/up + mouseclick)
- 4 не отправились из-за React валидации CL ("Please enter cover letter")
- **Решение:** nativeInputValueSetter + input + change + прямой вызов React onSubmit handler
- Все 4 добиты вторым проходом
- **Ключевое открытие:** `__reactProps.onSubmit()` direct call — надёжнее MouseEvent на кнопку
- **Ключевое открытие:** Send button может быть в DOM, но не показываться в snapshot