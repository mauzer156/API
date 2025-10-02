import time, threading
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings

from . import session_manager
from . import whatsapp_core

# ---- Start session: принимает phone, запускает драйвер, вводит номер, нажимает Далее и пытается найти код ----
class StartSessionView(APIView):
    def post(self, request):
        phone_raw = request.data.get('phone')
        if not phone_raw:
            return Response({'detail': 'phone is required'}, status=400)
        phone = whatsapp_core.normalize_number_for_whatsapp(str(phone_raw))

        # если уже есть сессия — возвратим статус
        existing = session_manager.get_session(phone)
        if existing:
            return Response({'detail': 'session exists', 'status': existing.get('status'), 'phone': phone})

        # создаём профиль и стартуем драйвер
        profile = session_manager.create_or_get_profile_path(phone)
        try:
            driver = whatsapp_core.start_driver(profile_dir=profile, headless=settings.SELENIUM_HEADLESS)
        except Exception as e:
            return Response({'detail': 'failed to start driver', 'error': str(e)}, status=500)

        # регистрируем сессию
        session_manager.register_session(phone, driver, profile)
        session_manager.set_session_status(phone, 'QR')

        # Попробуем открыть экран ввода номера и ввести номер
        phone_input = whatsapp_core.click_login_button_until_phone_input(driver, max_wait=30)
        if not phone_input:
            # возможно поле ввода уже видно — попробуем найти напрямую
            try:
                phone_input = driver.find_element_by_xpath("//input[@aria-label='Введите свой номер телефона.']")
            except Exception:
                phone_input = None

        if phone_input:
            whatsapp_core.clear_and_type_phone(phone_input, phone, driver=driver)
            # нажать Далее
            try:
                btn_confirm = driver.find_element_by_xpath("//button//div[text()='Далее' or contains(.,'Далее')]")
                try:
                    btn_confirm.click()
                except:
                    driver.execute_script("arguments[0].click();", btn_confirm)
            except Exception:
                pass

            # попытка получить код подтверждения
            code = None
            try:
                code = whatsapp_core.get_confirmation_code(driver, timeout=8)
            except Exception:
                code = None
            if code:
                session_manager.set_session_code(phone, code)
                return Response({'status': 'ok', 'phone': phone, 'confirmation_code': code})
            else:
                # код не найден — возвращаем что запрос выполнен и ждём подтверждения вручную/сканирования
                return Response({'status': 'ok', 'phone': phone, 'confirmation_code': None, 'note': 'code not found on page yet'})
        else:
            return Response({'detail': 'phone input not found'}, status=500)

# ---- Session status ----
class SessionStatusView(APIView):
    def get(self, request):
        phone = request.query_params.get('phone')
        if not phone:
            return Response({'detail': 'phone query param required'}, status=400)
        phone = whatsapp_core.normalize_number_for_whatsapp(phone)
        s = session_manager.get_session(phone)
        if not s:
            return Response({'status': 'NO_SESSION', 'phone': phone})
        # also check live logged-in status
        try:
            drv = s.get('driver')
            logged = whatsapp_core.check_logged_in(drv)
            if logged:
                session_manager.set_session_status(phone, 'LOGGED_IN')
            else:
                # keep stored status if not logged
                pass
        except Exception:
            pass
        return Response({'status': s.get('status'), 'phone': phone, 'last_code': s.get('last_code')})

# ---- Send message (needs active logged session) ----
class SendMessageView(APIView):
    def post(self, request):
        phone = request.data.get('phone')
        to = request.data.get('to')
        message = request.data.get('message')
        if not phone or not to or not message:
            return Response({'detail': 'phone, to and message required'}, status=400)
        phone = whatsapp_core.normalize_number_for_whatsapp(phone)
        to = whatsapp_core.normalize_number_for_whatsapp(to)
        s = session_manager.get_session(phone)
        if not s:
            return Response({'detail': 'no session for this phone'}, status=400)
        drv = s.get('driver')
        if not drv:
            return Response({'detail': 'session has no driver'}, status=500)
        # check login
        if not whatsapp_core.check_logged_in(drv):
            return Response({'detail': 'session not logged in'}, status=400)
        try:
            whatsapp_core.open_chat_and_send(drv, to, message)
            return Response({'status': 'sent', 'to': to})
        except Exception as e:
            return Response({'detail': 'error sending', 'error': str(e)}, status=500)

# ---- Logout ----
class LogoutView(APIView):
    def post(self, request):
        phone = request.data.get('phone')
        if not phone:
            return Response({'detail': 'phone required'}, status=400)
        phone = whatsapp_core.normalize_number_for_whatsapp(phone)
        s = session_manager.get_session(phone)
        if not s:
            return Response({'detail': 'no session'}, status=400)
        drv = s.get('driver')
        try:
            whatsapp_core.logout_whatsapp(drv)
        except Exception:
            pass
        session_manager.close_session(phone)
        return Response({'status': 'closed', 'phone': phone})

# ---- Emergency endpoints ----
class EmergencyStopView(APIView):
    def post(self, request):
        session_manager.set_emergency_pause(True)
        return Response({'status': 'paused'})

class ResumeEmergencyView(APIView):
    def post(self, request):
        session_manager.set_emergency_pause(False)
        return Response({'status': 'resumed'})
