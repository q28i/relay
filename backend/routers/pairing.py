"""
WhatsApp Phone Number Pairing Router.

Provides API endpoints for single-phone and headless linking workflows:
- POST /api/whatsapp/pair-phone: Initiates pairing code generation for given phone number
- GET  /api/whatsapp/pair-status: Checks status of code generation or phone authentication
- POST /api/whatsapp/pair-cancel: Cancels current pairing session
"""

from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel, Field

from backend.whatsapp_pairing import whatsapp_pairing
from logger import get_logger

logger = get_logger("PairingRouter")
router = APIRouter(prefix="/api/whatsapp", tags=["WhatsApp Pairing"])


class PairPhoneRequest(BaseModel):
    phone_number: str = Field(..., description="Phone number with country code, e.g. +14155552671")


@router.post("/pair-phone")
def request_phone_pairing(payload: PairPhoneRequest) -> Dict[str, Any]:
    """
    Submits phone number to WhatsApp Web and retrieves an 8-character pairing code.
    Designed for single-phone users who cannot scan a QR code from the same device.
    """
    res = whatsapp_pairing.request_phone_pairing(payload.phone_number)
    if not res.get("success") and res.get("status") in ("invalid_phone", "browser_error", "code_timeout", "input_not_found"):
        raise HTTPException(status_code=400, detail=res)
    return res


@router.get("/pair-status")
def get_pairing_status() -> Dict[str, Any]:
    """
    Polls the current status of the pairing code request or authentication confirmation.
    """
    return whatsapp_pairing.get_pairing_status()


@router.post("/pair-cancel")
def cancel_pairing() -> Dict[str, Any]:
    """
    Cancels the active pairing session.
    """
    return whatsapp_pairing.cancel_pairing()


@router.post("/connect")
def connect_whatsapp() -> Dict[str, Any]:
    """
    Coordinated one-click WhatsApp connection:
    Preserves an already healthy authorized session; otherwise ensures the isolated
    Dedicated Relay Session is selected and starts the browser + WhatsApp Web monitor.
    """
    from backend.connection_monitor import connection_monitor, ConnectionState
    from config_manager import ConfigManager
    from browser_manager import BrowserManager
    from backend.database import db

    driver = connection_monitor.get_driver()
    if driver is not None:
        try:
            if whatsapp_pairing.is_driver_logged_in(driver):
                return {
                    "success": True,
                    "stage": "connected",
                    "status": "already_connected",
                    "connection": connection_monitor.get_live_status(),
                }
        except Exception:
            pass

    cm = ConfigManager()
    cfg = cm.get_config()
    b_key = getattr(cfg, "browser", None) or "chrome"
    installed = BrowserManager.get_installed_browsers()
    if b_key not in installed or not installed[b_key].get("installed"):
        for cand in ("chrome", "edge"):
            if installed.get(cand, {}).get("installed"):
                b_key = cand
                break

    if getattr(cfg, "profile_dir", None) != "__dedicated__":
        cfg.browser = b_key
        cfg.profile_dir = "__dedicated__"
        cfg.profile_name = "Dedicated WhatsApp Session"
        cm.save_config(cfg)
        db.save_browser_profile_preference(
            browser_id=b_key,
            browser_family=b_key,
            browser_exe_path="",
            profile_display_name="Dedicated WhatsApp Session",
            canonical_profile_dir="__dedicated__",
            connection_mode="dedicated",
            remember_profile=True,
            auto_connect=False,
        )

    connection_monitor.update_profile_selection(
        browser_key=b_key,
        profile_dir="__dedicated__",
        profile_name="Dedicated WhatsApp Session",
        is_dedicated=True,
    )

    live_status = connection_monitor.start_monitoring(
        browser_key=b_key,
        profile_dir="__dedicated__",
        profile_name="Dedicated WhatsApp Session",
        headless=False,
        force_restart=False,
    )

    state = live_status.get("state", "")
    if state in (ConnectionState.LAUNCH_FAILED, ConnectionState.PROFILE_LOCKED):
        err = live_status.get("safe_error_reason") or live_status.get("current_activity") or "Could not start Relay browser."
        raise HTTPException(status_code=400, detail=err)

    return {
        "success": True,
        "stage": "starting_browser",
        "status": "starting",
        "connection": live_status,
    }


@router.get("/qr")
def get_whatsapp_qr() -> Dict[str, Any]:
    """
    Extracts the live WhatsApp Web pairing QR canvas as a PNG data URL
    from the Relay-owned browser session after verifying the genuine WhatsApp origin.
    Never logs or caches QR data.
    """
    from backend.connection_monitor import connection_monitor, ConnectionState
    from selenium.webdriver.common.by import By

    live = connection_monitor.get_live_status() or {}
    state = live.get("state", "")
    if state in (ConnectionState.LAUNCH_FAILED, ConnectionState.PROFILE_LOCKED):
        err = live.get("safe_error_reason") or live.get("current_activity") or "Browser startup failed."
        return {
            "available": False,
            "stage": "failed",
            "status": "failed",
            "error": err,
            "qr_data_url": None,
        }

    driver = connection_monitor.get_driver()
    if driver is None:
        stage = "starting_browser" if state in (ConnectionState.STARTING_BROWSER, ConnectionState.CHECKING_BROWSER, ConnectionState.RESOLVING_CONFLICT) else "preparing_session"
        return {"available": False, "stage": stage, "status": "browser_not_running", "qr_data_url": None}

    if whatsapp_pairing.is_driver_logged_in(driver):
        return {"available": False, "stage": "connected", "status": "already_connected", "qr_data_url": None}

    # Verify genuine WhatsApp Web origin before inspecting DOM or extracting QR
    try:
        cur_url = (driver.current_url or "").lower()
    except Exception:
        cur_url = ""
    if not cur_url.startswith("https://web.whatsapp.com"):
        return {"available": False, "stage": "opening_whatsapp", "status": "opening_whatsapp", "qr_data_url": None}

    try:
        canvases = driver.find_elements(By.CSS_SELECTOR, "canvas[aria-label*='Scan'], canvas")
        for c in canvases:
            if c.is_displayed():
                data_url = driver.execute_script("return arguments[0].toDataURL('image/png');", c)
                if data_url and str(data_url).startswith("data:image/png;base64,"):
                    return {"available": True, "stage": "ready_to_scan", "status": "waiting_for_qr", "qr_data_url": data_url}
    except Exception:
        pass

    return {"available": False, "stage": "loading_qr", "status": "qr_not_ready", "qr_data_url": None}
