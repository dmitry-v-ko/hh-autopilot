import importlib.util, sys, pathlib

path = pathlib.Path('/data/.hermes/profiles/orchestrator/scripts/hh_reconcile_favorites.py')
spec = importlib.util.spec_from_file_location('rec', path)
mod = importlib.util.module_from_spec(spec)
sys.modules['rec'] = mod
spec.loader.exec_module(mod)

ledger = {'111': {'status': 'applied'}, '222': {'status': 'retry'}}
cases = [
    ({'id': '111', 'title': 'x', 'live_applied': True, 'live_apply': False, 'archived': True}, 'terminal_archived'),
    ({'id': '222', 'title': 'y', 'live_applied': False, 'live_apply': True, 'archived': True}, 'terminal_archived'),
    ({'id': '333', 'title': 'z', 'live_applied': True, 'live_apply': False, 'archived': False}, 'terminal_applied'),
    ({'id': '444', 'title': 'w', 'live_applied': False, 'live_apply': True, 'archived': False}, 'actionable'),
]
ok = True
for record, expected in cases:
    got, _row = mod.classify(record, ledger)
    print(f"{record['id']} archived={record['archived']} -> {got} (expected {expected})")
    ok = ok and got == expected
print('CLASSIFY_OK' if ok else 'CLASSIFY_FAIL')
