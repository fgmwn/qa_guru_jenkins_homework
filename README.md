# QA GURU — Jenkins, pytest и Allure

Тесты авторизации, параметризации и отчётов Allure находятся в tests.


Запуск из корня проекта с установленным Chrome

    python -m pip install -r requirements.txt
    python -m pytest tests --headless --alluredir allure-results --clean-alluredir
    allure serve allure-results

Для запуска без браузера используйте python -m pytest tests/lesson2 tests/lesson3.
