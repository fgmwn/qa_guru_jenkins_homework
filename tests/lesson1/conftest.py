"""Фикстуры pytest: подготовка ресурсов и внедрение зависимостей в тесты."""
import json
import logging
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import allure
import pytest
from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.remote.client_config import ClientConfig
from tests.lesson1.models import Account
from tests.lesson1.pages.login_page import LoginPage


@pytest.fixture(scope='session')
def browser_settings(pytestconfig):
    """Один раз на запуск. return подходит для данных без очистки."""
    pause = pytestconfig.getoption('--pause')
    if pause < 0:
        raise pytest.UsageError('--pause должен быть неотрицательным')
    print('\n[session] Подготовлены настройки Chrome', flush=True)
    return {'headless': pytestconfig.getoption('--headless'), 'pause': pause}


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


def attach_browser_state(browser):
    artifacts = (
        ("Скриншот", allure.attachment_type.PNG, browser.get_screenshot_as_png),
        ("HTML-код страницы", allure.attachment_type.HTML, lambda: browser.page_source),
        ("Логи браузера", allure.attachment_type.TEXT,
         lambda: json.dumps(browser.execute("getLog", {"type": "browser"})["value"], ensure_ascii=False, indent=2)),
    )
    for name, attachment_type, collect in artifacts:
        try:
            allure.attach(collect(), name=name, attachment_type=attachment_type)
        except WebDriverException:
            logging.getLogger(__name__).warning("Не удалось собрать вложение %s", name)


def attach_video(session_id, config):
    # Selenoid публикует готовую запись после закрытия сессии.
    url = f"https://selenoid.qa.guru/video/{session_id}.mp4"
    request = Request(url, headers=config.get_auth_header())
    for attempt in range(10):
        try:
            with urlopen(request, timeout=10) as response:
                video = response.read()
            if video:
                allure.attach(video, name="Видео", attachment_type=allure.attachment_type.MP4)
                return
        except HTTPError as error:
            if error.code != 404:
                logging.getLogger(__name__).warning("Видео Selenoid недоступно (HTTP %s)", error.code)
                return
        except (URLError, TimeoutError):
            logging.getLogger(__name__).warning("Не удалось получить видео Selenoid")
            return
        if attempt < 9:
            time.sleep(1)
    logging.getLogger(__name__).warning("Selenoid не опубликовал запись до окончания ожидания")


@pytest.fixture
def driver(browser_settings, request):
    options = webdriver.ChromeOptions()
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    config = None
    if browser_settings['headless']:
        options.add_argument('--headless=new')
    # Читаем метку теста через request — динамическая настройка окружения.
    marker = request.node.get_closest_marker('window_size')
    width, height = marker.args if marker else (1400, 1000)
    options.add_argument(f'--window-size={width},{height}')
    username = os.getenv("SELENOID_USER")
    password = os.getenv("SELENOID_PASSWORD")
    if username or password or os.getenv("JENKINS_URL"):
        if not username or not password:
            pytest.fail("Настрой SELENOID_USER и SELENOID_PASSWORD в Jenkins Credentials", pytrace=False)
        endpoint = "https://selenoid.qa.guru/wd/hub"
        config = ClientConfig(remote_server_addr=endpoint, username=username, password=password)
        options.set_capability("selenoid:options", {"screenResolution": "1920x1080x24", "enableVideo": True})
        browser = webdriver.Remote(command_executor=endpoint, options=options, client_config=config)
    else:
        browser = webdriver.Chrome(options=options)
    try:
        browser.set_window_size(width, height)
        yield browser  # Объект браузера передаётся тесту и другим фикстурам.
    finally:
        session_id = browser.session_id
        try:
            attach_browser_state(browser)
        finally:
            browser.quit()
        if config is not None:
            attach_video(session_id, config)
        print('[function] Chrome закрыт', flush=True)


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
