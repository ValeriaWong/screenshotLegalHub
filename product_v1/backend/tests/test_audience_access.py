from contextlib import ExitStack

from fastapi.testclient import TestClient

from screenshotlegal.api.main import create_app

PASSWORD = 'correct horse battery'
INTERNAL_PATHS = [
    '/v1/evaluation/benchmarks',
    '/v1/review/benchmarks',
    '/v1/studio/sources',
    '/v1/research/operations',
]


def make_client(stack, app, admin, username, **fields):
    payload = dict(username=username, password=PASSWORD, display_name=username, **fields)
    created = admin.post('/v1/users', json=payload)
    assert created.status_code == 201, created.text
    client = stack.enter_context(TestClient(app))
    login = client.post('/v1/auth/login', json=dict(username=username, password=PASSWORD))
    assert login.status_code == 200, login.text
    return created.json(), client


def test_external_account_cannot_see_internal_tools(workspace):
    app = create_app(workspace.settings, workspace.repo)
    with ExitStack() as stack:
        admin = stack.enter_context(TestClient(app))
        setup = admin.post('/v1/auth/setup', json=dict(username='admin', password=PASSWORD, display_name='Admin'))
        assert setup.status_code == 200
        assert setup.json()['audience'] == 'internal'

        external_view, external = make_client(stack, app, admin, 'outsider', audience='external')
        assert external_view['audience'] == 'external'
        assert external.get('/v1/auth/me').json()['audience'] == 'external'
        for path in INTERNAL_PATHS:
            response = external.get(path)
            assert response.status_code == 404, (path, response.text)
            assert response.json() == {'detail': 'Resource not found'}
        # The workbench itself stays available.
        assert external.get('/v1/cases').status_code == 200

        internal_view, internal = make_client(stack, app, admin, 'insider')
        assert internal_view['audience'] == 'internal'
        for path in INTERNAL_PATHS:
            assert internal.get(path).status_code == 200, path
        for path in INTERNAL_PATHS:
            assert admin.get(path).status_code == 200, path


def test_admin_audience_is_forced_internal_and_update_round_trips(workspace):
    app = create_app(workspace.settings, workspace.repo)
    with ExitStack() as stack:
        admin = stack.enter_context(TestClient(app))
        assert admin.post('/v1/auth/setup', json=dict(username='admin', password=PASSWORD, display_name='Admin')).status_code == 200

        promoted_view, _ = make_client(stack, app, admin, 'second', role='admin', audience='external')
        assert promoted_view['role'] == 'admin'
        assert promoted_view['audience'] == 'internal'

        member_view, member = make_client(stack, app, admin, 'member1')
        assert member_view['audience'] == 'internal'
        assert member.get('/v1/evaluation/benchmarks').status_code == 200

        updated = admin.put('/v1/users/member1', json=dict(role='member', audience='external', enabled=True))
        assert updated.status_code == 200, updated.text
        assert updated.json()['audience'] == 'external'
        # Sessions are revoked on update; a fresh login sees the new audience.
        assert member.get('/v1/auth/me').status_code == 401
        assert member.post('/v1/auth/login', json=dict(username='member1', password=PASSWORD)).status_code == 200
        assert member.get('/v1/evaluation/benchmarks').status_code == 404
        assert member.get('/v1/cases').status_code == 200


def test_legacy_user_row_without_audience_defaults_internal(workspace):
    app = create_app(workspace.settings, workspace.repo)
    with ExitStack() as stack:
        admin = stack.enter_context(TestClient(app))
        assert admin.post('/v1/auth/setup', json=dict(username='admin', password=PASSWORD, display_name='Admin')).status_code == 200
        _, member = make_client(stack, app, admin, 'legacy')
        row = workspace.repo.get('auth_users', 'legacy')
        row.pop('audience', None)
        workspace.repo.put('auth_users', 'legacy', row)
        assert member.get('/v1/auth/me').json()['audience'] == 'internal'
        assert member.get('/v1/evaluation/benchmarks').status_code == 200
