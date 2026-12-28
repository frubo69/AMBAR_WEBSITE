"""Сводка только для GET /api/owner/support-threads после @require_owner.

threads содержит уже разрешённые строки списка. До вызова одним пакетом
загрузить состояния очереди по полному key и допустимые для STAR имена по
assignee_id. Передавать обычные словари из одного среза данных, без ленивых
запросов. Не использовать результат в клиентском API или его кеше.
"""

from collections.abc import Mapping
from datetime import datetime, timezone


def _utc(value):
    if isinstance(value, str):
        if value.endswith("Z"):
            value = value[:-1] + "+00:00"
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Expected a timezone-aware timestamp")
    return value.astimezone(timezone.utc)


def _iso(value):
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def attach_star_staff(threads, states_by_key, names_by_id, *, now, owner_authorized):
    """Только сервер задаёт now и owner_authorized. Пропуск поля означает
    отсутствие достоверных данных. Явный null означает отсутствие назначения
    или ожидания. Время передавать как aware datetime или ISO 8601 со смещением.
    """
    if owner_authorized is not True:
        raise PermissionError("Owner access required")
    now = _utc(now)
    rows = []
    for source in threads:
        row = dict(source)
        rows.append(row)
        row.pop("assignee_name", None)
        row.pop("waiting_since", None)
        key = row.get("key")
        state = states_by_key.get(key) if isinstance(key, str) and key else None
        if not isinstance(state, Mapping) or state.get("key", key) != key:
            continue

        if "assignee_id" in state:
            uid = state["assignee_id"]
            if uid is None:
                row["assignee_name"] = None
            elif type(uid) in (str, int) and str(uid).strip():
                name = names_by_id.get(uid)
                if isinstance(name, str) and name.strip():
                    row["assignee_name"] = name.strip()

        status = state.get("status")
        since = state.get("waiting_since")
        seq = state.get("waiting_start_seq")
        if status in ("waiting_customer", "resolved"):
            row["waiting_since"] = None
        elif status in ("new", "in_progress") and "waiting_since" in state:
            if since is None and seq is None:
                row["waiting_since"] = None
            elif "waiting_start_seq" in state and (type(seq) is not int or seq <= 0):
                continue
            else:
                try:
                    start = _utc(since)
                except (ValueError, OverflowError):
                    continue
                if start <= now:
                    row["waiting_since"] = _iso(start)

    return {"threads": rows, "server_now": _iso(now)}
