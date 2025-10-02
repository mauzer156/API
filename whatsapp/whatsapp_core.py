import os, time, traceback
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from django.conf import settings

WHATSAPP_URL = "https://web.whatsapp.com/"
POLL_INTERVAL = 2.0
CLICK_LOOP_SLEEP = 1.0
MAX_TOTAL_WAIT = 120
FIND_SINGLE_TIMEOUT = 3

# ---------------------------
# driver start
# ---------------------------
def start_driver(profile_dir=None, headless=False):
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    if profile_dir:
        options.add_argument(f"--user-data-dir={profile_dir}")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    if headless:
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1920,1080")
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    driver.get(WHATSAPP_URL)
    return driver

def check_logged_in(driver):
    try:
        elems = driver.find_elements(By.CSS_SELECTOR, "div[role='textbox']")
        return len(elems) > 0
    except Exception:
        return False

def normalize_number_for_whatsapp(user_input: str) -> str:
    if not user_input:
        return user_input
    s = user_input.strip()
    cleaned = []
    for ch in s:
        if ch.isdigit() or ch == '+':
            cleaned.append(ch)
    cleaned = ''.join(cleaned)
    if cleaned.startswith('+'):
        return cleaned
    if cleaned.startswith('994'):
        return '+' + cleaned
    return '+994' + cleaned

# click login until phone input (adapted)
def click_login_button_until_phone_input(driver, max_wait=MAX_TOTAL_WAIT):
    start = time.time()
    phone_input_xpath = "//input[@aria-label='Введите свой номер телефона.']"
    # try some locators
    button_locators = [
        (By.XPATH, "//div[text()='Войти по номеру телефона']"),
        (By.XPATH, "//div[contains(normalize-space(.),'Войти по номеру телефона')]"),
        (By.XPATH, "//div[contains(text(),'Войти по номеру')]"),
        (By.XPATH, "//button//div[contains(text(),'Войти по номеру')]"),
        (By.CSS_SELECTOR, "span[data-icon='wa-brand-arrow-right']"),
        (By.CSS_SELECTOR, "div[role='button']"),
    ]
    while True:
        if time.time() - start > max_wait:
            return None
        for by, loc in button_locators:
            try:
                btn = WebDriverWait(driver, FIND_SINGLE_TIMEOUT).until(EC.element_to_be_clickable((by, loc)))
                try:
                    btn.click()
                except:
                    driver.execute_script("arguments[0].click();", btn)
                try:
                    input_box = WebDriverWait(driver, 5).until(EC.presence_of_element_located((By.XPATH, phone_input_xpath)))
                    if input_box.is_displayed() and input_box.is_enabled():
                        return input_box
                except:
                    time.sleep(0.3)
            except Exception:
                continue
        time.sleep(CLICK_LOOP_SLEEP)

def clear_and_type_phone(input_element, full_number: str, driver=None):
    try:
        input_element.click()
    except:
        pass
    try:
        input_element.clear()
        input_element.send_keys(Keys.CONTROL, "a")
        input_element.send_keys(Keys.DELETE)
    except:
        pass
    try:
        for _ in range(30):
            input_element.send_keys(Keys.BACKSPACE)
    except:
        pass
    try:
        if not full_number.startswith("+"):
            full_number = "+" + full_number
        if full_number.startswith("+994"):
            country = "+994"
            local = full_number[len(country):]
        else:
            country = full_number[:4]
            local = full_number[len(country):]
        input_element.send_keys(country)
        time.sleep(0.05)
        if local:
            input_element.send_keys(local)
    except Exception as e:
        print("error typing phone:", e)

def get_confirmation_code(driver, timeout=10):
    end = time.time() + timeout
    # try specific container
    try:
        code_container = WebDriverWait(driver, timeout).until(EC.presence_of_element_located((By.CSS_SELECTOR, "div.light")))
        spans = code_container.find_elements(By.TAG_NAME, "span")
        code = "".join([s.text for s in spans if s.text.strip()])
        if code:
            return code
    except:
        pass
    # fallback: search spans
    while time.time() < end:
        try:
            spans = driver.find_elements(By.TAG_NAME, "span")
            for s in spans:
                txt = s.text.strip()
                if not txt:
                    continue
                digits = "".join(ch for ch in txt if ch.isdigit())
                if len(digits) >= 3:
                    return digits
        except:
            pass
        time.sleep(0.5)
    return None

def find_message_box(driver, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        try:
            all_boxes = driver.find_elements(By.CSS_SELECTOR, "div[contenteditable='true']")
            msg_boxes = [b for b in all_boxes if b.get_attribute("data-tab") != "3" and b.is_displayed() and b.is_enabled()]
            if msg_boxes:
                return msg_boxes[-1]
        except:
            pass
        time.sleep(0.3)
    return None

def try_click_send(driver):
    try:
        send_btn = WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[aria-label='Отправить']")))
        try:
            send_btn.click(); return True
        except:
            driver.execute_script("arguments[0].click();", send_btn); return True
    except:
        return False

def open_chat_and_send(driver, to_number, text):
    driver.get(f"https://web.whatsapp.com/send?phone={to_number}")
    box = find_message_box(driver, timeout=20)
    if not box:
        raise RuntimeError("message box not found")
    box.click()
    box.send_keys(text)
    if not try_click_send(driver):
        box.send_keys(Keys.ENTER)
    return True

def logout_whatsapp(driver, timeout=10):
    try:
        # try to open menu/settings
        locs = [(By.CSS_SELECTOR, "span[data-icon='settings-refreshed']"), (By.XPATH, "//div[contains(@aria-label,'Настройки')]"), (By.XPATH, "//span[@data-icon='menu']")]
        btn = None
        for by, loc in locs:
            try:
                btn = WebDriverWait(driver, 3).until(EC.element_to_be_clickable((by, loc)))
                break
            except:
                continue
        if btn:
            try: btn.click()
            except: driver.execute_script("arguments[0].click();", btn)
        time.sleep(1)
        # click logout
        logout_locs = [(By.XPATH, "//*[normalize-space(text())='Выход']"), (By.XPATH, "//button//span[text()='Выход']")]
        lbtn = None
        for by, loc in logout_locs:
            try:
                lbtn = WebDriverWait(driver, 5).until(EC.element_to_be_clickable((by, loc)))
                break
            except:
                continue
        if lbtn:
            try: lbtn.click()
            except: driver.execute_script("arguments[0].click();", lbtn)
            time.sleep(1)
        # confirm
        try:
            confirm = WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, "//div[text()='Выйти']")))
            try: confirm.click()
            except: driver.execute_script("arguments[0].click();", confirm)
        except:
            pass
        return True
    except Exception:
        return False
