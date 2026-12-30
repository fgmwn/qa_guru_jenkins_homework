"""Общие параметры запуска: доступны при запуске всей папки tests."""

import argparse
import logging
import json
import os
import time
import re
from urllib.parse import urljoin
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from selenium import webdriver
from selenium.webdriver.remote.client_config import ClientConfig

import allure
import pytest
from dotenv import load_dotenv
from selenium.common.exceptions import WebDriverException

def pytest_addoption(parser):
    parser.addoption('--headless', action=argparse.BooleanOptionalAction, default=False, help='Запуск браузера без окна')
    parser.addoption('--base-url', default='https://demoqa.com', help='Адрес DemoQA')
    parser.addoption('--remote-url', default=os.getenv('SELENOID_URL'), help='URL WebDriver, включая /wd/hub')
    parser.addoption('--browser', choices=('chrome', 'firefox'), default='chrome')
    parser.addoption('--browser-version', default='default')
    parser.addoption('--screen-resolution', default='1920x1080', help='Разрешение WIDTHxHEIGHT')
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
    load_dotenv(pytestconfig.rootpath / ".env", override=False)
    resolution = pytestconfig.getoption("--screen-resolution")
    if not re.fullmatch(r"[1-9][0-9]*x[1-9][0-9]*", resolution):
        raise pytest.UsageError("--screen-resolution: ожидается WIDTHxHEIGHT")
    return {
        "headless": pytestconfig.getoption("--headless"),
        "pause": pause,
        "endpoint": pytestconfig.getoption("--remote-url") or os.getenv("SELENOID_URL"),
        "browser": pytestconfig.getoption("--browser"),
        "version": pytestconfig.getoption("--browser-version"),
        "size": tuple(map(int, resolution.split("x"))),
    }


def attach_browser_state(browser):
    artifacts = (
        ("Скриншот", allure.attachment_type.PNG, browser.get_screenshot_as_png),
        ("HTML-код страницы", allure.attachment_type.HTML, lambda: browser.page_source),
    )
    if browser.capabilities.get("browserName") == "chrome":
        artifacts += (("Логи браузера", allure.attachment_type.TEXT,
                       lambda: json.dumps(browser.execute("getLog", {"type": "browser"})["value"],
                                          ensure_ascii=False, indent=2)),)
    for name, attachment_type, collect in artifacts:
        try:
            allure.attach(collect(), name=name, attachment_type=attachment_type)
        except WebDriverException:
            logging.getLogger(__name__).warning("Не удалось собрать вложение %s", name)


def attach_video(session_id, config):
    # Selenoid публикует готовую запись после закрытия сессии.
    url = urljoin(config.remote_server_addr, f"/video/{session_id}.mp4")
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
    chrome = browser_settings["browser"] == "chrome"
    options = webdriver.ChromeOptions() if chrome else webdriver.FirefoxOptions()
    if chrome:
        options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    if browser_settings["version"] != "default":
        options.browser_version = browser_settings["version"]
    config = None
    if browser_settings['headless']:
        options.add_argument('--headless=new' if chrome else '-headless')
    # Читаем метку теста через request — динамическая настройка окружения.
    marker = request.node.get_closest_marker('window_size')
    width, height = marker.args if marker else browser_settings["size"]
    if chrome:
        options.add_argument(f'--window-size={width},{height}')
    username = os.getenv("SELENOID_USER")
    password = os.getenv("SELENOID_PASSWORD")
    endpoint = browser_settings["endpoint"]
    if endpoint:
        if not username or not password:
            pytest.fail("Укажи SELENOID_USER и SELENOID_PASSWORD в .env или окружении", pytrace=False)
        config = ClientConfig(remote_server_addr=endpoint, username=username, password=password)
        screen_width, screen_height = browser_settings["size"]
        options.set_capability("selenoid:options", {
            "screenResolution": f"{screen_width}x{screen_height}x24",
            "enableVideo": True,
        })
        browser = webdriver.Remote(command_executor=endpoint, options=options, client_config=config)
    else:
        browser_class = webdriver.Chrome if chrome else webdriver.Firefox
        browser = browser_class(options=options)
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
