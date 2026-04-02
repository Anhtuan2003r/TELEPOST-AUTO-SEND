import importlib.util
from pathlib import Path

from teleflow.app.db.models.plan import Plan
from teleflow.app.db.models.user import User


def _load_module():
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "import_sessions.py"
    spec = importlib.util.spec_from_file_location("import_sessions_module", script_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_resolve_max_accounts_prefers_active_plan():
    module = _load_module()
    free_plan = Plan(code="free", name="Free", max_accounts=1)
    pro_plan = Plan(code="pro", name="Pro", max_accounts=10)
    user = User(telegram_bot_user_id=1, full_name="Admin", active_plan=pro_plan)

    assert module._resolve_max_accounts(user, free_plan) == 10


def test_resolve_max_accounts_falls_back_to_default_plan():
    module = _load_module()
    free_plan = Plan(code="free", name="Free", max_accounts=1)
    user = User(telegram_bot_user_id=1, full_name="Admin")

    assert module._resolve_max_accounts(user, free_plan) == 1
