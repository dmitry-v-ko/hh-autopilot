# Плейсхолдеры

Репозиторий обезличен: личные данные заменены токенами вида `{{ИМЯ}}`. Файлы, структура и логика на месте — заполнить нужно только значения.

## Заполнить перед запуском

| Токен | Что это | Где встречается |
|---|---|---|
| `{{CANDIDATE_FULL_NAME}}` | ФИО кандидата | `config.yaml` → `candidate.name` |
| `{{CANDIDATE_NAME}}` | имя + фамилия | тексты писем, доки |
| `{{PHONE}}` | телефон для отклика | `config.yaml` |
| `{{HH_EMAIL}}` | почта аккаунта hh.ru (логин) | `config.yaml`, `.env` → `HH_EMAIL` |
| `{{PERSONAL_EMAIL}}` | личная почта | доки |
| `{{GOOGLE_EMAIL}}` | Google-аккаунт для анкет | `scripts/log_form_cmo_growth.py` |
| `{{TELEGRAM}}` | Telegram-хэндл | `config.yaml` |
| `{{LINKEDIN_URL}}`, `{{LINKEDIN_SLUG}}` | профиль LinkedIn | `config.yaml`, ответы на анкеты |
| `{{POSITIONING_PRIMARY}}`, `{{POSITIONING_ALIAS_*}}` | позиционирование и его синонимы | `config.yaml` |
| `{{SALARY_FLOOR_RUB}}`, `{{SALARY_FLOOR_USD}}` | нижняя граница зарплаты | `config.yaml` → `candidate.salary_floor`, `hh-runtime`, `hh-forms` |
| `{{EXPERIENCE_YEARS}}`, `{{LEVEL_RU}}`, `{{LEVEL_EN}}` | опыт и языки | `config.yaml` |
| `{{KEY_FACT_1..6}}` | факты для писем (цифры, проекты) | `config.yaml` → `candidate.key_facts` |
| `{{RESUME_ID}}` | id резюме в hh | `config.yaml` → `resumes`, `hh_resumes`, URL поиска |
| `{{DRIVE_URL}}`, `{{GOOGLE_DOC_URL}}` | папка с CV и файлы вариантов | `config.yaml` → `data.drive`, `portfolio` |
| `{{FORM_URL}}` | ссылка на Google-анкету | `scripts/*`, доки |
| `{{ANSWER_TEXT}}` | текст ответа на вопрос работодателя | `hh-apply/references/textarea-user-answers-pattern.md` |
| `{{EMPLOYER_1}}`, `{{CLIENT_BRAND}}`, `{{COMMUNITY_SIZE}}` | прошлый работодатель, клиенты, размер комьюнити | примеры писем в `references/` |

## Правила

- `.env` заполняется по `.env.example`; в git он не попадает (`gitignore`).
- Значения плейсхолдеров в доки не возвращать — только свои.
- Перед публикацией: `grep -rn "{{" --include="*.yaml" .` покажет, что ещё не заполнено.
