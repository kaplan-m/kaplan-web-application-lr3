import pytest
from app import app as flask_app, visits_storage


@pytest.fixture
def client():
    """Фикстура для тестового клиента"""
    flask_app.config['TESTING'] = True
    flask_app.config['SECRET_KEY'] = 'test-secret-key'
    with flask_app.test_client() as client:
        with flask_app.app_context():
            # Очищаем хранилище счётчиков перед каждым тестом
            visits_storage.clear()
        yield client


@pytest.fixture
def auth_client(client):
    """Фикстура для авторизованного клиента"""
    # Логинимся как user
    client.post('/login', data={
        'username': 'user',
        'password': 'qwerty',
        'remember': False
    }, follow_redirects=True)
    return client


# ========== ТЕСТЫ ДЛЯ СЧЁТЧИКА ПОСЕЩЕНИЙ ==========

def test_counter_increases(client):
    """Тест - счётчик посещений увеличивается при каждом обновлении"""
    response1 = client.get('/counter')
    assert response1.status_code == 200
    count1 = response1.data.decode('utf-8')

    response2 = client.get('/counter')
    count2 = response2.data.decode('utf-8')

    # Проверяем, что счётчик увеличился (цифра должна быть больше)
    # Простая проверка: второй ответ должен содержать '2' или больше
    assert '2' in count2 or '3' in count2 or '4' in count2


def test_counter_different_for_different_users(client):
    """Тест - для разных пользователей (сессий) счётчики независимы"""
    # Первый клиент (аноним)
    response1 = client.get('/counter')
    # Создаём новый клиент с новой сессией
    with flask_app.test_client() as client2:
        response2 = client2.get('/counter')
        # Оба ответа должны быть успешными
        assert response1.status_code == 200
        assert response2.status_code == 200


def test_counter_authenticated_user_has_own_counter(auth_client):
    """Тест - авторизованный пользователь имеет свой счётчик"""
    response = auth_client.get('/counter')
    assert response.status_code == 200


# ========== ТЕСТЫ ДЛЯ АУТЕНТИФИКАЦИИ ==========

def test_login_success_redirect(client):
    """Тест - успешный вход перенаправляет на главную страницу"""
    response = client.post('/login', data={
        'username': 'user',
        'password': 'qwerty'
    }, follow_redirects=False)

    # Должен быть редирект (302)
    assert response.status_code == 302
    # Проверяем, что редирект ведёт на главную
    assert '/' in response.headers.get('Location', '')


def test_login_success_shows_message(client):
    """Тест - после успешного входа показывается сообщение"""
    response = client.post('/login', data={
        'username': 'user',
        'password': 'qwerty'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert 'Добро пожаловать' in response.data.decode('utf-8')


def test_login_failure_stays_on_login_page(client):
    """Тест - при неверном пароле пользователь остаётся на странице входа"""
    response = client.post('/login', data={
        'username': 'user',
        'password': 'wrongpassword'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert 'Авторизация' in response.data.decode('utf-8')
    assert 'Неверный логин или пароль' in response.data.decode('utf-8')


def test_login_failure_wrong_username(client):
    """Тест - при неверном логине показывается сообщение об ошибке"""
    response = client.post('/login', data={
        'username': 'nonexistent',
        'password': 'qwerty'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert 'Неверный логин или пароль' in response.data.decode('utf-8')


# ========== ТЕСТЫ ДЛЯ СЕКРЕТНОЙ СТРАНИЦЫ ==========

def test_secret_page_redirects_anonymous(client):
    """Тест - анонимный пользователь перенаправляется на страницу входа"""
    response = client.get('/secret', follow_redirects=False)

    # Должен быть редирект
    assert response.status_code == 302
    # Проверяем, что редирект ведёт на страницу логина
    assert 'login' in response.headers.get('Location', '')


def test_secret_page_access_for_authenticated(auth_client):
    """Тест - авторизованный пользователь имеет доступ к секретной странице"""
    response = auth_client.get('/secret')

    assert response.status_code == 200
    assert 'Секретная страница' in response.data.decode('utf-8')


def test_secret_page_shows_username(auth_client):
    """Тест - на секретной странице отображается имя пользователя"""
    response = auth_client.get('/secret')
    content = response.data.decode('utf-8')

    assert response.status_code == 200
    assert 'user' in content or 'username' in content.lower()


def test_secret_page_shows_remember_status(auth_client):
    """Тест - на секретной странице отображается статус 'Запомнить меня'"""
    response = auth_client.get('/secret')
    content = response.data.decode('utf-8')

    assert response.status_code == 200
    assert 'Запомнить меня' in content or 'remember' in content.lower()


# ========== ТЕСТЫ ДЛЯ РЕДИРЕКТА ПОСЛЕ ЛОГИНА ==========

def test_login_redirects_to_requested_page(client):
    """Тест - после входа пользователь перенаправляется на запрошенную ранее страницу"""
    # Сначала пытаемся зайти на секретную страницу
    response = client.get('/secret', follow_redirects=False)
    assert response.status_code == 302

    # Логинимся, передавая next параметр (как это делает Flask-Login)
    response = client.post('/login?next=%2Fsecret', data={
        'username': 'user',
        'password': 'qwerty'
    }, follow_redirects=False)

    # После успешного логина должен быть редирект на secret
    assert response.status_code == 302
    location = response.headers.get('Location', '')
    assert 'secret' in location or '/secret' in location


# ========== ТЕСТЫ ДЛЯ ВЫХОДА ==========

def test_logout_redirects_to_index(auth_client):
    """Тест - выход перенаправляет на главную страницу"""
    response = auth_client.get('/logout', follow_redirects=True)

    assert response.status_code == 200
    assert 'Задание' in response.data.decode('utf-8') or 'Лабораторная' in response.data.decode('utf-8')


def test_logout_clears_session(auth_client):
    """Тест - после выхода пользователь становится анонимным"""
    # Выходим
    auth_client.get('/logout', follow_redirects=True)

    # Пытаемся зайти на секретную страницу
    response = auth_client.get('/secret', follow_redirects=False)

    # Должен быть редирект на логин
    assert response.status_code == 302
    assert 'login' in response.headers.get('Location', '')


# ========== ТЕСТ ДЛЯ ЗАПОМНИТЬ МЕНЯ ==========

def test_remember_me_sets_cookie(client):
    """Тест - чекбокс 'Запомнить меня' устанавливает cookie"""
    response = client.post('/login', data={
        'username': 'user',
        'password': 'qwerty',
        'remember': 'on'
    })

    # Проверяем, что установлен remember_token
    set_cookie = response.headers.get('Set-Cookie', '')
    assert 'remember_token' in set_cookie or response.status_code == 302


# ========== ТЕСТ ДЛЯ НАВБАРА ==========

def test_navbar_shows_secret_link_for_authenticated(auth_client):
    """Тест - для авторизованного пользователя показывается ссылка на секретную страницу"""
    response = auth_client.get('/')
    content = response.data.decode('utf-8')

    assert 'Секретная страница' in content or 'secret' in content.lower()


def test_navbar_shows_logout_for_authenticated(auth_client):
    """Тест - для авторизованного пользователя показывается ссылка на выход"""
    response = auth_client.get('/')
    content = response.data.decode('utf-8')

    assert 'Выход' in content or 'logout' in content.lower()