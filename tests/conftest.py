"""Общие параметры запуска: доступны при запуске всей папки tests."""

import logging
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from selenium import webdriver
from selenium.webdriver.remote.client_config import ClientConfig

import allure
import pytest
from selenium.common.exceptions import WebDriverException

def pytest_addoption(parser):
    parser.addoption('--headless', action='store_true', help='Запуск Chrome без окна')
    parser.addoption('--pause', type=float, default=0, help='Пауза после действия, секунды')


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.failed and report.when in {"setup", "call"}:
        driver = item.funcargs.get("driver")
        if driver is None:
            driver = getattr(item.instance, "driver", None)
        if driver is not None:
            try:
                allure.attach(
                    driver.get_screenshot_as_png(),
                    name="Экран браузера при ошибке",
                    attachment_type=allure.attachment_type.PNG,
                )
            except WebDriverException:
                logging.getLogger(__name__).exception("Не удалось снять экран браузера")
    return report


@pytest.fixture(scope='session')
def browser_settings(pytestconfig):
    """Один раз на запуск. return подходит для данных без очистки."""
    pause = pytestconfig.getoption('--pause')
    if pause < 0:
        raise pytest.UsageError('--pause должен быть неотрицательным')
    print('\n[session] Подготовлены настройки Chrome', flush=True)
    return {'headless': pytestconfig.getoption('--headless'), 'pause': pause}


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
