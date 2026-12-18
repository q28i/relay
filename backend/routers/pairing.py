"""
WhatsApp Phone Number Pairing Router.

Provides API endpoints for single-phone and headless linking workflows:
- POST /api/whatsapp/pair-phone: Initiates pairing code generation for given phone number
- GET  /api/whatsapp/pair-status: Checks status of code generation or phone authentication
- POST /api/whatsapp/pair-cancel: Cancels current pairing session
"""

from typing import Dict, Any, Optional
from urllib.parse import urlparse
from fastapi import APIRouter, HTTPException, Body
from fastapi.responses import JSONResponse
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
    Submits phone number to WhatsApp Web and retrieves an 8-character pairing code
    using the unified isolated Relay browser session.
    """
    _ensure_dedicated_session_started()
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


def _is_valid_whatsapp_origin(url: str) -> bool:
    """Strictly validates that the URL is an HTTPS web.whatsapp.com origin."""
    if not url or not isinstance(url, str):
        return False
    try:
        parsed = urlparse(url.strip())
        return parsed.scheme.lower() == "https" and (parsed.hostname or "").lower() == "web.whatsapp.com"
    except Exception:
        return False


def _bring_browser_window_to_foreground(driver) -> Dict[str, Any]:
    """
    Restores and activates ONLY the verified Relay-owned browser window on Windows
    using the driver's process tree PID (never title-matching personal Chrome/Edge windows).
    """
    restored = False
    foreground_activated = False
    try:
        driver.maximize_window()
        restored = True
    except Exception:
        pass
    try:
        import sys
        if sys.platform == "win32":
            import ctypes
            import psutil
            owned_pids = set()
            try:
                drv_pid = getattr(getattr(getattr(driver, "service", None), "process", None), "pid", None)
                if drv_pid:
                    owned_pids.add(int(drv_pid))
                    for ch in psutil.Process(int(drv_pid)).children(recursive=True):
                        owned_pids.add(int(ch.pid))
            except Exception:
                pass

            if owned_pids:
                user32 = ctypes.windll.user32
                EnumWindows = user32.EnumWindows
                EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
                target_hwnds = []

                def _cb(h, _):
                    if user32.IsWindowVisible(h):
                        pid_val = ctypes.c_ulong(0)
                        user32.GetWindowThreadProcessId(h, ctypes.byref(pid_val))
                        if int(pid_val.value) in owned_pids:
                            target_hwnds.append(h)
                    return True

                EnumWindows(EnumWindowsProc(_cb), 0)
                for h in target_hwnds[:1]:
                    user32.ShowWindow(h, 9)  # SW_RESTORE
                    restored = True
                    foreground_activated = bool(user32.SetForegroundWindow(h))
    except Exception:
        pass
    return {"restored": restored, "foreground_activated": foreground_activated}


def _ensure_dedicated_session_started() -> Dict[str, Any]:
    """
    Ensures the single authoritative isolated Dedicated Relay Session is active.
    Never resets an already-healthy session or touches personal browser profiles.
    """
    from backend.connection_monitor import connection_monitor, ConnectionState
    from config_manager import ConfigManager
    from browser_manager import BrowserManager
    from backend.database import db

    driver = connection_monitor.get_driver()
    live_now = connection_monitor.get_live_status() or {}
    cur_state = live_now.get("state", "")
    if driver is not None and cur_state not in ("timed_out", "browser_closed", "launch_failed", "connection_lost"):
        try:
            if whatsapp_pairing.is_driver_logged_in(driver):
                return {
                    "success": True,
                    "stage": "connected",
                    "status": "already_connected",
                    "connection": live_now,
                }
            return {
                "success": True,
                "stage": "opening_whatsapp" if not _is_valid_whatsapp_origin(driver.current_url or "") else "loading_qr",
                "status": "running",
                "connection": live_now,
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

    force_restart = cur_state in ("timed_out", "browser_closed", "launch_failed", "connection_lost")
    live_status = connection_monitor.start_monitoring(
        browser_key=b_key,
        profile_dir="__dedicated__",
        profile_name="Dedicated WhatsApp Session",
        headless=False,
        force_restart=force_restart,
    )

    state = live_status.get("state", "")
    if state in (ConnectionState.LAUNCH_FAILED, ConnectionState.PROFILE_LOCKED):
        # Safe Edge fallback if Chrome binary cannot be launched and Edge is installed
        if b_key == "chrome" and installed.get("edge", {}).get("installed") and live_status.get("failure_category") == "missing_executable":
            live_status = connection_monitor.start_monitoring(
                browser_key="edge",
                profile_dir="__dedicated__",
                profile_name="Dedicated WhatsApp Session",
                headless=False,
                force_restart=True,
            )
            state = live_status.get("state", "")

    if state in (ConnectionState.LAUNCH_FAILED, ConnectionState.PROFILE_LOCKED):
        err = live_status.get("safe_error_reason") or live_status.get("current_activity") or "Could not start Relay browser."
        try:
            from backend.crash_reporter import crash_reporter
            crash_reporter.report_exception("browser_launch_failed", RuntimeError(err))
        except Exception:
            pass
        raise HTTPException(status_code=400, detail=err)

    return {
        "success": True,
        "stage": "starting_browser",
        "status": "starting",
        "connection": live_status,
    }


@router.post("/connect")
def connect_whatsapp() -> Dict[str, Any]:
    """Coordinated one-click WhatsApp connection using the isolated Dedicated Relay Session."""
    return _ensure_dedicated_session_started()


@router.post("/open-browser")
def open_whatsapp_web_browser() -> Dict[str, Any]:
    """
    Method C — Opens/reuses Relay's isolated browser, navigates to genuine WhatsApp Web,
    restores/focuses the window on Windows, and keeps connection monitoring active.
    """
    from backend.connection_monitor import connection_monitor

    res = _ensure_dedicated_session_started()
    if res.get("status") == "already_connected":
        driver = connection_monitor.get_driver()
        vis = _bring_browser_window_to_foreground(driver) if driver is not None else {"restored": False, "foreground_activated": False}
        res["window_visible"] = bool(vis.get("restored") or vis.get("foreground_activated"))
        res["foreground_activated"] = bool(vis.get("foreground_activated"))
        return res

    driver = connection_monitor.get_driver()
    if driver is None:
        raise HTTPException(status_code=400, detail="Isolated browser did not initialize. Please retry.")

    try:
        cur_url = driver.current_url or ""
        if not _is_valid_whatsapp_origin(cur_url):
            driver.get("https://web.whatsapp.com")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not navigate to WhatsApp Web: {e}")

    vis = _bring_browser_window_to_foreground(driver)
    return {
        "success": True,
        "stage": "awaiting_manual_login",
        "status": "awaiting_manual_login",
        "window_visible": bool(vis.get("restored") or vis.get("foreground_activated")),
        "foreground_activated": bool(vis.get("foreground_activated")),
        "connection": connection_monitor.get_live_status(),
    }


@router.get("/qr")
def get_whatsapp_qr():
    """
    Extracts the live WhatsApp Web pairing QR canvas as a PNG data URL
    from the Relay-owned browser session after verifying the strict HTTPS web.whatsapp.com origin.
    Never logs or caches QR data.
    """
    from backend.connection_monitor import connection_monitor, ConnectionState
    from selenium.webdriver.common.by import By

    no_cache_headers = {
        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
        "Pragma": "no-cache",
    }

    live = connection_monitor.get_live_status() or {}
    state = live.get("state", "")
    if state in (ConnectionState.LAUNCH_FAILED, ConnectionState.PROFILE_LOCKED):
        err = live.get("safe_error_reason") or live.get("current_activity") or "Browser startup failed."
        return JSONResponse(
            content={
                "available": False,
                "stage": "failed",
                "status": "failed",
                "error": err,
                "qr_data_url": None,
            },
            headers=no_cache_headers,
        )

    driver = connection_monitor.get_driver()
    if driver is None:
        stage = "starting_browser" if state in (ConnectionState.STARTING_BROWSER, ConnectionState.CHECKING_BROWSER, ConnectionState.RESOLVING_CONFLICT) else "preparing_session"
        return JSONResponse(
            content={"available": False, "stage": stage, "status": "browser_not_running", "qr_data_url": None},
            headers=no_cache_headers,
        )

    if whatsapp_pairing.is_driver_logged_in(driver):
        return JSONResponse(
            content={"available": False, "stage": "connected", "status": "already_connected", "qr_data_url": None},
            headers=no_cache_headers,
        )

    # Strict parsed HTTPS web.whatsapp.com origin check
    try:
        cur_url = driver.current_url or ""
    except Exception:
        cur_url = ""
    if not _is_valid_whatsapp_origin(cur_url):
        return JSONResponse(
            content={"available": False, "stage": "opening_whatsapp", "status": "opening_whatsapp", "qr_data_url": None},
            headers=no_cache_headers,
        )

    try:
        canvases = driver.find_elements(By.CSS_SELECTOR, "canvas[aria-label*='Scan'], canvas")
        for c in canvases:
            if c.is_displayed():
                rect = c.size or {}
                if rect.get("width", 0) >= 140 and rect.get("height", 0) >= 140:
                    data_url = driver.execute_script("return arguments[0].toDataURL('image/png');", c)
                    if data_url and str(data_url).startswith("data:image/png;base64,"):
                        return JSONResponse(
                            content={"available": True, "stage": "ready_to_scan", "status": "waiting_for_qr", "qr_data_url": data_url},
                            headers=no_cache_headers,
                        )
    except Exception:
        pass

    return JSONResponse(
        content={"available": False, "stage": "loading_qr", "status": "qr_not_ready", "qr_data_url": None},
        headers=no_cache_headers,
    )
