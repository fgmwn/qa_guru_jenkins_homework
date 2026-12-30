import time

import pytest
from tests.lesson1.models import Account
from tests.lesson1.pages.login_page import LoginPage


@pytest.fixture(scope='package')
def application_url(browser_settings):
    # Scope package показан намеренно для задания: для константы он не обязателен.
    print('\n[package] Адрес приложения доступен пакету tests', flush=True)
    yield LoginPage.URL
    print('\n[package] Тесты пакета tests завершены', flush=True)


@pytest.fixture(scope='module')
def wrong_credentials_message():
    # Общее ожидаемое сообщение для тестов одного файла.
    return 'Wrong login or password'


@pytest.fixture(scope='class')
def account():
    """Неизменяемые данные разделяют тесты класса; браузер остаётся отдельным."""
    print('\n[class] Подготовлен учебный пользователь', flush=True)
    return Account(login='user1', password='password1')


@pytest.fixture(params=[(1400, 1000), (1920, 1080)], ids=['desktop', 'wide'])
def viewport(request):
    """Параметризация фикстуры: каждый запрос теста разворачивается в два случая."""
    return request.param


@pytest.fixture
def login_page(driver, application_url, browser_settings):
    page = LoginPage(driver, pause=browser_settings['pause'])
    page.URL = application_url
    page.open()
    return page


@pytest.fixture(autouse=True)
def test_journal(request, tmp_path):
    """Без явного запроса каждым тестом: лог и измерение полного жизненного цикла."""
    started = time.perf_counter()
    journal = tmp_path / 'lifecycle.txt'
    journal.write_text(f'START {request.node.nodeid}\n', encoding='utf-8')
    print(f'\n[autouse] СТАРТ {request.node.name}', flush=True)
    try:
        yield journal
    finally:
        duration = time.perf_counter() - started
        with journal.open('a', encoding='utf-8') as stream:
            stream.write(f'FINISH {duration:.3f}s\n')
        print(f'[autouse] ЗАВЕРШЁН {request.node.name}: {duration:.3f} с; журнал {journal}', flush=True)
        # tmp_path управляется pytest; файл полезен для просмотра после запуска.
