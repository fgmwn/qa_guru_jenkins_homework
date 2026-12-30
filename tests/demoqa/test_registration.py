import allure
import pytest

from tests.demoqa.registration_page import RegistrationPage


@pytest.mark.ui
@allure.feature("Регистрация на DemoQA")
@allure.title("Регистрация студента на DemoQA")
def test_student_registration(driver, pytestconfig):
    page = RegistrationPage(driver, pytestconfig.getoption("--base-url"))
    page.open()
    page.fill_student("Anna", "Ivanova", "anna@example.com", "2025550134")
    page.submit()

    with allure.step("Сверить подтверждение и данные студента"):
        title, values = page.result()
        assert title == "Thanks for submitting the form"
        assert values["Student Name"] == "Anna Ivanova"
        assert values["Student Email"] == "anna@example.com"
        assert values["Gender"] == "Other"
        assert values["Mobile"] == "2025550134"
