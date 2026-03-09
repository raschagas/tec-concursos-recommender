"""
Centralised CSS selectors for TEC Concursos.

IMPORTANT: These selectors are heuristic starting points. They MUST be verified
against the live site using Playwright codegen before first use:

    playwright codegen https://www.tecconcursos.com.br

Then update the constants below with the actual selectors found.
"""

# --- Login page ---
LOGIN_URL = "https://www.tecconcursos.com.br/entrar"
DASHBOARD_URL = "https://www.tecconcursos.com.br/meu/painel"

SEL_EMAIL_INPUT = "input[name='email'], input[type='email'], #email"
SEL_PASSWORD_INPUT = "input[name='password'], input[type='password'], #password"
SEL_LOGIN_SUBMIT = (
    "button[type='submit']:has-text('Entrar'), "
    "button[type='submit']:has-text('Login'), "
    "input[type='submit']"
)

# --- Dashboard / Statistics ---
STATS_URL = "https://www.tecconcursos.com.br/meu/estatisticas"

SEL_STATS_TABLE = "table.estatisticas, table.desempenho, .stats-table"
SEL_STATS_ROW = "tr[data-subject], .subject-row, tbody tr"
SEL_SUBJECT_NAME = "td:first-child, .subject-name"
SEL_SUBJECT_TOTAL = "td.total, .total-questions"
SEL_SUBJECT_CORRECT = "td.correct, .correct-count"
SEL_SUBJECT_INCORRECT = "td.incorrect, .incorrect-count"
SEL_SUBJECT_PCT = "td.percentage, .pct-correct"

# --- Caderno creation ---
CADERNO_CREATE_URL = "https://www.tecconcursos.com.br/cadernos/novo"

SEL_CONCURSO_FILTER = "select.concurso, #concurso-filter, [name='concurso']"
SEL_SUBJECT_CHECKBOX = "input[type='checkbox'][name*='materia'], .subject-checkbox"
SEL_TOPIC_CHECKBOX = "input[type='checkbox'][name*='assunto'], .topic-checkbox"
SEL_DIFFICULTY_CHECKBOX = "input[type='checkbox'][name*='dificuldade'], .difficulty-checkbox"
SEL_QTY_INPUT = "input[name*='quantidade'], .qty-input"
SEL_ORGANIZATION_SELECT = "select[name*='organizacao'], #organization-method"
SEL_EXCLUDE_ANSWERED = "input[name*='excluir_respondidas'], #exclude-answered"
SEL_GENERATE_BTN = (
    "button:has-text('Gerar Caderno'), "
    "button:has-text('Gerar'), "
    "input[type='submit']:has-text('Gerar')"
)

# --- Post-login indicators ---
SEL_LOGGED_IN_INDICATOR = ".user-menu, .meu-painel, [href*='logout'], [href*='sair']"

# --- Caderno list ---
CADERNO_LIST_URL = "https://www.tecconcursos.com.br/meu/cadernos"
SEL_CADERNO_LINK = "a[href*='/cadernos/'], .caderno-link"
