# QA GURU — Jenkins, pytest и Allure

Тесты авторизации, параметризации и отчётов Allure находятся в tests.


Запуск из корня проекта с установленным Chrome

    python -m pip install -r requirements.txt
    python -m pytest tests --headless --alluredir allure-results --clean-alluredir
    allure serve allure-results

Для запуска без браузера используйте python -m pytest tests/lesson2 tests/lesson3.

## Параметры DemoQA

Скопируйте .env.example в .env и заполните SELENOID_USER и SELENOID_PASSWORD.
Для локального Chrome можно опустить --remote-url. Переменные окружения Jenkins
имеют приоритет над .env.

    python -m pytest tests/demoqa --base-url https://demoqa.com --remote-url https://selenoid.qa.guru/wd/hub --browser chrome --browser-version default --headless --screen-resolution 1920x1080

Для запуска с интерфейсом используйте --no-headless. Версия default оставляет выбор
за Selenoid. Для Firefox используйте --browser firefox и доступную версию.
