#!/bin/sh
set -eu

python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
exec .venv/bin/python -m pytest tests --headless --alluredir=allure-results --clean-alluredir --junitxml=reports/junit.xml
