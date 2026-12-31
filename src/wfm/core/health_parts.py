"""How health check lines look on a page: as rows of a setting list, and as the health box on Home."""

from __future__ import annotations

from wfm.core import parts
from wfm.core.health import ERROR, OK, Check
from wfm.core.projects import Project
from wfm.core.texts import text

CHECK_AGAIN_ACTION = "wfm.health.check"
STATUS_OF_STATE = {ERROR: "failed", OK: "done"}


def check_sentence(check: Check) -> str:
    return text(check.text_key, **check.values)


def check_again_data(project: Project | None = None) -> dict:
    """What Check again sends: with a project, only that project's checks run again."""
    return {"project": project.id} if project else {}


def check_again_button(project: Project | None = None) -> dict:
    return parts.button(text("health.checkAgain"), icon="arrows-rotate", small=True, action=CHECK_AGAIN_ACTION,
                        send=check_again_data(project))


def check_row(check: Check) -> dict:
    """A line of a health check in a setting list: fine as a muted line, a problem in amber with its fix under it."""
    sentence = check_sentence(check)
    fix = parts.command(check.command) if check.command else None
    if check.state == ERROR:
        return parts.setting_item(check.subject, warning=sentence, body=fix)

    return parts.setting_item(check.subject, text=sentence, body=fix)


def _settings_link(check: Check) -> dict | None:
    if not check.settings_url:
        return None

    return parts.button(text("health.openSettings"), small=True, href=check.settings_url)


def health_box(checks: list[Check]) -> dict | None:
    """Home's health box: one line per problem with its fix; None when everything works."""
    problems = [check for check in checks if not check.ok]
    if not problems:
        return None

    error_count = sum(1 for check in problems if check.state == ERROR)
    note_count = len(problems) - error_count
    summary = [text("health.summary.errors", count=error_count)] if error_count else []
    summary += [text("health.summary.notes", count=note_count)] if note_count else []
    items = [
        {
            "status": parts.status(STATUS_OF_STATE.get(check.state, "info"), text(f"health.state.{check.state}")),
            "subject": check.subject,
            "text": check_sentence(check),
            "command": parts.command(check.command) if check.command else None,
            "action": _settings_link(check),
        }
        for check in problems
    ]
    check_again = parts.button(text("health.checkAgain"), icon="arrows-rotate", icon_only=True, small=True,
                               action=CHECK_AGAIN_ACTION)

    return parts.problems(text("health.title"), " · ".join(summary), items, check_again, text("health.fold"))
