import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

# глобальные переменные
driver = None
session_active = False
emergency_mode = False


def start_session(phone: str):
    """
    Запускает сессию WhatsApp Web в headless-режиме (без окна).
    """
    global driver, session_active, emergency_mode

    if emergency_mode:
        return {"detail": "Emergency stop enabled. All requests are blocked."}

    try:
        options = webdriver.ChromeOptions()
        options.add_argument("--headless=new")   # новый headless-режим
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")

        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=options
        )

        driver.get("https://web.whatsapp.com/")
        time.sleep(5)  # ждем загрузку QR-кода

        session_active = True
        return {"detail": "Session started successfully", "phone": phone}

    except Exception as e:
        session_active = False
        return {"detail": "failed to start driver", "error": str(e)}


def get_status():
    """
    Проверяет статус сессии.
    """
    global session_active, emergency_mode
    return {
        "session_active": session_active,
        "emergency_mode": emergency_mode
    }


def send_message(to: str, message: str):
    """
    Заглушка для отправки сообщений.
    Здесь нужно будет доработать через Selenium.
    """
    global session_active, emergency_mode
    if emergency_mode:
        return {"detail": "Emergency stop enabled. Cannot send messages."}
    if not session_active:
        return {"detail": "No active session"}

    # пока только возвращаем данные
    return {"status": "ok", "to": to, "message": message}


def logout():
    """
    Завершает сессию.
    """
    global driver, session_active
    if driver:
        driver.quit()
    session_active = False
    return {"detail": "Logged out"}


def emergency_stop():
    """
    Включает экстренную блокировку.
    """
    global emergency_mode
    emergency_mode = True
    return {"detail": "Emergency stop activated"}


def resume_emergency():
    """
    Снимает экстренную блокировку.
    """
    global emergency_mode
    emergency_mode = False
    return {"detail": "Emergency stop disabled"}
