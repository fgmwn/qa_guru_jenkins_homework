"""Page Object учебной формы регистрации DemoQA."""
import allure
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


class RegistrationPage:
    _FIRST_NAME = (By.ID, "firstName")
    _LAST_NAME = (By.ID, "lastName")
    _EMAIL = (By.ID, "userEmail")
    _MOBILE = (By.ID, "userNumber")
    _GENDER = (By.CSS_SELECTOR, "label[for='gender-radio-3']")
    _SUBMIT = (By.ID, "submit")
    _RESULT_TITLE = (By.ID, "example-modal-sizes-title-lg")
    _RESULT_ROWS = (By.CSS_SELECTOR, ".modal-content tbody tr")

    def __init__(self, driver, base_url):
        self.driver = driver
        self.url = base_url.rstrip("/") + "/automation-practice-form"
        self.wait = WebDriverWait(driver, 15)

    @allure.step("Открыть форму регистрации DemoQA")
    def open(self):
        self.driver.get(self.url)
        self.wait.until(EC.visibility_of_element_located(self._FIRST_NAME))

    @allure.step("Заполнить данные студента")
    def fill_student(self, first_name, last_name, email, mobile):
        for locator, value in (
            (self._FIRST_NAME, first_name),
            (self._LAST_NAME, last_name),
            (self._EMAIL, email),
            (self._MOBILE, mobile),
        ):
            self.wait.until(EC.element_to_be_clickable(locator)).send_keys(value)
        self._click(self._GENDER)

    def _click(self, locator):
        element = self.wait.until(EC.element_to_be_clickable(locator))
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
        element.click()

    @allure.step("Отправить форму регистрации")
    def submit(self):
        self.wait.until(EC.element_to_be_clickable(self._SUBMIT)).send_keys(Keys.ENTER)

    @allure.step("Прочитать подтверждение регистрации")
    def result(self):
        title = self.wait.until(EC.visibility_of_element_located(self._RESULT_TITLE)).text
        rows = self.wait.until(EC.visibility_of_all_elements_located(self._RESULT_ROWS))
        values = {}
        for row in rows:
            label, value = row.find_elements(By.TAG_NAME, "td")
            values[label.text] = value.text
        return title, values
